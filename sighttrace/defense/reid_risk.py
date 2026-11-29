"""Re-identification risk for a face dataset an organisation owns.

Given a folder of images your org holds (e.g. an internal directory, event photos), this estimates
how easily each pictured person could be re-identified, so you can decide what to blur, down-res or
remove before sharing. It works only on the folder you point it at and keeps all analysis local.
"""
from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np

from ..reporting import Report
from ..faceauth.backends import load_backend

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".bmp", ".webp", ".tif", ".tiff"}


def _risk_for_face_size(w: int, h: int) -> tuple[str, float]:
    edge = min(w, h)
    if edge >= 160:
        return "high", 1.0           # crisp, large face — highly re-identifiable
    if edge >= 90:
        return "medium", 0.6
    if edge >= 50:
        return "low", 0.3
    return "info", 0.1


def assess_dataset(folder: str | Path, backend=None) -> Report:
    backend = backend or load_backend()
    folder = Path(folder)
    report = Report(tool="defense/reid-risk", target=str(folder))
    if not folder.is_dir():
        report.add("high", "Not a folder", f"{folder} is not a directory.")
        return report

    files = [p for p in sorted(folder.rglob("*")) if p.suffix.lower() in IMAGE_EXTS]
    embeddings: list[np.ndarray] = []
    per_image = []
    total_faces = 0
    high = 0

    for p in files:
        img = cv2.imread(str(p))
        if img is None:
            continue
        faces = backend.faces(img)
        total_faces += len(faces)
        worst = "info"
        worst_val = 0.0
        for f in faces:
            embeddings.append(f.embedding)
            level, val = _risk_for_face_size(f.box[2], f.box[3])
            if val > worst_val:
                worst, worst_val = level, val
        if faces:
            if worst == "high":
                high += 1
            per_image.append((p.name, len(faces), worst))

    # Distinctiveness: a face with few near-duplicates in the set is easier to single out.
    distinctiveness = None
    if len(embeddings) >= 2:
        sims = []
        arr = embeddings
        for i in range(len(arr)):
            best = max((backend.cosine(arr[i], arr[j]) for j in range(len(arr)) if j != i), default=0.0)
            sims.append(best)
        distinctiveness = round(float(1.0 - np.mean(sims)), 3)

    report.summary = {
        "images_scanned": len([p for p in files]),
        "images_with_faces": len(per_image),
        "faces_found": total_faces,
        "high_risk_images": high,
        "mean_distinctiveness": distinctiveness,
        "backend": backend.name,
    }
    if total_faces == 0:
        report.add("info", "No faces found", "Nothing to re-identify in this folder.")
        return report

    if high:
        report.add("high", f"{high} image(s) with large, clear faces",
                   "Large frontal faces are the most re-identifiable. Consider blurring faces or "
                   "down-resolving before any external sharing.")
    for name, n, level in sorted(per_image, key=lambda t: t[2] != "high"):
        report.add(level, name, f"{n} face(s), worst re-id risk: {level}")
    report.add("info", "Mitigations",
               "Blur/pixelate faces, reduce resolution, strip EXIF (see `sighttrace privacy`), and "
               "limit who can access the originals.")
    return report
