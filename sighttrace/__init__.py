"""SightTrace — a defensive security and privacy-audit toolkit.

Four tools in one, all consent-based and scope-bound:

* recon     — attack-surface mapping against an EXPLICIT, authorized scope only.
* faceauth  — 1:1 face verification and passive liveness for a login you defend.
* privacy   — "what does this image reveal about me": EXIF/metadata leakage on YOUR files.
* defense   — deepfake/manipulation heuristics and re-identification risk for a dataset you own.

SightTrace deliberately does NOT identify unknown people or locate individuals. It has no
face-search, no identity database, and no person tracking. See docs/ETHICS.md.
"""

__version__ = "1.0.0"
__all__ = ["__version__"]
