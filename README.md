# SightTrace

**A defensive security & privacy-audit toolkit.** Four tools in one, all consent-based and
scope-bound. Python, OpenCV, Pillow, NumPy.

> SightTrace does **not** identify unknown people or track anyone's location. It has no face search,
> no identity database, and no person tracking. See [docs/ETHICS.md](docs/ETHICS.md).

| Tool | What it does |
|---|---|
| `recon` | Map the attack surface of an **authorized** scope: subdomains (CT logs), DNS, email hygiene (SPF/DMARC), document-metadata leakage, breach exposure (HIBP), and — opt-in — open services. |
| `faceauth` | **1:1** face verification and passive liveness for a login you operate. |
| `privacy` | Audit what **your own** images leak: GPS, device identity, timestamps, software. |
| `deepfake` / `reid` | Flag likely image manipulation, and gauge a face dataset's re-identification risk. |

## Install

```bash
cd sighttrace
python -m pip install -r requirements.txt
# or: python -m pip install -e .   (gives you a `sighttrace` command)
```

Everything runs **offline** out of the box. The face tools use a bundled OpenCV Haar backend by
default; for production-grade accuracy, fetch the SFace model once:

```bash
python -m sighttrace faceauth fetch-models
```

## Web UI

A local browser console for all the tools (dependency-free; Python stdlib, bound to `127.0.0.1`):

```bash
python -m sighttrace serve          # then open http://127.0.0.1:8700
```

The page sends images to the local backend as base64 and renders the same reports the CLI prints.
Nothing leaves your machine except the network lookups that `recon` makes against the scope you
authorize. The server does not expose a face-search or person-location endpoint.

## Use (CLI)

```bash
# Privacy: what does this photo reveal about me?
python -m sighttrace privacy my_photo.jpg --reverse-search

# Deepfake / manipulation heuristic
python -m sighttrace deepfake suspicious.jpg

# Face verification for a login you run (1:1, cooperative images)
python -m sighttrace faceauth verify enrolled.jpg login_attempt.jpg
python -m sighttrace faceauth liveness login_attempt.jpg

# Re-identification risk for a dataset you own
python -m sighttrace reid ./event_photos

# Scoped recon (requires an authorized scope file)
cp examples/scope.example.yml scope.yml   # then edit it
python -m sighttrace recon --scope scope.yml
python -m sighttrace recon --scope scope.yml --active        # also probe open services
python -m sighttrace doc-meta https://acme-corp.example/report.pdf --scope scope.yml
```

Add `--json out.json` or `--markdown` to any command for machine-readable or report output.

### The scope file is the safety control

`recon` refuses any target that is not inside the scope file, and refuses to run at all without an
`attestation` that you are authorized. Every target it checks is written to an append-only audit log
at `~/.sighttrace/audit.log`. See [examples/scope.example.yml](examples/scope.example.yml).

## Layout

```
sighttrace/
  authorization.py   scope loading, in/out-of-scope checks, audit log
  reporting.py       unified Report (console / JSON / Markdown)
  recon/             subdomains, dns, services, breaches, doc metadata, engine
  faceauth/          detection+embedding backends, 1:1 verify, liveness
  privacy/           EXIF / metadata leakage auditor
  defense/           deepfake heuristics, re-identification risk
  server.py          local web backend (stdlib http.server)
web/                 browser frontend (index.html, app.js, style.css)
tests/               pytest suite
examples/            scope.example.yml
docs/ETHICS.md       what it does and the lines it will not cross
```

## Tests

```bash
python -m pytest -q
```

## Accuracy & honesty

The offline `basic` face backend is a baseline for demos and cooperative 1:1 checks, not a
production matcher — run `faceauth fetch-models` for the accurate SFace backend. The deepfake and
liveness checks are **heuristics**: useful to prioritise human review, not proof on their own. Each
report says so in its output.

---

<img src="web/black-ninja.svg" alt="" width="44" align="middle"> © 2026 MaskedOps. All rights reserved.
