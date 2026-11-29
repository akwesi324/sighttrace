"""1:1 face verification: are these two images the same cooperative person?"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

from ..reporting import Report
from .backends import FaceBackend, Face, load_backend


@dataclass
class VerifyResult:
    match: bool
    similarity: float
    threshold: float
    backend: str
    robust: bool
    warnings: list[str]

    def to_report(self, a_name: str, b_name: str) -> Report:
        r = Report(tool="faceauth/verify", target=f"{a_name} vs {b_name}")
        r.summary = {
            "similarity": round(self.similarity, 3),
            "threshold": self.threshold,
            "backend": self.backend,
            "decision": "MATCH" if self.match else "NO MATCH",
        }
        level = "info" if self.match else "medium"
        r.add(level, "MATCH" if self.match else "NO MATCH",
              f"Cosine similarity {self.similarity:.3f} vs threshold {self.threshold}.")
        if not self.robust:
            r.add("low", "Baseline backend in use",
                  "The offline 'basic' backend is a baseline only. For a real login, fetch the "
                  "SFace model (`sighttrace faceauth --fetch-models`) and re-run.")
        for w in self.warnings:
            r.add("medium", "Caution", w)
        return r


def _largest_face(faces: list[Face]) -> Face | None:
    return max(faces, key=lambda f: f.box[2] * f.box[3], default=None)


def _read(path: str | Path) -> np.ndarray:
    img = cv2.imread(str(path))
    if img is None:
        raise ValueError(f"Could not read image: {path}")
    return img


def verify_images(path_a: str | Path, path_b: str | Path,
                  backend: FaceBackend | None = None) -> VerifyResult:
    backend = backend or load_backend()
    warnings: list[str] = []

    faces_a = backend.faces(_read(path_a))
    faces_b = backend.faces(_read(path_b))
    for name, faces in (("reference", faces_a), ("candidate", faces_b)):
        if len(faces) == 0:
            warnings.append(f"No face detected in the {name} image.")
        elif len(faces) > 1:
            warnings.append(f"{len(faces)} faces in the {name} image; using the largest.")

    fa, fb = _largest_face(faces_a), _largest_face(faces_b)
    if fa is None or fb is None:
        return VerifyResult(False, 0.0, backend.match_threshold, backend.name, backend.robust, warnings)

    similarity = FaceBackend.cosine(fa.embedding, fb.embedding)
    return VerifyResult(
        match=similarity >= backend.match_threshold,
        similarity=similarity,
        threshold=backend.match_threshold,
        backend=backend.name,
        robust=backend.robust,
        warnings=warnings,
    )
