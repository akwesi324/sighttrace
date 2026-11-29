"""Passive presentation-attack (spoof) heuristics.

A printout or a photo-of-a-screen tends to differ from a live capture in sharpness, texture
richness and screen-door/moire frequency patterns. Across video frames, a live subject also moves
and blinks. These are heuristics, not a guarantee: a login that matters should still use an active
challenge (turn your head, blink on cue). SightTrace says so in its output.
"""
from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np

from ..reporting import Report
from .backends import load_backend


def _sharpness(gray: np.ndarray) -> float:
    return float(cv2.Laplacian(gray, cv2.CV_64F).var())


def _highfreq_energy(gray: np.ndarray) -> float:
    f = np.fft.fftshift(np.fft.fft2(gray.astype(np.float32)))
    mag = np.abs(f)
    h, w = gray.shape
    cy, cx = h // 2, w // 2
    r = min(h, w) // 8
    mask = np.ones_like(mag, dtype=bool)
    mask[cy - r:cy + r, cx - r:cx + r] = False  # exclude low frequencies
    total = mag.sum()
    return float(mag[mask].sum() / total) if total else 0.0


def _screen_moire_peak(gray: np.ndarray) -> float:
    """Ratio of the strongest off-centre frequency peak to the mean — screens show periodic peaks."""
    f = np.abs(np.fft.fftshift(np.fft.fft2(gray.astype(np.float32))))
    h, w = gray.shape
    cy, cx = h // 2, w // 2
    f[cy - 3:cy + 3, cx - 3:cx + 3] = 0
    mean = f.mean()
    return float(f.max() / mean) if mean else 0.0


def assess_liveness(path: str | Path, backend=None) -> Report:
    backend = backend or load_backend()
    report = Report(tool="faceauth/liveness", target=Path(path).name)
    img = cv2.imread(str(path))
    if img is None:
        report.add("high", "Could not read image", str(path))
        return report

    faces = backend.faces(img)
    if not faces:
        report.add("medium", "No face detected", "Cannot assess liveness without a face.")
        return report

    x, y, w, h = max(faces, key=lambda f: f.box[2] * f.box[3]).box
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    face = gray[max(0, y):y + h, max(0, x):x + w]
    if face.size == 0:
        report.add("medium", "Face region empty", "")
        return report

    sharp = _sharpness(face)
    hf = _highfreq_energy(face)
    moire = _screen_moire_peak(face)

    # Simple, transparent scoring. Live captures: reasonable sharpness, rich high-freq texture,
    # no dominant periodic peak. Spoofs trend to low sharpness / low texture / high moire peak.
    score = 0.0
    score += min(sharp / 120.0, 1.0) * 0.45
    score += min(hf / 0.45, 1.0) * 0.35
    score += (1.0 - min(moire / 400.0, 1.0)) * 0.20
    score = round(float(np.clip(score, 0, 1)), 3)

    label = "likely live" if score >= 0.6 else ("uncertain" if score >= 0.4 else "likely spoof")
    level = "info" if score >= 0.6 else ("low" if score >= 0.4 else "high")
    report.summary = {"liveness_score": score, "verdict": label}
    report.add(level, f"Liveness: {label}",
               "Passive single-image estimate.",
               sharpness=round(sharp, 1), high_freq_energy=round(hf, 3), moire_peak=round(moire, 1))
    report.add("info", "Passive check only",
               "For a login that matters, add an active challenge (blink/turn on cue) and a frame "
               "sequence; single-image liveness can be fooled by a high-quality replay.")
    return report
