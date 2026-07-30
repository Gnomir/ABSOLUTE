"""Tests for aqoe-cli `keys` subcommand — no network calls."""

import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).parent.parent))

from aqoe_cli.main import (
    build_parser,
    _aqpu_compute_p,
    _get_mgmt_token,
    cmd_keys,
)


# ---------------------------------------------------------------------------
# TestKeysParser — argument parsing
# ---------------------------------------------------------------------------

class TestKeysParser(unittest.TestCase):

    def setUp(self):
        self.parser = build_parser()

    def test_keys_sandbox_parses_N(self):
        args = self.parser.parse_args(["keys", "sandbox", "64"])
        self.assertEqual(args.keys_command, "sandbox")
        self.assertEqual(args.N, 64)

    def test_keys_sandbox_json_flag(self):
        args = self.parser.parse_args(["keys", "sandbox", "1023", "--json"])
        self.assertTrue(args.json)

    def test_keys_tiers_parses(self):
        args = self.parser.parse_args(["keys", "tiers"])
        self.assertEqual(args.keys_command, "tiers")

    def test_keys_create_parses(self):
        args = self.parser.parse_args(["keys", "create", "my-app"])
        self.assertEqual(args.keys_command, "create")
        self.assertEqual(args.name, "my-app")
        self.assertEqual(args.tier, "free")
        self.assertEqual(args.env, "test")

    def test_keys_create_custom_tier_env(self):
        args = self.parser.parse_args(["keys", "create", "prod-key", "--tier", "developer", "--env", "live"])
        self.assertEqual(args.tier, "developer")
        self.assertEqual(args.env, "live")

    def test_keys_list_parses(self):
        args = self.parser.parse_args(["keys", "list"])
        self.assertEqual(args.keys_command, "list")

    def test_keys_revoke_parses(self):
        args = self.parser.parse_args(["keys", "revoke", "dk_abc123"])
        self.assertEqual(args.keys_command, "revoke")
        self.assertEqual(args.key_id, "dk_abc123")

    def test_keys_usage_parses(self):
        args = self.parser.parse_args(["keys", "usage", "dk_abc123"])
        self.assertEqual(args.keys_command, "usage")
        self.assertEqual(args.key_id, "dk_abc123")

    def test_auth_set_token_parses(self):
        args = self.parser.parse_args(["auth", "set-token", "eyJhbGciOiJIUzI1NiJ9.test"])
        self.assertEqual(args.auth_command, "set-token")
        self.assertIn("eyJ", args.token)


# ---------------------------------------------------------------------------
# TestAqpuComputeP — local O(1) computation
# ---------------------------------------------------------------------------

class TestAqpuComputeP(unittest.TestCase):

    def test_regime_i_n4(self):
        r = _aqpu_compute_p(4)
        self.assertIn("I", r["regime"])
        self.assertAlmostEqual(r["P"], 0.96826, places=3)

    def test_regime_i_n1(self):
        r = _aqpu_compute_p(1)
        self.assertIn("I", r["regime"])
        self.assertGreater(r["P"], 0)
        self.assertLessEqual(r["P"], 1)

    def test_regime_ii_n54(self):
        r = _aqpu_compute_p(54)
        self.assertIn("II", r["regime"])

    def test_regime_ii_n64(self):
        r = _aqpu_compute_p(64)
        self.assertGreater(r["P"], 0.999)

    def test_regime_iii_n1024(self):
        r = _aqpu_compute_p(1024)
        self.assertIn("III", r["regime"])
        self.assertEqual(r["P"], 1.0)
        self.assertEqual(r["nines"], "∞")

    def test_nines_format_regime_i(self):
        r = _aqpu_compute_p(4)
        self.assertRegex(r["nines"], r"^\d+\.\d+ nines$")

    def test_p_in_range_all_regimes(self):
        for N in [1, 4, 16, 53, 54, 256, 1023, 1024, 5000000]:
            r = _aqpu_compute_p(N)
            self.assertGreaterEqual(r["P"], 0)
            self.assertLessEqual(r["P"], 1.0 + 1e-12)

    def test_theta_decreases(self):
        t4  = _aqpu_compute_p(4)["theta"]
        t16 = _aqpu_compute_p(16)["theta"]
        t64 = _aqpu_compute_p(64)["theta"]
        self.assertGreater(t4, t16)
        self.assertGreater(t16, t64)

    def test_epsilon_in_half_open(self):
        for N in [4, 16, 64, 100, 512, 1023]:
            eps = _aqpu_compute_p(N)["epsilon"]
            self.assertGreaterEqual(eps, -0.5)
            self.assertLessEqual(eps, 0.5)


# ---------------------------------------------------------------------------
# TestKeysSandboxCmd — cmd output
# ---------------------------------------------------------------------------

class TestKeysSandboxCmd(unittest.TestCase):

    def setUp(self):
        self.parser = build_parser()

    def test_sandbox_prints_p_value(self):
        args = self.parser.parse_args(["keys", "sandbox", "64"])
        captured = io.StringIO()
        with patch("sys.stdout", captured):
            cmd_keys(args)
        out = captured.getvalue()
        self.assertIn("P (success probability)", out)

    def test_sandbox_json_output(self):
        args = self.parser.parse_args(["keys", "sandbox", "64", "--json"])
        captured = io.StringIO()
        with patch("sys.stdout", captured):
            cmd_keys(args)
        data = json.loads(captured.getvalue())
        self.assertIn("P", data)
        self.assertIn("nines", data)
        self.assertGreater(data["P"], 0.999)

    def test_sandbox_regime_iii_json(self):
        args = self.parser.parse_args(["keys", "sandbox", "2048", "--json"])
        captured = io.StringIO()
        with patch("sys.stdout", captured):
            cmd_keys(args)
        data = json.loads(captured.getvalue())
        self.assertEqual(data["P"], 1.0)
        self.assertEqual(data["nines"], "∞")


