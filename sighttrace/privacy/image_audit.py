"""Report the metadata a photo leaks: GPS location, device identity, timestamps, software.

This operates only on files the user passes in. It does not search for or identify people, and
it does not upload anything. For reverse-image awareness it builds search-engine URLs the user
can choose to open; it never submits the image anywhere.
"""
from __future__ import annotations

import os
from pathlib import Path
from urllib.parse import quote

from PIL import Image, ExifTags

from ..reporting import Report

_GPS = {v: k for k, v in ExifTags.GPSTAGS.items()}
_SENSITIVE_DEVICE_TAGS = {"Make", "Model", "LensModel", "BodySerialNumber", "SerialNumber", "CameraSerialNumber"}


def _ratio(x) -> float:
    try:
        return float(x)
    except (TypeError, ValueError):
        try:
            return x[0] / x[1]
        except (TypeError, ZeroDivisionError, IndexError):
            return 0.0


def _dms_to_deg(dms, ref) -> float | None:
    try:
        deg = _ratio(dms[0]) + _ratio(dms[1]) / 60.0 + _ratio(dms[2]) / 3600.0
    except (TypeError, IndexError):
        return None
    if ref in ("S", "W"):
        deg = -deg
    return round(deg, 6)


def _gps_coords(exif) -> tuple[float, float] | None:
    gps_ifd = exif.get_ifd(ExifTags.IFD.GPSInfo) if hasattr(ExifTags, "IFD") else None
    if not gps_ifd:
        raw = exif.get(34853)  # GPSInfo tag
        gps_ifd = raw if isinstance(raw, dict) else None
    if not gps_ifd:
        return None
    lat = gps_ifd.get(_GPS.get("GPSLatitude"))
    lat_ref = gps_ifd.get(_GPS.get("GPSLatitudeRef"))
    lon = gps_ifd.get(_GPS.get("GPSLongitude"))
    lon_ref = gps_ifd.get(_GPS.get("GPSLongitudeRef"))
    if not (lat and lon):
        return None
    dlat = _dms_to_deg(lat, lat_ref)
    dlon = _dms_to_deg(lon, lon_ref)
    if dlat is None or dlon is None:
        return None
    return dlat, dlon


def audit_image(path: str | os.PathLike, reverse_search: bool = False) -> Report:
    """Produce a privacy report for one image file."""
    p = Path(path)
    report = Report(tool="privacy/image-audit", target=p.name)
    if not p.is_file():
        report.add("high", "File not found", f"No file at {p}")
        return report

    try:
        with Image.open(p) as img:
            img.load()
            fmt, size, mode = img.format, img.size, img.mode
            exif = img.getexif()
    except Exception as exc:  # noqa: BLE001 - report any decode problem, don't crash
        report.add("medium", "Could not read image", str(exc))
        return report

    report.summary = {"format": fmt, "dimensions": f"{size[0]}x{size[1]}", "mode": mode,
                      "size_kb": round(p.stat().st_size / 1024, 1)}

    if not exif:
        report.add("info", "No EXIF metadata", "This image carries no embedded EXIF block.")
    else:
        named = {ExifTags.TAGS.get(tag, tag): val for tag, val in exif.items()}

        coords = _gps_coords(exif)
        if coords:
            lat, lon = coords
            report.add(
                "high", "GPS location embedded",
                "This photo pins where it was taken. Strip it before sharing publicly.",
                latitude=lat, longitude=lon,
                map=f"https://www.openstreetmap.org/?mlat={lat}&mlon={lon}#map=18/{lat}/{lon}",
            )

        device = {k: named[k] for k in _SENSITIVE_DEVICE_TAGS if named.get(k)}
        if device:
            serials = {k: v for k, v in device.items() if "Serial" in k}
            level = "high" if serials else "medium"
            report.add(level, "Device identity", "Camera/phone details can link photos to one device.", **device)

        for tag in ("DateTimeOriginal", "DateTime", "DateTimeDigitized"):
            if named.get(tag):
                report.add("low", "Capture timestamp", "", **{tag: str(named[tag])})
                break

        if named.get("Software"):
            report.add("info", "Software", "", software=str(named["Software"]))
        if named.get("Artist") or named.get("Copyright"):
            report.add("low", "Authorship fields", "",
                       artist=str(named.get("Artist", "")), copyright=str(named.get("Copyright", "")))

    if reverse_search:
        # Links only — the user decides whether to open them. Nothing is submitted here.
        name = quote(p.name)
        report.add(
            "info", "Reverse-image search links",
            "Open these yourself to check where a copy of this image may already appear online.",
            google_lens="https://lens.google.com/uploadbyurl?url=PASTE_PUBLIC_URL",
            tineye="https://tineye.com/search?url=PASTE_PUBLIC_URL",
            note=f"(for {name}; SightTrace does not upload the file)",
        )

    return report


# Backwards-friendly alias
audit = audit_image
