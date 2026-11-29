"""Authorization scope and audit trail.

Every active reconnaissance action in SightTrace must name a target that falls inside an
explicit, attested scope. This is the control that separates authorized security testing from
surveillance: there is no "scan anything" path. Out-of-scope targets are refused, and every
checked target is written to an append-only audit log.
"""
from __future__ import annotations

import ipaddress
import json
import os
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

import yaml


class AuthorizationError(Exception):
    """Raised when an action is attempted outside the attested scope."""


@dataclass
class Scope:
    """An engagement scope the operator attests they are authorized to test."""

    domains: list[str] = field(default_factory=list)
    cidrs: list[str] = field(default_factory=list)
    authorized_by: str = ""
    attestation: str = ""
    engagement: str = ""
    expires: str | None = None
    source_path: str | None = None

    @classmethod
    def load(cls, path: str | os.PathLike) -> "Scope":
        data = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
        scope = cls(
            domains=[d.strip().lower().lstrip("*.") for d in data.get("domains", []) if d.strip()],
            cidrs=[c.strip() for c in data.get("cidrs", []) if c.strip()],
            authorized_by=str(data.get("authorized_by", "")).strip(),
            attestation=str(data.get("attestation", "")).strip(),
            engagement=str(data.get("engagement", "")).strip(),
            expires=data.get("expires"),
            source_path=str(path),
        )
        scope.validate()
        return scope

    def validate(self) -> None:
        if not self.attestation:
            raise AuthorizationError(
                "The scope file must include an 'attestation' confirming you are authorized to "
                "test these targets. SightTrace will not run active recon without it."
            )
        if not self.domains and not self.cidrs:
            raise AuthorizationError("The scope file lists no domains or CIDRs.")
        for cidr in self.cidrs:
            ipaddress.ip_network(cidr, strict=False)  # raises if malformed
        if self.expires:
            try:
                exp = datetime.fromisoformat(str(self.expires))
                if exp.tzinfo is None:
                    exp = exp.replace(tzinfo=timezone.utc)
                if exp < datetime.now(timezone.utc):
                    raise AuthorizationError(f"This scope expired on {self.expires}.")
            except ValueError as exc:
                raise AuthorizationError(f"Invalid 'expires' date: {self.expires}") from exc

    # -- membership -------------------------------------------------------
    def covers_domain(self, host: str) -> bool:
        host = host.strip().lower().rstrip(".")
        return any(host == d or host.endswith("." + d) for d in self.domains)

    def covers_ip(self, ip: str) -> bool:
        try:
            addr = ipaddress.ip_address(ip)
        except ValueError:
            return False
        return any(addr in ipaddress.ip_network(c, strict=False) for c in self.cidrs)

    def covers(self, target: str) -> bool:
        return self.covers_ip(target) or self.covers_domain(target)

    def require(self, target: str, action: str) -> None:
        """Assert a target is in scope, auditing the decision. Raises if it is not."""
        allowed = self.covers(target)
        audit(action=action, target=target, allowed=allowed, engagement=self.engagement)
        if not allowed:
            raise AuthorizationError(
                f"'{target}' is not within the authorized scope ({self.source_path}). "
                f"Add it to the scope file only if you are authorized to test it."
            )


def audit_path() -> Path:
    override = os.environ.get("SIGHTTRACE_AUDIT")
    if override:
        return Path(override)
    base = Path.home() / ".sighttrace"
    base.mkdir(parents=True, exist_ok=True)
    return base / "audit.log"


def audit(**entry) -> None:
    """Append one JSON line to the audit log. Best-effort; never blocks the action's result."""
    entry = {"ts": datetime.now(timezone.utc).isoformat(), **entry}
    try:
        with audit_path().open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry) + "\n")
    except OSError:
        pass
