import pytest

from sighttrace.authorization import Scope, AuthorizationError


def make_scope(tmp_path, **over):
    data = {
        "engagement": "test",
        "authorized_by": "tester",
        "attestation": "I am authorized to test these.",
        "domains": ["acme.example"],
        "cidrs": ["203.0.113.0/24"],
    }
    data.update(over)
    import yaml
    p = tmp_path / "scope.yml"
    p.write_text(yaml.safe_dump(data), encoding="utf-8")
    return Scope.load(p)


def test_covers_domain_and_subdomains(tmp_path):
    s = make_scope(tmp_path)
    assert s.covers_domain("acme.example")
    assert s.covers_domain("mail.acme.example")
    assert not s.covers_domain("evil.example")
    assert not s.covers_domain("notacme.example")


def test_covers_ip_within_cidr(tmp_path):
    s = make_scope(tmp_path)
    assert s.covers_ip("203.0.113.42")
    assert not s.covers_ip("198.51.100.1")


def test_require_raises_out_of_scope(tmp_path):
    s = make_scope(tmp_path)
    with pytest.raises(AuthorizationError):
        s.require("evil.example", "test")
    s.require("acme.example", "test")  # in-scope: no raise


def test_missing_attestation_rejected(tmp_path):
    with pytest.raises(AuthorizationError):
        make_scope(tmp_path, attestation="")


def test_expired_scope_rejected(tmp_path):
    with pytest.raises(AuthorizationError):
        make_scope(tmp_path, expires="2000-01-01")


def test_audit_written(tmp_path, monkeypatch):
    log = tmp_path / "audit.log"
    monkeypatch.setenv("SIGHTTRACE_AUDIT", str(log))
    s = make_scope(tmp_path)
    try:
        s.require("evil.example", "unit")
    except AuthorizationError:
        pass
    s.require("acme.example", "unit")
    content = log.read_text(encoding="utf-8")
    assert "evil.example" in content and "acme.example" in content
    assert '"allowed": false' in content and '"allowed": true' in content
