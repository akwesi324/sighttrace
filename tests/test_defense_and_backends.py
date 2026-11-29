import numpy as np
from PIL import Image

from sighttrace.defense import analyze_image, assess_dataset
from sighttrace.faceauth.backends import load_backend, BasicBackend


def test_deepfake_score_in_range(tmp_path):
    p = tmp_path / "img.jpg"
    rng = np.random.default_rng(0)
    Image.fromarray(rng.integers(0, 255, (128, 128, 3), dtype=np.uint8)).save(p, "JPEG", quality=92)
    report = analyze_image(p)
    score = report.summary["manipulation_score"]
    assert 0.0 <= score <= 1.0


def test_basic_backend_loads_offline():
    backend = load_backend(prefer="basic")
    assert isinstance(backend, BasicBackend)
    assert backend.robust is False


def test_cosine_self_similarity_is_one():
    v = np.array([0.2, 0.5, 0.1, 0.9], dtype=np.float64)
    assert abs(BasicBackend.cosine(v, v) - 1.0) < 1e-9
    assert abs(BasicBackend.cosine(v, -v) + 1.0) < 1e-9


def test_lbp_hist_normalised():
    face = (np.random.default_rng(1).integers(0, 255, (64, 64))).astype(np.uint8)
    hist = BasicBackend._lbp_hist(face)
    assert hist.shape == (256,)
    assert abs(hist.sum() - 1.0) < 1e-5


def test_reid_empty_folder(tmp_path):
    report = assess_dataset(tmp_path)
    assert report.summary["faces_found"] == 0
