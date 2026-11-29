"""Passive subdomain discovery from certificate-transparency logs (crt.sh)."""
from __future__ import annotations

from ..authorization import Scope
from ._http import get, doh


def _from_crtsh(domain: str) -> set[str]:
    found: set[str] = set()
    try:
        r = get(f"https://crt.sh/?q=%25.{domain}&output=json", timeout=30)
        r.raise_for_status()
        for row in r.json():
            for name in str(row.get("name_value", "")).splitlines():
                name = name.strip().lower().lstrip("*.")
                if name.endswith(domain) and " " not in name:
                    found.add(name)
    except Exception:  # noqa: BLE001 - crt.sh is flaky; return whatever we got
        pass
    return found


def find_subdomains(domain: str, scope: Scope, resolve: bool = True) -> list[dict]:
    """Return discovered subdomains of an in-scope domain, optionally confirming which resolve."""
    scope.require(domain, "recon.subdomains")
    names = _from_crtsh(domain)
    names.add(domain)

    results = []
    for name in sorted(names):
        entry = {"host": name, "resolves": None, "addresses": []}
        if resolve:
            addrs = doh(name, "A")
            entry["addresses"] = addrs
            entry["resolves"] = bool(addrs)
        results.append(entry)
    return results
