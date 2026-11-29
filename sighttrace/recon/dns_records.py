"""DNS record collection over DoH for an in-scope host."""
from __future__ import annotations

from ..authorization import Scope
from ._http import doh

RECORD_TYPES = ("A", "AAAA", "MX", "NS", "TXT", "CNAME", "SOA")


def resolve_records(host: str, scope: Scope) -> dict[str, list[str]]:
    scope.require(host, "recon.dns")
    return {rt: doh(host, rt) for rt in RECORD_TYPES if doh(host, rt)}
