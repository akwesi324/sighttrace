"""A small, dependency-free local web backend for SightTrace.

Binds to 127.0.0.1 only and wraps the same library the CLI uses. The browser sends images as
base64 JSON (so there is no multipart parsing and no extra dependencies), the server runs the
chosen tool on a temporary file, and returns the unified report as JSON.

This is a local tool for the operator's own machine. The ethics still apply: recon needs an
authorized scope with an attestation, and there is no face-search or person-location endpoint.
"""
from __future__ import annotations

import base64
import json
import os
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from .authorization import AuthorizationError, Scope
from .defense import analyze_image, assess_dataset
from .faceauth import assess_liveness, load_backend, verify_images
from .faceauth.backends import models_available
from .privacy import audit_image
from .recon import run_recon

WEB_DIR = Path(__file__).resolve().parent.parent / "web"
_STATIC = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/index.html": ("index.html", "text/html; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
    "/black-ninja.svg": ("black-ninja.svg", "image/svg+xml"),
}
MAX_BODY = 40 * 1024 * 1024  # 40 MB cap on a request body


def _decode_image(payload: str) -> bytes:
    """Decode a base64 image, tolerating a data: URL prefix."""
    if "," in payload and payload.strip().startswith("data:"):
        payload = payload.split(",", 1)[1]
    return base64.b64decode(payload)


def _temp_image(data: bytes, filename: str | None) -> str:
    suffix = Path(filename or "upload.jpg").suffix or ".jpg"
    fd, path = tempfile.mkstemp(suffix=suffix, prefix="sighttrace-")
    with os.fdopen(fd, "wb") as fh:
        fh.write(data)
    return path


class Handler(BaseHTTPRequestHandler):
    server_version = "SightTrace/1.0"

    # -- plumbing ---------------------------------------------------------
    def log_message(self, fmt, *args):  # quieter console
        pass

    def _send_json(self, obj, status=200):
        body = json.dumps(obj, default=str).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self) -> dict:
        length = int(self.headers.get("Content-Length", 0))
        if length <= 0 or length > MAX_BODY:
            raise ValueError("Empty or oversized request body.")
        return json.loads(self.rfile.read(length).decode("utf-8"))

    # -- GET: static + health --------------------------------------------
    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/api/health":
            backend = load_backend()
            return self._send_json({
                "status": "ok",
                "face_backend": backend.name,
                "face_backend_robust": backend.robust,
                "sface_models_available": models_available(),
            })
        if path in _STATIC:
            name, ctype = _STATIC[path]
            file = WEB_DIR / name
            if not file.is_file():
                return self._send_json({"error": f"missing {name}"}, 404)
            data = file.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return
        self._send_json({"error": "not found"}, 404)

    # -- POST: the tools --------------------------------------------------
    def do_POST(self):
        path = urlparse(self.path).path
        routes = {
            "/api/privacy": self._privacy,
            "/api/deepfake": self._deepfake,
            "/api/liveness": self._liveness,
            "/api/verify": self._verify,
            "/api/reid": self._reid,
            "/api/recon": self._recon,
        }
        handler = routes.get(path)
        if handler is None:
            return self._send_json({"error": "not found"}, 404)
        try:
            body = self._read_json()
        except (ValueError, json.JSONDecodeError) as exc:
            return self._send_json({"error": f"Bad request: {exc}"}, 400)
        try:
            handler(body)
        except AuthorizationError as exc:
            self._send_json({"error": str(exc)}, 403)
        except Exception as exc:  # noqa: BLE001 - never leak a stack trace to the browser
            self._send_json({"error": f"{type(exc).__name__}: {exc}"}, 500)

    def _run_on_image(self, body, fn, **extra):
        path = _temp_image(_decode_image(body["image"]), body.get("filename"))
        try:
            report = fn(path, **extra)
        finally:
            try:
                os.unlink(path)
            except OSError:
                pass
        self._send_json(report.to_dict())

    def _privacy(self, body):
        self._run_on_image(body, audit_image, reverse_search=bool(body.get("reverse_search")))

    def _deepfake(self, body):
        self._run_on_image(body, analyze_image)

    def _liveness(self, body):
        backend = load_backend(prefer="basic" if body.get("basic") else None)
        self._run_on_image(body, assess_liveness, backend=backend)

    def _verify(self, body):
        ref = _temp_image(_decode_image(body["reference"]), body.get("reference_name"))
        cand = _temp_image(_decode_image(body["candidate"]), body.get("candidate_name"))
        try:
            backend = load_backend(prefer="basic" if body.get("basic") else None)
            result = verify_images(ref, cand, backend=backend)
            report = result.to_report(body.get("reference_name", "reference"),
                                      body.get("candidate_name", "candidate"))
        finally:
            for p in (ref, cand):
                try:
                    os.unlink(p)
                except OSError:
                    pass
        self._send_json(report.to_dict())

    def _reid(self, body):
        images = body.get("images", [])
        tmpdir = tempfile.mkdtemp(prefix="sighttrace-reid-")
        try:
            for i, item in enumerate(images):
                name = item.get("filename") or f"img{i}.jpg"
                (Path(tmpdir) / f"{i:03d}_{Path(name).name}").write_bytes(_decode_image(item["image"]))
            backend = load_backend(prefer="basic" if body.get("basic") else None)
            report = assess_dataset(tmpdir, backend=backend)
        finally:
            for f in Path(tmpdir).glob("*"):
                try:
                    f.unlink()
                except OSError:
                    pass
            try:
                os.rmdir(tmpdir)
            except OSError:
                pass
        self._send_json(report.to_dict())

    def _recon(self, body):
        scope_yaml = body.get("scope_yaml", "")
        if not scope_yaml.strip():
            raise AuthorizationError("Paste an authorized scope (YAML) to run recon.")
        fd, path = tempfile.mkstemp(suffix=".yml", prefix="sighttrace-scope-")
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(scope_yaml)
        try:
            scope = Scope.load(path)
            report = run_recon(scope, active=bool(body.get("active")),
                               hibp_key=body.get("hibp_key") or None)
        finally:
            try:
                os.unlink(path)
            except OSError:
                pass
        self._send_json(report.to_dict())


def serve(host: str = "127.0.0.1", port: int = 8700) -> None:
    httpd = ThreadingHTTPServer((host, port), Handler)
    url = f"http://{host}:{port}/"
    print(f"SightTrace web UI running at {url}")
    print("Local only. Press Ctrl+C to stop.")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping SightTrace.")
    finally:
        httpd.server_close()


if __name__ == "__main__":
    serve()
