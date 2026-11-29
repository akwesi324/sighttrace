"""Scoped attack-surface reconnaissance.

Everything here is bound to an authorized :class:`~sighttrace.authorization.Scope`. Passive
collection (certificate-transparency logs, DNS over HTTPS, document metadata) is the default;
active probing (TCP service checks) must be explicitly enabled and is still refused for any host
outside the scope.
"""
from .engine import run_recon  # noqa: F401
from .subdomains import find_subdomains  # noqa: F401
from .dns_records import resolve_records  # noqa: F401
from .services import probe_services  # noqa: F401
from .doc_metadata import extract_from_url  # noqa: F401