# ---------------------------------------------------------------------------
# TestKeysTiersCmd — mocked API
# ---------------------------------------------------------------------------

class TestKeysTiersCmd(unittest.TestCase):

    def setUp(self):
        self.parser = build_parser()

    def _mock_tiers_response(self):
        return {
            "tiers": [
                {"tier": "free", "daily_call_limit": 100, "rate_limit_rpm": 10, "price_usd_mo": 0},
                {"tier": "developer", "daily_call_limit": 1000, "rate_limit_rpm": 100, "price_usd_mo": 49},
            ]
        }

    def test_tiers_json_output(self):
        from aqoe_cli.main import _api_call
        args = self.parser.parse_args(["keys", "tiers", "--json"])
        captured = io.StringIO()
        with patch("aqoe_cli.main._api_call", return_value=self._mock_tiers_response()):
            with patch("sys.stdout", captured):
                cmd_keys(args)
        data = json.loads(captured.getvalue())
        self.assertIsInstance(data, list)
        self.assertEqual(len(data), 2)

    def test_tiers_table_output(self):
        args = self.parser.parse_args(["keys", "tiers"])
        captured = io.StringIO()
        with patch("aqoe_cli.main._api_call", return_value=self._mock_tiers_response()):
            with patch("sys.stdout", captured):
                cmd_keys(args)
        out = captured.getvalue()
        self.assertIn("free", out)
        self.assertIn("developer", out)


# ---------------------------------------------------------------------------
# TestMgmtToken — token storage
# ---------------------------------------------------------------------------

class TestMgmtToken(unittest.TestCase):

    def test_get_mgmt_token_from_env(self):
        with patch.dict(os.environ, {"AQOE_MGMT_TOKEN": "eyJtest"}):
            self.assertEqual(_get_mgmt_token(), "eyJtest")

    def test_get_mgmt_token_from_config(self):
        with tempfile.TemporaryDirectory() as d:
            config = Path(d) / "config.json"
            config.write_text(json.dumps({"management_token": "eyJfromfile"}))
            with patch("aqoe_cli.main._config_path", return_value=config):
                with patch.dict(os.environ, {}, clear=True):
                    # Remove env var if set
                    env = {k: v for k, v in os.environ.items() if k != "AQOE_MGMT_TOKEN"}
                    with patch.dict(os.environ, env, clear=True):
                        token = _get_mgmt_token()
        self.assertEqual(token, "eyJfromfile")

    def test_get_mgmt_token_env_overrides_config(self):
        with patch.dict(os.environ, {"AQOE_MGMT_TOKEN": "eyJenv"}):
            token = _get_mgmt_token()
        self.assertEqual(token, "eyJenv")

    def test_auth_set_token_saves(self):
        parser = build_parser()
        args = parser.parse_args(["auth", "set-token", "eyJhbGc.test.sig"])
        captured = io.StringIO()
        with tempfile.TemporaryDirectory() as d:
            config = Path(d) / "config.json"
            with patch("aqoe_cli.main._config_path", return_value=config):
                with patch("sys.stdout", captured):
                    from aqoe_cli.main import cmd_auth
                    cmd_auth(args)
            saved = json.loads(config.read_text())
        self.assertEqual(saved["management_token"], "eyJhbGc.test.sig")


# ---------------------------------------------------------------------------
# TestKeysCreate — mocked management API
# ---------------------------------------------------------------------------

class TestKeysCreate(unittest.TestCase):

    def setUp(self):
        self.parser = build_parser()

    def _make_create_response(self):
        return {
            "key_id": "dk_abc123",
            "tier": "free",
            "environment": "test",
            "full_key": "aqoe_test_" + "0" * 32,
            "created_at": "2026-06-02T10:00:00Z",
        }

    def test_create_posts_correct_body(self):
        captured_calls = []

        def fake_api_call_mgmt(method, path, body=None):
            captured_calls.append((method, path, body))
            return self._make_create_response()

        args = self.parser.parse_args(["keys", "create", "my-app", "--tier", "developer", "--env", "live"])
        with patch("aqoe_cli.main._api_call_mgmt", side_effect=fake_api_call_mgmt):
            with patch("sys.stdout", io.StringIO()):
                cmd_keys(args)

        self.assertEqual(len(captured_calls), 1)
        method, path, body = captured_calls[0]
        self.assertEqual(method, "POST")
        self.assertEqual(path, "/developer/keys")
        self.assertEqual(body["name"], "my-app")
        self.assertEqual(body["tier"], "developer")
        self.assertEqual(body["environment"], "live")

    def test_create_json_output(self):
        args = self.parser.parse_args(["keys", "create", "my-app", "--json"])
        captured = io.StringIO()
        with patch("aqoe_cli.main._api_call_mgmt", return_value=self._make_create_response()):
            with patch("sys.stdout", captured):
                cmd_keys(args)
        data = json.loads(captured.getvalue())
        self.assertIn("full_key", data)
        self.assertIn("key_id", data)


if __name__ == "__main__":
    unittest.main(verbosity=2)
