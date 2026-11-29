"""Extract leaked metadata from documents hosted on an in-scope domain.

Office files and PDFs routinely carry author names, usernames, software versions and internal
paths. Surfacing this against your own estate shows what an attacker could harvest. Only URLs whose
host is in scope are fetched.
"""
from __future__ import annotations

import io
import re
import zipfile
from urllib.parse import urlparse
from xml.etree import ElementTree as ET

from ..authorization import Scope
from ._http import get

_PDF_FIELDS = {
    "Author": rb"/Author\s*\(([^)]*)\)",
    "Creator": rb"/Creator\s*\(([^)]*)\)",
    "Producer": rb"/Producer\s*\(([^)]*)\)",
    "CreationDate": rb"/CreationDate\s*\(([^)]*)\)",
}


def _office_metadata(content: bytes) -> dict:
    meta: dict[str, str] = {}
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as z:
            names = set(z.namelist())
            for part in ("docProps/core.xml", "docProps/app.xml"):
                if part not in names:
                    continue
                root = ET.fromstring(z.read(part))
                for elem in root.iter():
                    tag = elem.tag.rsplit("}", 1)[-1]
                    if tag in {"creator", "lastModifiedBy", "company", "Application",
                               "Manager", "revision", "AppVersion"} and elem.text:
                        meta[tag] = elem.text.strip()
    except (zipfile.BadZipFile, ET.ParseError):
        pass
    return meta


def _pdf_metadata(content: bytes) -> dict:
    meta: dict[str, str] = {}
    head = content[:200_000]
    for field, pattern in _PDF_FIELDS.items():
        m = re.search(pattern, head)
        if m:
            try:
                meta[field] = m.group(1).decode("latin-1", "replace").strip()
            except Exception:  # noqa: BLE001
                pass
    return meta


def extract_from_url(url: str, scope: Scope) -> dict:
    host = urlparse(url).hostname or ""
    scope.require(host, "recon.doc_metadata")
    result = {"url": url, "metadata": {}, "error": None}
    try:
        r = get(url, timeout=30)
        r.raise_for_status()
        content = r.content
    except Exception as exc:  # noqa: BLE001
        result["error"] = str(exc)
        return result

    lower = url.lower()
    if lower.endswith((".docx", ".xlsx", ".pptx")):
        result["metadata"] = _office_metadata(content)
    elif lower.endswith(".pdf") or content[:4] == b"%PDF":
        result["metadata"] = _pdf_metadata(content)
    else:
        result["error"] = "Unsupported type (handles .docx/.xlsx/.pptx/.pdf)."
    return result
