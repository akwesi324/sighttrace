"""1:1 face verification and passive liveness for an authentication flow you operate.

This package verifies that two images are (or are not) the same cooperative person, and estimates
whether a presented image is a live capture or a spoof (printout/screen). It performs NO 1:N search
and holds no identity gallery — it cannot answer "who is this?", only "is this the enrolled person?".
"""
from .backends import load_backend, FaceBackend  # noqa: F401
from .verify import verify_images, VerifyResult  # noqa: F401
from .liveness import assess_liveness  # noqa: F401
