"""Face detection + embedding backends.

Two backends, selected automatically:

* ``sface``  — OpenCV YuNet detector + SFace recognizer (ONNX). Accurate; needs the two model
  files (run ``sighttrace faceauth --fetch-models``). This is what production should use.
* ``basic``  — Haar-cascade detection (bundled with OpenCV) + a classical descriptor
  (equalised pixels + LBP histogram). Works fully offline with no downloads, but is a baseline
  only. Verification thresholds are looser and it is not robust to pose/lighting changes.

Both expose the same interface so the rest of the toolkit does not care which is active.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

MODELS_DIR = Path(os.environ.get("SIGHTTRACE_MODELS", Path.home() / ".sighttrace" / "models"))
YUNET_URL = "https://github.com/opencv/opencv_zoo/raw/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx"
SFACE_URL = "https://github.com/opencv/opencv_zoo/raw/main/models/face_recognition_sface/face_recognition_sface_2021dec.onnx"
YUNET_FILE = MODELS_DIR / "face_detection_yunet_2023mar.onnx"
SFACE_FILE = MODELS_DIR / "face_recognition_sface_2021dec.onnx"


@dataclass
class Face:
    box: tuple[int, int, int, int]       # x, y, w, h
    embedding: np.ndarray
    detect_score: float = 1.0


class FaceBackend:
    name = "base"
    #: Cosine similarity at/above which two faces are treated as the same person.
    match_threshold = 0.5
    #: Whether this backend produces robust, production-grade embeddings.
    robust = False

    def faces(self, image_bgr: np.ndarray) -> list[Face]:
        raise NotImplementedError

    @staticmethod
    def cosine(a: np.ndarray, b: np.ndarray) -> float:
        a = a.astype(np.float64).ravel()
        b = b.astype(np.float64).ravel()
        na, nb = np.linalg.norm(a), np.linalg.norm(b)
        if na == 0 or nb == 0:
            return 0.0
        return float(np.dot(a, b) / (na * nb))


class SFaceBackend(FaceBackend):
    name = "sface"
    match_threshold = 0.363  # OpenCV's recommended SFace cosine threshold
    robust = True

    def __init__(self) -> None:
        self._det = cv2.FaceDetectorYN.create(str(YUNET_FILE), "", (320, 320), 0.8, 0.3, 5000)
        self._rec = cv2.FaceRecognizerSF.create(str(SFACE_FILE), "")

    def faces(self, image_bgr: np.ndarray) -> list[Face]:
        h, w = image_bgr.shape[:2]
        self._det.setInputSize((w, h))
        _, dets = self._det.detect(image_bgr)
        out: list[Face] = []
        if dets is None:
            return out
        for d in dets:
            x, y, bw, bh = (int(v) for v in d[:4])
            aligned = self._rec.alignCrop(image_bgr, d)
            emb = self._rec.feature(aligned).flatten().copy()
            out.append(Face(box=(x, y, bw, bh), embedding=emb, detect_score=float(d[-1])))
        return out


class BasicBackend(FaceBackend):
    name = "basic"
    match_threshold = 0.82  # looser: classical descriptor, cooperative images only
    robust = False

    def __init__(self) -> None:
        cascade = Path(cv2.data.haarcascades) / "haarcascade_frontalface_default.xml"
        self._cascade = cv2.CascadeClassifier(str(cascade))

    def faces(self, image_bgr: np.ndarray) -> list[Face]:
        gray = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2GRAY)
        boxes = self._cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(60, 60))
        out: list[Face] = []
        for (x, y, w, h) in boxes:
            crop = gray[y:y + h, x:x + w]
            out.append(Face(box=(int(x), int(y), int(w), int(h)), embedding=self._descriptor(crop)))
        return out

    @staticmethod
    def _descriptor(face_gray: np.ndarray) -> np.ndarray:
        face = cv2.equalizeHist(cv2.resize(face_gray, (64, 64)))
        pixels = (face.astype(np.float32) / 255.0).ravel()
        lbp = BasicBackend._lbp_hist(face)
        vec = np.concatenate([pixels, lbp * 4.0])  # weight texture so it isn't swamped by raw pixels
        n = np.linalg.norm(vec)
        return vec / n if n else vec

    @staticmethod
    def _lbp_hist(face: np.ndarray) -> np.ndarray:
        img = face.astype(np.int16)
        c = img[1:-1, 1:-1]
        code = np.zeros_like(c, dtype=np.uint8)
        neighbours = [(-1, -1), (-1, 0), (-1, 1), (0, 1), (1, 1), (1, 0), (1, -1), (0, -1)]
        for bit, (dy, dx) in enumerate(neighbours):
            shifted = img[1 + dy:img.shape[0] - 1 + dy, 1 + dx:img.shape[1] - 1 + dx]
            code |= ((shifted >= c).astype(np.uint8) << bit)
        hist, _ = np.histogram(code, bins=256, range=(0, 256))
        hist = hist.astype(np.float32)
        s = hist.sum()
        return hist / s if s else hist


def models_available() -> bool:
    return YUNET_FILE.exists() and SFACE_FILE.exists()


def load_backend(prefer: str | None = None) -> FaceBackend:
    """Return the best available backend. ``prefer='basic'`` forces the offline one."""
    if prefer != "basic" and models_available():
        try:
            return SFaceBackend()
        except cv2.error:
            pass
    return BasicBackend()


def fetch_models() -> list[str]:
    """Download the YuNet + SFace ONNX models from the OpenCV Zoo. Needs network access."""
    import urllib.request

    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    saved = []
    for url, dest in ((YUNET_URL, YUNET_FILE), (SFACE_URL, SFACE_FILE)):
        if dest.exists():
            saved.append(f"{dest.name} (already present)")
            continue
        urllib.request.urlretrieve(url, dest)  # noqa: S310 - fixed, trusted OpenCV Zoo URLs
        saved.append(f"{dest.name} (downloaded)")
    return saved
