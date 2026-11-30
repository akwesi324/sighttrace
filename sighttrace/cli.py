"""SightTrace command-line interface."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__
from .authorization import Scope, AuthorizationError
from .reporting import Report


def _emit(report: Report, args) -> None:
    if getattr(args, "json", False):
        out = report.to_json()
        if isinstance(args.json, str):
            Path(args.json).write_text(out, encoding="utf-8")
            print(f"Wrote {args.json}")
        else:
            print(out)
    elif getattr(args, "markdown", False):
        print(report.to_markdown())
    else:
        report.print_console(use_color=sys.stdout.isatty())


def _emit_many(reports: list[Report], args) -> None:
    for r in reports:
        _emit(r, args)
        print()


# ----------------------------------------------------------------- handlers
def cmd_recon(args) -> int:
    from .recon import run_recon
    try:
        scope = Scope.load(args.scope)
        report = run_recon(scope, active=args.active, hibp_key=args.hibp_key, resolve=not args.no_resolve)
    except AuthorizationError as exc:
        print(f"Authorization error: {exc}", file=sys.stderr)
        return 2
    _emit(report, args)
    return 0


def cmd_docmeta(args) -> int:
    from .recon import extract_from_url
    try:
        scope = Scope.load(args.scope)
        result = extract_from_url(args.url, scope)
    except AuthorizationError as exc:
        print(f"Authorization error: {exc}", file=sys.stderr)
        return 2
    report = Report(tool="recon/doc-metadata", target=args.url)
    if result.get("error"):
        report.add("info", "No metadata", result["error"])
    elif result["metadata"]:
        report.add("medium", "Document metadata exposed",
                   "These fields are readable by anyone who downloads the file.", **result["metadata"])
    else:
        report.add("info", "No notable metadata", "")
    _emit(report, args)
    return 0


def cmd_verify(args) -> int:
    from .faceauth import verify_images, load_backend
    backend = load_backend(prefer="basic" if args.basic else None)
    result = verify_images(args.reference, args.candidate, backend=backend)
    _emit(result.to_report(Path(args.reference).name, Path(args.candidate).name), args)
    return 0 if result.match else 1


def cmd_liveness(args) -> int:
    from .faceauth import assess_liveness, load_backend
    backend = load_backend(prefer="basic" if args.basic else None)
    _emit(assess_liveness(args.image, backend=backend), args)
    return 0


def cmd_fetch_models(args) -> int:
    from .faceauth.backends import fetch_models
    try:
        for line in fetch_models():
            print(" •", line)
    except Exception as exc:  # noqa: BLE001
        print(f"Could not fetch models: {exc}", file=sys.stderr)
        return 1
    return 0


def cmd_privacy(args) -> int:
    from .privacy import audit_image
    _emit_many([audit_image(p, reverse_search=args.reverse_search) for p in args.images], args)
    return 0


def cmd_deepfake(args) -> int:
    from .defense import analyze_image
    _emit_many([analyze_image(p) for p in args.images], args)
    return 0


def cmd_reid(args) -> int:
    from .defense import assess_dataset
    from .faceauth import load_backend
    backend = load_backend(prefer="basic" if args.basic else None)
    _emit(assess_dataset(args.folder, backend=backend), args)
    return 0


def cmd_serve(args) -> int:
    from .server import serve
    serve(host=args.host, port=args.port)
    return 0


# ----------------------------------------------------------------- parser
def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="sighttrace",
        description="SightTrace — defensive security & privacy-audit toolkit (authorized use only).",
        epilog="SightTrace does not identify unknown people or track anyone's location.",
    )
    p.add_argument("--version", action="version", version=f"SightTrace {__version__}")
    sub = p.add_subparsers(dest="command", required=True)

    def add_output(sp):
        sp.add_argument("--json", nargs="?", const=True, default=False,
                        help="output JSON (optionally to a file path)")
        sp.add_argument("--markdown", action="store_true", help="output Markdown")

    r = sub.add_parser("recon", help="scoped attack-surface recon (needs a scope file)")
    r.add_argument("--scope", required=True, help="path to an authorized scope YAML file")
    r.add_argument("--active", action="store_true", help="also TCP-probe resolving hosts (authorized hosts only)")
    r.add_argument("--no-resolve", action="store_true", help="skip resolving discovered subdomains")
    r.add_argument("--hibp-key", help="Have I Been Pwned API key (or set SIGHTTRACE_HIBP_KEY)")
    add_output(r)
    r.set_defaults(func=cmd_recon)

    d = sub.add_parser("doc-meta", help="extract leaked metadata from a document on an in-scope domain")
    d.add_argument("url")
    d.add_argument("--scope", required=True)
    add_output(d)
    d.set_defaults(func=cmd_docmeta)

    fa = sub.add_parser("faceauth", help="1:1 face verification and liveness for a login you operate")
    fasub = fa.add_subparsers(dest="faceauth_cmd", required=True)

    v = fasub.add_parser("verify", help="compare two images of a cooperative person")
    v.add_argument("reference"); v.add_argument("candidate")
    v.add_argument("--basic", action="store_true", help="force the offline baseline backend")
    add_output(v); v.set_defaults(func=cmd_verify)

    lv = fasub.add_parser("liveness", help="estimate whether an image is a live capture or a spoof")
    lv.add_argument("image")
    lv.add_argument("--basic", action="store_true")
    add_output(lv); lv.set_defaults(func=cmd_liveness)

    fm = fasub.add_parser("fetch-models", help="download the SFace/YuNet models for the accurate backend")
    fm.set_defaults(func=cmd_fetch_models)

    pr = sub.add_parser("privacy", help="audit what your own image files leak (EXIF/GPS/device)")
    pr.add_argument("images", nargs="+")
    pr.add_argument("--reverse-search", action="store_true", help="also print reverse-image search links")
    add_output(pr); pr.set_defaults(func=cmd_privacy)

    df = sub.add_parser("deepfake", help="flag possible image manipulation (heuristic)")
    df.add_argument("images", nargs="+")
    add_output(df); df.set_defaults(func=cmd_deepfake)

    ri = sub.add_parser("reid", help="re-identification risk for a face dataset you own")
    ri.add_argument("folder")
    ri.add_argument("--basic", action="store_true")
    add_output(ri); ri.set_defaults(func=cmd_reid)

    sv = sub.add_parser("serve", help="run the local web UI (browser frontend for all tools)")
    sv.add_argument("--host", default="127.0.0.1", help="bind address (default: 127.0.0.1, local only)")
    sv.add_argument("--port", type=int, default=8700)
    sv.set_defaults(func=cmd_serve)

    return p


def main(argv: list[str] | None = None) -> int:
    # Report data can contain non-ASCII (EXIF strings, IDN hosts); don't let the console encoding crash us.
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr]
        except (AttributeError, ValueError):
            pass
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
