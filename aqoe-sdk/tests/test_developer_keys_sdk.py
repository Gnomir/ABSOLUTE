"""Tests for DeveloperKeysModule — all mocked, zero network calls."""

import sys
import unittest
from pathlib import Path
from unittest.mock import patch, MagicMock

sys.path.insert(0, str(Path(__file__).parent.parent))


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

def _make_create_response():
    return {
        "key_id": "dk_abc123",
        "name": "my-app",
        "tier": "free",
        "environment": "test",
        "created_at": "2026-06-02T10:00:00Z",
        "full_key": "aqoe_test_deadbeef" + "0" * 24,
        "daily_call_limit": 100,
        "is_active": True,
    }


def _make_list_response():
    return [
        {
            "key_id": "dk_abc123",
            "name": "my-app",
            "tier": "free",
            "environment": "test",
            "calls_today": 5,
            "calls_total": 42,
            "daily_call_limit": 100,
            "created_at": "2026-06-02T10:00:00Z",
            "is_active": True,
        },
        {
            "key_id": "dk_def456",
            "name": "prod-key",
            "tier": "developer",
            "environment": "live",
            "calls_today": 200,
            "calls_total": 8300,
            "daily_call_limit": 1000,
            "created_at": "2026-05-01T09:00:00Z",
            "is_active": True,
        },
    ]


def _make_usage_response():
    return {
        "key_id": "dk_abc123",
        "calls_today": 5,
        "calls_total": 42,
        "daily_call_limit": 100,
        "last_used_at": "2026-06-02T10:30:00Z",
        "top_endpoints": ["/developer/sandbox/compute", "/pharma/screen-smiles"],
    }


def _make_tiers_response():
    return {
        "tiers": [
            {"name": "free", "daily_call_limit": 100, "price_usd_month": 0},
            {"name": "developer", "daily_call_limit": 1000, "price_usd_month": 29},
            {"name": "startup", "daily_call_limit": 10000, "price_usd_month": 99},
        ]
    }


def _make_sandbox_response():
    return {
        "P": 0.9999847412109375,
        "regime": "II   (54≤N≤1023, log-scale)",
        "theta": 0.015625,
        "epsilon": 0.00390625,
        "nines": "3.81 nines",
        "computation_time_ms": 0.012,
    }


# ---------------------------------------------------------------------------
# DeveloperKeysModule tests
# ---------------------------------------------------------------------------

class TestDeveloperCreateKey(unittest.TestCase):

    def _make_module(self):
        from aqoe.developer import DeveloperKeysModule
        from aqoe._http import HttpTransport
        http = HttpTransport(api_key="aqoe_live_test123", base_url="https://test.api")
        return DeveloperKeysModule(http), http

    def test_create_key_returns_full_key(self):
        module, http = self._make_module()
        with patch.object(http, "post", return_value=_make_create_response()) as mock_post:
            result = module.create_key("my-app")
        self.assertIn("full_key", result)
        self.assertTrue(result["full_key"].startswith("aqoe_test_"))
        mock_post.assert_called_once()

    def test_create_key_posts_correct_body(self):
        module, http = self._make_module()
        captured = []

        def capture(path, body):
            captured.append((path, body))
            return _make_create_response()

        with patch.object(http, "post", side_effect=capture):
            module.create_key("my-app", tier="developer", environment="live")

        self.assertEqual(len(captured), 1)
        path, body = captured[0]
        self.assertEqual(path, "/developer/keys")
        self.assertEqual(body["name"], "my-app")
        self.assertEqual(body["tier"], "developer")
        self.assertEqual(body["environment"], "live")

    def test_create_key_defaults_free_test(self):
        module, http = self._make_module()
        captured = []

        def capture(path, body):
            captured.append(body)
            return _make_create_response()

        with patch.object(http, "post", side_effect=capture):
            module.create_key("default-key")

        body = captured[0]
        self.assertEqual(body["tier"], "free")
        self.assertEqual(body["environment"], "test")

    def test_create_key_empty_name_raises(self):
        from aqoe.exceptions import InvalidInputError
        module, http = self._make_module()
        with self.assertRaises(InvalidInputError):
            module.create_key("")

    def test_create_key_invalid_tier_raises(self):
        from aqoe.exceptions import InvalidInputError
        module, http = self._make_module()
        with self.assertRaises(InvalidInputError):
            module.create_key("my-app", tier="ultra-mega-pro")

    def test_create_key_invalid_environment_raises(self):
        from aqoe.exceptions import InvalidInputError
        module, http = self._make_module()
        with self.assertRaises(InvalidInputError):
            module.create_key("my-app", environment="staging")


