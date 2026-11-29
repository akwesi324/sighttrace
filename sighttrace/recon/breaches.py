"""Breach exposure for a domain you control, via Have I Been Pwned.

HIBP's domain-search API only returns data for domains you have verified you own on their platform,
and it requires your own API key. SightTrace just relays that check for an in-scope domain; it does
not look up individual people or arbitrary domains.
"""
from __future__ import annotations

import os

from ..authorization import Scope
from ._http import get


def check_domain(domain: str, scope: Scope, api_key: str | None = None) -> dict:
    scope.require(domain, "recon.breaches")
    key = api_key or os.environ.get("SIGHTTRACE_HIBP_KEY")
    if not key:
        return {"domain": domain, "configured": False,
                "note": "Set SIGHTTRACE_HIBP_KEY (your HIBP key) to enable breach checks."}
    try:
        r = get(f"https://haveibeenpwned.com/api/v3/breacheddomain/{domain}",
                headers={"hibp-api-key": key}, timeout=30)
        if r.status_code == 404:
            return {"domain": domain, "configured": True, "breached_accounts": {}}
        r.raise_for_status()
        return {"domain": domain, "configured": True, "breached_accounts": r.json()}
    except Exception as exc:  # noqa: BLE001
        return {"domain": domain, "configured": True, "error": str(exc)}
