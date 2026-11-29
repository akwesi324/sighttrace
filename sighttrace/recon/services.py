"""Active service probing — a light TCP-connect check of common ports.

This is the only active-network feature in SightTrace. It is refused unless the host is in scope
AND the caller explicitly opts in (``active=True``). It performs a plain TCP connect (no payloads,
no exploitation) to learn which common services are reachable.
"""
from __future__ import annotations

import socket

from ..authorization import AuthorizationError, Scope

COMMON_PORTS = {
    21: "ftp", 22: "ssh", 25: "smtp", 53: "dns", 80: "http", 110: "pop3",
    143: "imap", 443: "https", 445: "smb", 587: "smtp-submission", 993: "imaps",
    995: "pop3s", 3306: "mysql", 3389: "rdp", 5432: "postgres", 6379: "redis",
    8080: "http-alt", 8443: "https-alt",
}


def probe_services(host: str, scope: Scope, active: bool = False,
                   ports: list[int] | None = None, timeout: float = 1.5) -> list[dict]:
    if not active:
        raise AuthorizationError(
            "Service probing is an active check. Pass active=True (CLI: --active) to confirm you "
            "are authorized to probe this host."
        )
    scope.require(host, "recon.services")

    try:
        ip = socket.gethostbyname(host)
    except socket.gaierror:
        return []

    open_ports = []
    for port in (ports or sorted(COMMON_PORTS)):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.settimeout(timeout)
            if s.connect_ex((ip, port)) == 0:
                open_ports.append({"port": port, "service": COMMON_PORTS.get(port, "unknown"), "ip": ip})
    return open_ports
