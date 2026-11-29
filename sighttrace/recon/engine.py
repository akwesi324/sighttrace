"""Run a full scoped recon pass over every domain in the authorized scope."""
from __future__ import annotations

from ..authorization import Scope
from ..reporting import Report
from .subdomains import find_subdomains
from .dns_records import resolve_records
from .services import probe_services
from .breaches import check_domain

_RISKY_PORTS = {3306: "mysql", 5432: "postgres", 6379: "redis", 3389: "rdp", 445: "smb", 21: "ftp"}


def _email_hygiene(txt_records: list[str], report: Report, domain: str) -> None:
    joined = " ".join(txt_records).lower()
    if not any("v=spf1" in t.lower() for t in txt_records):
        report.add("medium", f"No SPF record on {domain}",
                   "Missing SPF makes the domain easier to spoof in phishing.")
    if "dmarc" not in joined:
        # DMARC lives on _dmarc.<domain>; absence here is a hint, confirmed by the dedicated lookup.
        report.add("info", f"Check DMARC for {domain}", "Confirm a _dmarc.{domain} policy exists.")


def run_recon(scope: Scope, active: bool = False, hibp_key: str | None = None,
              resolve: bool = True) -> Report:
    report = Report(tool="recon", target=", ".join(scope.domains))
    report.summary = {"engagement": scope.engagement or "(unnamed)",
                      "authorized_by": scope.authorized_by, "active_probing": active}

    all_hosts: list[str] = []
    for domain in scope.domains:
        subs = find_subdomains(domain, scope, resolve=resolve)
        live = [s for s in subs if s["resolves"]]
        all_hosts.extend(s["host"] for s in live)
        report.add("info", f"{domain}: {len(subs)} subdomains ({len(live)} resolving)",
                   "From certificate-transparency logs.",
                   hosts=", ".join(s["host"] for s in subs[:40]))

        records = resolve_records(domain, scope)
        if records.get("TXT"):
            _email_hygiene(records["TXT"], report, domain)
        report.add("info", f"DNS for {domain}", "", **{k: ", ".join(v[:6]) for k, v in records.items()})

        dmarc = resolve_records(f"_dmarc.{domain}", scope) if scope.covers(f"_dmarc.{domain}") else {}
        if "_dmarc." + domain and not dmarc.get("TXT"):
            report.add("medium", f"No DMARC policy on {domain}",
                       "Without DMARC, spoofed mail from this domain is harder to reject.")

        breach = check_domain(domain, scope, hibp_key)
        accounts = breach.get("breached_accounts") or {}
        if accounts:
            report.add("high", f"{domain}: {len(accounts)} breached aliases",
                       "Accounts on this domain appear in known breaches (HIBP).",
                       sample=", ".join(list(accounts)[:10]))

    if active:
        for host in sorted(set(all_hosts))[:50]:
            for svc in probe_services(host, scope, active=True):
                level = "high" if svc["port"] in _RISKY_PORTS else "low"
                report.add(level, f"Open {svc['service']} on {host}:{svc['port']}",
                           "Reachable service." if level == "low" else
                           "Sensitive service is reachable — confirm it should be internet-facing.",
                           ip=svc["ip"])
    else:
        report.add("info", "Active probing skipped",
                   "Run with --active to TCP-probe resolving hosts for open services.")
    return report
