"""Shared HTTP helpers: a session with a clear User-Agent and DNS-over-HTTPS lookups.

Note on privacy: SightTrace never puts the operator's identity into outbound requests. The
User-Agent is a generic tool name, nothing about the user or their machine.
"""
from __future__ import annotations

import requests

UA = "SightTrace/1.0 (+defensive-recon)"
_session = requests.Session()
_session.headers.update({"User-Agent": UA})

DOH = "https://dns.google/resolve"


def get(url: str, timeout: int = 20, **kw) -> requests.Response:
    return _session.get(url, timeout=timeout, **kw)


def doh(name: str, rtype: str, timeout: int = 15) -> list[str]:
    """Resolve a DNS record type over HTTPS. Returns the answer data strings (possibly empty)."""
    try:
        r = _session.get(DOH, params={"name": name, "type": rtype}, timeout=timeout)
        r.raise_for_status()
        data = r.json()
    except (requests.RequestException, ValueError):
        return []
    return [a["data"].strip('"') for a in data.get("Answer", []) if "data" in a]