class TestDeveloperListKeys(unittest.TestCase):

    def _make_module(self):
        from aqoe.developer import DeveloperKeysModule
        from aqoe._http import HttpTransport
        http = HttpTransport(api_key="aqoe_live_test123", base_url="https://test.api")
        return DeveloperKeysModule(http), http

    def test_list_keys_returns_list(self):
        module, http = self._make_module()
        with patch.object(http, "get", return_value=_make_list_response()):
            keys = module.list_keys()
        self.assertIsInstance(keys, list)
        self.assertEqual(len(keys), 2)

    def test_list_keys_returns_list_when_backend_wraps(self):
        """If backend wraps list in {"keys": [...]}, still return the list."""
        module, http = self._make_module()
        wrapped = {"keys": _make_list_response()}
        with patch.object(http, "get", return_value=wrapped):
            keys = module.list_keys()
        self.assertIsInstance(keys, list)
        self.assertEqual(len(keys), 2)

    def test_list_keys_fields_present(self):
        module, http = self._make_module()
        with patch.object(http, "get", return_value=_make_list_response()):
            keys = module.list_keys()
        first = keys[0]
        self.assertIn("key_id", first)
        self.assertIn("tier", first)
        self.assertIn("calls_today", first)


class TestDeveloperRevokeKey(unittest.TestCase):

    def _make_module(self):
        from aqoe.developer import DeveloperKeysModule
        from aqoe._http import HttpTransport
        http = HttpTransport(api_key="aqoe_live_test123", base_url="https://test.api")
        return DeveloperKeysModule(http), http

    def test_revoke_calls_delete_endpoint(self):
        module, http = self._make_module()
        captured = []

        def capture(path):
            captured.append(path)
            return {"status": "revoked", "message": "Key dk_abc123 revoked"}

        with patch.object(http, "delete", side_effect=capture):
            result = module.revoke_key("dk_abc123")

        self.assertEqual(len(captured), 1)
        self.assertIn("dk_abc123", captured[0])
        self.assertEqual(result["status"], "revoked")

    def test_revoke_empty_key_id_raises(self):
        from aqoe.exceptions import InvalidInputError
        module, http = self._make_module()
        with self.assertRaises(InvalidInputError):
            module.revoke_key("")


class TestDeveloperKeyUsage(unittest.TestCase):

    def _make_module(self):
        from aqoe.developer import DeveloperKeysModule
        from aqoe._http import HttpTransport
        http = HttpTransport(api_key="aqoe_live_test123", base_url="https://test.api")
        return DeveloperKeysModule(http), http

    def test_key_usage_returns_stats(self):
        module, http = self._make_module()
        with patch.object(http, "get", return_value=_make_usage_response()):
            usage = module.key_usage("dk_abc123")
        self.assertEqual(usage["calls_today"], 5)
        self.assertEqual(usage["calls_total"], 42)
        self.assertIn("top_endpoints", usage)

    def test_key_usage_empty_id_raises(self):
        from aqoe.exceptions import InvalidInputError
        module, http = self._make_module()
        with self.assertRaises(InvalidInputError):
            module.key_usage("")

    def test_key_usage_calls_correct_path(self):
        module, http = self._make_module()
        captured = []

        def capture(path, **kw):
            captured.append(path)
            return _make_usage_response()

        with patch.object(http, "get", side_effect=capture):
            module.key_usage("dk_abc123")

        self.assertIn("dk_abc123", captured[0])
        self.assertIn("usage", captured[0])


class TestDeveloperTiers(unittest.TestCase):

    def _make_module(self):
        from aqoe.developer import DeveloperKeysModule
        from aqoe._http import HttpTransport
        http = HttpTransport(api_key="aqoe_live_test123", base_url="https://test.api")
        return DeveloperKeysModule(http), http

    def test_tiers_returns_list(self):
        module, http = self._make_module()
        with patch.object(http, "get", return_value=_make_tiers_response()):
            tiers = module.tiers()
        self.assertIsInstance(tiers, list)
        self.assertEqual(len(tiers), 3)

    def test_tiers_unwraps_nested(self):
        module, http = self._make_module()
        with patch.object(http, "get", return_value=_make_tiers_response()):
            tiers = module.tiers()
        names = [t["name"] for t in tiers]
        self.assertIn("free", names)
        self.assertIn("developer", names)

    def test_tiers_returns_raw_list_if_not_wrapped(self):
        module, http = self._make_module()
        raw_list = _make_tiers_response()["tiers"]
        with patch.object(http, "get", return_value=raw_list):
            tiers = module.tiers()
        self.assertIsInstance(tiers, list)
        self.assertEqual(len(tiers), 3)


