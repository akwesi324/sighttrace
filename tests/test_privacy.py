from PIL import Image

from sighttrace.privacy.image_audit import audit_image, _dms_to_deg


def test_dms_to_deg_south_is_negative():
    # 5°33'21.6" S  -> about -5.556
    val = _dms_to_deg([5, 33, 21.6], "S")
    assert abs(val - (-5.556)) < 0.001


def test_dms_to_deg_east_positive():
    val = _dms_to_deg([0, 10, 55.2], "E")
    assert val > 0


def test_audit_plain_image_reports_no_exif(tmp_path):
    p = tmp_path / "plain.png"
    Image.new("RGB", (64, 48), (120, 120, 120)).save(p)
    report = audit_image(p)
    titles = [f.title for f in report.findings]
    assert "No EXIF metadata" in titles
    assert report.summary["dimensions"] == "64x48"


def test_audit_missing_file():
    report = audit_image("does-not-exist.jpg")
    assert report.highest() == "high"
