"""Image-manipulation heuristics (ELA, spectral artifacts, noise consistency).

These flag *possible* editing or synthetic generation for a human to review. They are indicative,
not proof: compression, resizing and filters can raise the signals, and a careful forgery can lower
them. Use this to prioritise review, not to make an automated accusation.
"""
from __future__ import annotations

import io
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops

from ..reporting import Report


def _ela(img: Image.Image, quality: int = 90) -> np.ndarray:
    buf = io.BytesIO()
    img.convert("RGB").save(buf, "JPEG", quality=quality)
    buf.seek(0)
    resaved = Image.open(buf)
    diff = ImageChops.difference(img.convert("RGB"), resaved)
    return np.asarray(diff, dtype=np.float32)


def _spectral_artifact(gray: np.ndarray) -> float:
    """Energy concentrated in a regular high-frequency grid is a common GAN/upsampling fingerprint."""
    f = np.abs(np.fft.fftshift(np.fft.fft2(gray)))
    h, w = gray.shape
    cy, cx = h // 2, w // 2
    f[cy - 5:cy + 5, cx - 5:cx + 5] = 0
    ring = f[cy // 2:cy + cy // 2, cx // 2:cx + cx // 2]
    return float(ring.std() / (f.mean() + 1e-6))


def _noise_inconsistency(gray: np.ndarray, block: int = 32) -> float:
    """Std-dev of per-block noise levels; a splice from another source shows uneven noise."""
    hp = gray - np.asarray(Image.fromarray(gray.astype(np.uint8)).resize(
        (max(1, gray.shape[1] // 2), max(1, gray.shape[0] // 2))).resize(
        (gray.shape[1], gray.shape[0])), dtype=np.float32)
    levels = []
    for y in range(0, gray.shape[0] - block, block):
        for x in range(0, gray.shape[1] - block, block):
            levels.append(hp[y:y + block, x:x + block].std())
    if not levels:
        return 0.0
    levels = np.array(levels)
    return float(levels.std() / (levels.mean() + 1e-6))


def analyze_image(path: str | Path) -> Report:
    report = Report(tool="defense/deepfake", target=Path(path).name)
    try:
        with Image.open(path) as im:
            im.load()
            rgb = im.convert("RGB")
    except Exception as exc:  # noqa: BLE001
        report.add("high", "Could not read image", str(exc))
        return report

    gray = np.asarray(rgb.convert("L"), dtype=np.float32)
    ela = _ela(rgb)
    ela_mean = float(ela.mean())
    ela_hot = float((ela.max(axis=2) > 40).mean())  # fraction of strongly-differing pixels
    spectral = _spectral_artifact(gray)
    noise = _noise_inconsistency(gray)

    # Normalise each signal to ~0..1 and average into an indicative score.
    s_ela = min(ela_hot / 0.15, 1.0)
    s_spec = min(spectral / 3.0, 1.0)
    s_noise = min(noise / 0.8, 1.0)
    score = round(float(np.clip(0.45 * s_ela + 0.3 * s_spec + 0.25 * s_noise, 0, 1)), 3)

    verdict = "likely authentic" if score < 0.4 else ("review recommended" if score < 0.65 else "manipulation likely")
    level = "info" if score < 0.4 else ("medium" if score < 0.65 else "high")
    report.summary = {"manipulation_score": score, "verdict": verdict}
    report.add(level, f"Manipulation score {score:.2f} — {verdict}",
               "Heuristic signals (indicative, not proof):",
               ela_mean=round(ela_mean, 2), ela_hot_fraction=round(ela_hot, 3),
               spectral_artifact=round(spectral, 2), noise_inconsistency=round(noise, 2))
    if ela_hot > 0.15:
        report.add("medium", "Localised ELA hot-spots",
                   "Some regions re-compress very differently from the rest — a classic edited-region sign.")
    report.add("info", "How to read this",
               "High scores warrant a human look and provenance checks (C2PA/metadata, source).")
    return report