class TestDeveloperSandbox(unittest.TestCase):

    def _make_module(self):
        from aqoe.developer import DeveloperKeysModule
        from aqoe._http import HttpTransport
        http = HttpTransport(api_key="aqoe_live_test123", base_url="https://test.api")
        return DeveloperKeysModule(http), http

    def test_sandbox_compute_returns_p_and_nines(self):
        module, http = self._make_module()
        with patch.object(http, "post", return_value=_make_sandbox_response()):
            result = module.sandbox_compute(64)
        self.assertIn("P", result)
        self.assertIn("nines", result)
        self.assertGreater(result["P"], 0.999)

    def test_sandbox_posts_correct_body(self):
        module, http = self._make_module()
        captured = []

        def capture(path, body):
            captured.append((path, body))
            return _make_sandbox_response()

        with patch.object(http, "post", side_effect=capture):
            module.sandbox_compute(64)

        path, body = captured[0]
        self.assertEqual(path, "/developer/sandbox/compute")
        self.assertEqual(body["N"], 64)

    def test_sandbox_invalid_n_raises(self):
        from aqoe.exceptions import InvalidInputError
        module, http = self._make_module()
        with self.assertRaises(InvalidInputError):
            module.sandbox_compute(-1)

    def test_sandbox_zero_n_raises(self):
        from aqoe.exceptions import InvalidInputError
        module, http = self._make_module()
        with self.assertRaises(InvalidInputError):
            module.sandbox_compute(0)

    def test_sandbox_string_n_raises(self):
        from aqoe.exceptions import InvalidInputError
        module, http = self._make_module()
        with self.assertRaises(InvalidInputError):
            module.sandbox_compute("64")  # type: ignore


# ---------------------------------------------------------------------------
# AqoeClient.developer attribute tests
# ---------------------------------------------------------------------------

class TestAqoeClientDeveloperAttr(unittest.TestCase):

    def setUp(self):
        sys.path.insert(0, str(Path(__file__).parent.parent))

    def _make_client(self):
        from aqoe.client import AqoeClient
        with patch("aqoe.auth.resolve_api_key", return_value="aqoe_live_test"):
            return AqoeClient()

    def test_client_has_developer_module(self):
        from aqoe.developer import DeveloperKeysModule
        client = self._make_client()
        self.assertIsInstance(client.developer, DeveloperKeysModule)

    def test_developer_module_shares_http_transport(self):
        client = self._make_client()
        self.assertIs(client.developer._http, client._http)

    def test_developer_create_via_client(self):
        client = self._make_client()
        with patch.object(client._http, "post", return_value=_make_create_response()):
            result = client.developer.create_key("via-client-test")
        self.assertIn("full_key", result)


# ---------------------------------------------------------------------------
# HttpTransport.delete tests
# ---------------------------------------------------------------------------

class TestHttpTransportDelete(unittest.TestCase):

    def setUp(self):
        sys.path.insert(0, str(Path(__file__).parent.parent))

    def _make_transport(self):
        from aqoe._http import HttpTransport
        return HttpTransport(api_key="aqoe_live_test123", base_url="https://test.api")

    def test_delete_calls_correct_url(self):
        import json, urllib.request
        t = self._make_transport()

        mock_resp = MagicMock()
        mock_resp.read.return_value = json.dumps({"status": "revoked"}).encode()
        mock_resp.__enter__ = lambda s: s
        mock_resp.__exit__ = MagicMock(return_value=False)

        with patch("urllib.request.urlopen", return_value=mock_resp) as mock_open:
            result = t.delete("/developer/keys/dk_abc123")

        req = mock_open.call_args[0][0]
        self.assertIn("/api/v1/developer/keys/dk_abc123", req.full_url)
        self.assertEqual(req.get_method(), "DELETE")
        self.assertEqual(result["status"], "revoked")

    def test_delete_sends_bearer_token(self):
        import json
        t = self._make_transport()

        mock_resp = MagicMock()
        mock_resp.read.return_value = json.dumps({"status": "ok"}).encode()
        mock_resp.__enter__ = lambda s: s
        mock_resp.__exit__ = MagicMock(return_value=False)

        with patch("urllib.request.urlopen", return_value=mock_resp) as mock_open:
            t.delete("/developer/keys/some-id")

        req = mock_open.call_args[0][0]
        auth = req.get_header("Authorization")
        self.assertIsNotNone(auth)
        self.assertTrue(auth.startswith("Bearer"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
