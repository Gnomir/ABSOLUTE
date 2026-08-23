"""
Tests for utils.validators.get_real_client_ip -- trusted-proxy IP extraction.

K-92 (audit/findings/K.md, 2026-08-23): the previous default
(_DEFAULT_TRUSTED_CIDRS = whole RFC 1918 space) trusted ANY docker-bridge
peer, including medicine-portal's Next.js container -- whose rewrites() is
a naive pass-through that forwards a client-supplied X-Real-IP/
X-Forwarded-For header unmodified. Live-verified exploit: a hand-set
X-Real-IP reached the API and was accepted as the "real" client IP,
bypassing rate limiting, license brute-force lockout, and license IP/24
binding. Fixed by defaulting to trust NOTHING unless TRUSTED_PROXY_CIDRS is
explicitly configured. This file did not exist before that fix -- the
function's real trust logic (as opposed to a mocked stand-in) had zero
test coverage.
"""
import os
from unittest.mock import MagicMock

import pytest

from utils.validators import get_real_client_ip


def _make_request(peer_ip: str, headers: dict) -> MagicMock:
    # A plain dict already implements .get(key, default) with the exact
    # signature get_real_client_ip() calls -- no need to fake FastAPI's
    # real Headers object.
    req = MagicMock()
    req.client.host = peer_ip
    req.headers = dict(headers)
    return req


class TestSecureByDefault:
    """No TRUSTED_PROXY_CIDRS set -> trust nothing, even from a private-range peer."""

    def setup_method(self):
        os.environ.pop("TRUSTED_PROXY_CIDRS", None)

    def test_spoofed_x_real_ip_from_docker_bridge_peer_is_ignored(self):
        # Exact K-92 reproduction: peer is a docker-bridge IP (like the
        # Next.js container's), attacker-controlled X-Real-IP header present.
        req = _make_request("172.18.0.7", {"X-Real-IP": "203.0.113.88"})
        assert get_real_client_ip(req) == "172.18.0.7"

    def test_spoofed_x_forwarded_for_from_docker_bridge_peer_is_ignored(self):
        req = _make_request("172.18.0.7", {"X-Forwarded-For": "203.0.113.88, 10.0.0.5"})
        assert get_real_client_ip(req) == "172.18.0.7"

    def test_spoofed_headers_from_loopback_peer_are_ignored(self):
        req = _make_request("127.0.0.1", {"X-Real-IP": "203.0.113.88"})
        assert get_real_client_ip(req) == "127.0.0.1"

    def test_external_client_no_headers_returns_own_ip(self):
        req = _make_request("203.0.113.5", {})
        assert get_real_client_ip(req) == "203.0.113.5"


class TestExplicitTrustConfigured:
    """TRUSTED_PROXY_CIDRS set -> only headers from a peer inside it are honored."""

    def setup_method(self):
        os.environ["TRUSTED_PROXY_CIDRS"] = "172.20.0.0/16"

    def teardown_method(self):
        os.environ.pop("TRUSTED_PROXY_CIDRS", None)

    def test_x_real_ip_honored_from_trusted_nginx_peer(self):
        # nginx's proxy_set_header X-Real-IP $remote_addr overwrites this
        # unconditionally in the real deployment -- the header value here
        # models nginx's own correctly-set output, not client input.
        req = _make_request("172.20.0.5", {"X-Real-IP": "198.51.100.42"})
        assert get_real_client_ip(req) == "198.51.100.42"

    def test_x_forwarded_for_fallback_when_x_real_ip_absent(self):
        req = _make_request("172.20.0.5", {"X-Forwarded-For": "198.51.100.42, 172.20.0.5"})
        assert get_real_client_ip(req) == "198.51.100.42"

    def test_headers_from_peer_outside_trusted_cidr_still_ignored(self):
        # A peer outside the configured range (e.g. a spoofed header sent
        # directly to a port that isn't behind the trusted proxy) is not
        # trusted just because the header is present.
        req = _make_request("172.18.0.7", {"X-Real-IP": "198.51.100.42"})
        assert get_real_client_ip(req) == "172.18.0.7"

    def test_malformed_x_real_ip_falls_back_to_x_forwarded_for(self):
        req = _make_request("172.20.0.5", {"X-Real-IP": "", "X-Forwarded-For": "198.51.100.9"})
        assert get_real_client_ip(req) == "198.51.100.9"


class TestEdgeCases:
    def setup_method(self):
        os.environ.pop("TRUSTED_PROXY_CIDRS", None)

    def test_no_client_returns_unknown(self):
        req = MagicMock()
        req.client = None
        req.headers = {}
        assert get_real_client_ip(req) == "unknown"

    def test_malformed_peer_ip_falls_through_safely(self):
        req = _make_request("not-an-ip", {"X-Real-IP": "203.0.113.88"})
        assert get_real_client_ip(req) == "not-an-ip"

    def test_malformed_trusted_cidr_entry_is_skipped_not_fatal(self):
        os.environ["TRUSTED_PROXY_CIDRS"] = "not-a-cidr,172.20.0.0/16"
        try:
            req = _make_request("172.20.0.5", {"X-Real-IP": "198.51.100.42"})
            assert get_real_client_ip(req) == "198.51.100.42"
        finally:
            os.environ.pop("TRUSTED_PROXY_CIDRS", None)
