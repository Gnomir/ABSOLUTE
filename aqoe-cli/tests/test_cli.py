"""
Tests for aqoe-cli — argument parsing, key management, output formatting, cite.
No network access required — all HTTP calls are mocked or not invoked.
"""
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch, mock_open

# Ensure aqoe_cli package is importable
sys.path.insert(0, str(Path(__file__).parent.parent))

from aqoe_cli.main import (
    build_parser,
    _get_key,
    _save_key,
    _config_path,
    _load_smiles,
    _print_table,
    _output,
    cmd_cite,
    cmd_auth,
    cmd_status,
)


# ---------------------------------------------------------------------------
# TestArgumentParser
# ---------------------------------------------------------------------------

class TestArgumentParser(unittest.TestCase):
    def setUp(self):
        self.parser = build_parser()

    def test_screen_subcommand_parses(self):
        args = self.parser.parse_args(["screen", "library.csv", "--target", "COX2"])
        self.assertEqual(args.command, "screen")
        self.assertEqual(args.compounds, "library.csv")
        self.assertEqual(args.target, "COX2")

    def test_screen_defaults(self):
        args = self.parser.parse_args(["screen", "lib.csv"])
        self.assertEqual(args.top, 50)
        self.assertFalse(args.no_lipinski)
        self.assertFalse(args.json)
        self.assertFalse(args.quiet)
        self.assertIsNone(args.output)

    def test_screen_all_flags(self):
        args = self.parser.parse_args([
            "screen", "lib.csv",
            "--target", "EGFR",
            "--top", "100",
            "--no-lipinski",
            "--json",
            "--quiet",
            "--output", "out.csv",
        ])
        self.assertEqual(args.target, "EGFR")
        self.assertEqual(args.top, 100)
        self.assertTrue(args.no_lipinski)
        self.assertTrue(args.json)
        self.assertTrue(args.quiet)
        self.assertEqual(args.output, "out.csv")

    def test_admet_subcommand_parses(self):
        smiles = "CC(=O)OC1=CC=CC=C1C(=O)O"
        args = self.parser.parse_args(["admet", smiles])
        self.assertEqual(args.command, "admet")
        self.assertEqual(args.smiles, smiles)

    def test_vqe_subcommand_defaults(self):
        args = self.parser.parse_args(["vqe", "H2O"])
        self.assertEqual(args.molecule, "H2O")
        self.assertEqual(args.basis, "sto-3g")

    def test_vqe_basis_choices(self):
        args = self.parser.parse_args(["vqe", "CH4", "--basis", "6-31g"])
        self.assertEqual(args.basis, "6-31g")

    def test_vqe_invalid_basis_raises(self):
        with self.assertRaises(SystemExit):
            self.parser.parse_args(["vqe", "H2O", "--basis", "invalid"])

    def test_optimize_defaults(self):
        args = self.parser.parse_args(["optimize", "problem.json"])
        self.assertEqual(args.module, "logistics")

    def test_optimize_module_choices(self):
        for mod in ("logistics", "finance", "government", "energy"):
            args = self.parser.parse_args(["optimize", "p.json", "--module", mod])
            self.assertEqual(args.module, mod)

    def test_optimize_invalid_module_raises(self):
        with self.assertRaises(SystemExit):
            self.parser.parse_args(["optimize", "p.json", "--module", "pharma"])

    def test_auth_set_key_parses(self):
        args = self.parser.parse_args(["auth", "set-key", "aqoe_live_abc123"])
        self.assertEqual(args.auth_command, "set-key")
        self.assertEqual(args.key, "aqoe_live_abc123")

    def test_auth_show_parses(self):
        args = self.parser.parse_args(["auth", "show"])
        self.assertEqual(args.auth_command, "show")

    def test_auth_clear_parses(self):
        args = self.parser.parse_args(["auth", "clear"])
        self.assertEqual(args.auth_command, "clear")

    def test_credits_subcommand(self):
        args = self.parser.parse_args(["credits"])
        self.assertEqual(args.command, "credits")

    def test_cite_optional_file(self):
        args = self.parser.parse_args(["cite"])
        self.assertIsNone(args.result_file)

    def test_cite_with_file(self):
        args = self.parser.parse_args(["cite", "result.json"])
        self.assertEqual(args.result_file, "result.json")

    def test_status_subcommand(self):
        args = self.parser.parse_args(["status"])
        self.assertEqual(args.command, "status")

    def test_no_subcommand_exits(self):
        with self.assertRaises(SystemExit):
            self.parser.parse_args([])


# ---------------------------------------------------------------------------
# TestKeyManagement
# ---------------------------------------------------------------------------

class TestKeyManagement(unittest.TestCase):
    def test_get_key_from_env(self):
        with patch.dict(os.environ, {"AQOE_API_KEY": "aqoe_live_envkey"}, clear=False):
            key = _get_key()
        self.assertEqual(key, "aqoe_live_envkey")

    def test_get_key_returns_none_when_absent(self):
        env = {k: v for k, v in os.environ.items() if k != "AQOE_API_KEY"}
        with patch.dict(os.environ, env, clear=True):
            with patch("aqoe_cli.main._config_path") as mock_cp:
                mock_cp.return_value = Path("/nonexistent/does-not-exist-abc.json")
                key = _get_key()
        self.assertIsNone(key)

    def test_get_key_from_config_file(self):
        config_data = json.dumps({"api_key": "aqoe_live_filekey"})
        env = {k: v for k, v in os.environ.items() if k != "AQOE_API_KEY"}
        with patch.dict(os.environ, env, clear=True):
            with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
                f.write(config_data)
                tmp_path = Path(f.name)
            try:
                with patch("aqoe_cli.main._config_path", return_value=tmp_path):
                    key = _get_key()
                self.assertEqual(key, "aqoe_live_filekey")
            finally:
                tmp_path.unlink(missing_ok=True)

    def test_save_key_writes_config(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            config_path = Path(tmpdir) / ".aqoe" / "config.json"
            with patch("aqoe_cli.main._config_path", return_value=config_path):
                _save_key("aqoe_live_newkey")
            data = json.loads(config_path.read_text())
            self.assertEqual(data["api_key"], "aqoe_live_newkey")

    def test_save_key_preserves_existing_fields(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            config_path = Path(tmpdir) / ".aqoe" / "config.json"
            config_path.parent.mkdir(parents=True)
            config_path.write_text(json.dumps({"other_field": "value", "api_key": "old"}))
            with patch("aqoe_cli.main._config_path", return_value=config_path):
                _save_key("aqoe_live_new")
            data = json.loads(config_path.read_text())
            self.assertEqual(data["api_key"], "aqoe_live_new")
            self.assertEqual(data["other_field"], "value")


# ---------------------------------------------------------------------------
# TestLoadSmiles
# ---------------------------------------------------------------------------

class TestLoadSmiles(unittest.TestCase):
    def test_raw_smiles_string(self):
        result = _load_smiles("CCO")
        self.assertEqual(result, ["CCO"])

    def test_raw_smiles_strips_whitespace(self):
        result = _load_smiles("  CCO  ")
        self.assertEqual(result, ["CCO"])

    def test_load_from_csv_file(self):
        csv_content = "smiles,name\nCCO,ethanol\nc1ccccc1,benzene\n"
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".csv", delete=False, encoding="utf-8"
        ) as f:
            f.write(csv_content)
            tmp = Path(f.name)
        try:
            result = _load_smiles(str(tmp))
            self.assertEqual(result, ["CCO", "c1ccccc1"])
        finally:
            tmp.unlink(missing_ok=True)

    def test_load_from_txt_file(self):
        txt_content = "CCO\nc1ccccc1\n\n  CH4  \n"
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".txt", delete=False, encoding="utf-8"
        ) as f:
            f.write(txt_content)
            tmp = Path(f.name)
        try:
            result = _load_smiles(str(tmp))
            self.assertEqual(result, ["CCO", "c1ccccc1", "CH4"])
        finally:
            tmp.unlink(missing_ok=True)

    def test_nonexistent_file_treated_as_smiles(self):
        # If path doesn't exist, treated as raw SMILES
        result = _load_smiles("CCOCC")
        self.assertEqual(result, ["CCOCC"])


# ---------------------------------------------------------------------------
# TestPrintTable
# ---------------------------------------------------------------------------

class TestPrintTable(unittest.TestCase):
    def test_empty_rows(self):
        captured = io.StringIO()
        with patch("sys.stdout", captured):
            _print_table([])
        self.assertIn("no results", captured.getvalue())

    def test_table_has_header(self):
        rows = [{"smiles": "CCO", "ic50_nm": "45.2"}, {"smiles": "c1ccccc1", "ic50_nm": "120.0"}]
        captured = io.StringIO()
        with patch("sys.stdout", captured):
            _print_table(rows, fields=["smiles", "ic50_nm"])
        out = captured.getvalue()
        self.assertIn("smiles", out)
        self.assertIn("ic50_nm", out)
        self.assertIn("CCO", out)
        self.assertIn("c1ccccc1", out)

    def test_table_with_no_explicit_fields(self):
        rows = [{"a": 1, "b": 2}]
        captured = io.StringIO()
        with patch("sys.stdout", captured):
            _print_table(rows)
        out = captured.getvalue()
        self.assertIn("a", out)
        self.assertIn("b", out)

    def test_long_values_truncated_to_40_chars(self):
        long_val = "X" * 80
        rows = [{"col": long_val}]
        captured = io.StringIO()
        with patch("sys.stdout", captured):
            _print_table(rows, fields=["col"])
        out = captured.getvalue()
        # The 80-char value should be truncated
        self.assertNotIn(long_val, out)
        self.assertIn("X" * 40, out)


# ---------------------------------------------------------------------------
# TestOutput
# ---------------------------------------------------------------------------

class TestOutput(unittest.TestCase):
    def test_json_mode_prints_json(self):
        captured = io.StringIO()
        with patch("sys.stdout", captured):
            _output({"key": "value"}, json_mode=True)
        data = json.loads(captured.getvalue())
        self.assertEqual(data["key"], "value")

    def test_list_output_calls_print_table(self):
        rows = [{"smiles": "CCO", "ic50_nm": "10.0"}]
        captured = io.StringIO()
        with patch("sys.stdout", captured):
            _output(rows, json_mode=False)
        self.assertIn("smiles", captured.getvalue())

    def test_dict_with_hits_key_prints_table(self):
        data = {"hits": [{"smiles": "CCO", "rank": 1}], "total": 5}
        captured = io.StringIO()
        with patch("sys.stdout", captured):
            _output(data, json_mode=False)
        self.assertIn("smiles", captured.getvalue())

    def test_flat_dict_prints_key_value(self):
        data = {"status": "ok", "engine": "rust_native"}
        captured = io.StringIO()
        with patch("sys.stdout", captured):
            _output(data, json_mode=False)
        out = captured.getvalue()
        self.assertIn("status", out)
        self.assertIn("ok", out)


# ---------------------------------------------------------------------------
# TestCmdCite
# ---------------------------------------------------------------------------

class TestCmdCite(unittest.TestCase):
    def _make_args(self, result_file=None, json=False):
        args = MagicMock()
        args.result_file = result_file
        args.json = json
        return args

    def test_cite_without_file_prints_bibtex(self):
        captured = io.StringIO()
        with patch("sys.stdout", captured):
            cmd_cite(self._make_args())
        out = captured.getvalue()
        self.assertIn("@software", out)
        self.assertIn("Mironov", out)
        self.assertIn("N/A", out)

    def test_cite_with_result_file_includes_cert(self):
        cert = "a" * 64
        result_data = json.dumps({"certificate_hash": cert, "hits": []})
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False, encoding="utf-8"
        ) as f:
            f.write(result_data)
            tmp = Path(f.name)
        try:
            captured = io.StringIO()
            with patch("sys.stdout", captured):
                cmd_cite(self._make_args(result_file=str(tmp)))
            out = captured.getvalue()
            self.assertIn(cert, out)
        finally:
            tmp.unlink(missing_ok=True)

    def test_cite_includes_methods_section(self):
        captured = io.StringIO()
        with patch("sys.stdout", captured):
            cmd_cite(self._make_args(json=False))
        self.assertIn("Methods section", captured.getvalue())

    def test_cite_json_mode_no_methods(self):
        # json=True but cmd_cite doesn't print JSON — just prints BibTeX then checks if json
        # The implementation prints BibTeX first, then the methods section if not json
        captured = io.StringIO()
        with patch("sys.stdout", captured):
            cmd_cite(self._make_args(json=True))
        out = captured.getvalue()
        self.assertIn("@software", out)
        self.assertNotIn("Methods section", out)

    def test_cite_realityforge_url(self):
        captured = io.StringIO()
        with patch("sys.stdout", captured):
            cmd_cite(self._make_args())
        self.assertIn("realityforge.io", captured.getvalue())


# ---------------------------------------------------------------------------
# TestCmdAuth
# ---------------------------------------------------------------------------

class TestCmdAuth(unittest.TestCase):
    def _make_args(self, auth_command, key=None):
        args = MagicMock()
        args.auth_command = auth_command
        args.key = key or ""
        return args

    def test_set_key_saves_and_prints(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            cp = Path(tmpdir) / "config.json"
            captured = io.StringIO()
            with patch("aqoe_cli.main._config_path", return_value=cp):
                with patch("sys.stdout", captured):
                    cmd_auth(self._make_args("set-key", key="aqoe_live_testkey"))
            self.assertIn("saved", captured.getvalue())
            data = json.loads(cp.read_text())
            self.assertEqual(data["api_key"], "aqoe_live_testkey")

    def test_show_with_env_key(self):
        captured = io.StringIO()
        with patch.dict(os.environ, {"AQOE_API_KEY": "aqoe_live_envtest"}, clear=False):
            with patch("sys.stdout", captured):
                cmd_auth(self._make_args("show"))
        out = captured.getvalue()
        self.assertIn("aqoe_live_", out)

    def test_show_no_key(self):
        captured = io.StringIO()
        env = {k: v for k, v in os.environ.items() if k != "AQOE_API_KEY"}
        with patch.dict(os.environ, env, clear=True):
            with patch("aqoe_cli.main._config_path", return_value=Path("/nonexistent/abc.json")):
                with patch("sys.stdout", captured):
                    cmd_auth(self._make_args("show"))
        self.assertIn("No API key", captured.getvalue())

    def test_clear_removes_key(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            cp = Path(tmpdir) / "config.json"
            cp.parent.mkdir(parents=True, exist_ok=True)
            cp.write_text(json.dumps({"api_key": "aqoe_live_old", "other": "val"}))
            captured = io.StringIO()
            with patch("aqoe_cli.main._config_path", return_value=cp):
                with patch("sys.stdout", captured):
                    cmd_auth(self._make_args("clear"))
            data = json.loads(cp.read_text())
            self.assertNotIn("api_key", data)
            self.assertEqual(data["other"], "val")
            self.assertIn("cleared", captured.getvalue())


# ---------------------------------------------------------------------------
# TestApiKeyHeaderSelection
# ---------------------------------------------------------------------------

class TestApiKeyHeaderSelection(unittest.TestCase):
    """Verify that aqoe_* keys → Bearer, other keys → X-License-Key."""

    def _make_mock_response(self, data: dict):
        resp_bytes = json.dumps(data).encode()
        mock_resp = MagicMock()
        mock_resp.__enter__ = lambda s: s
        mock_resp.__exit__ = MagicMock(return_value=False)
        mock_resp.read.return_value = resp_bytes
        return mock_resp

    def test_aqoe_key_uses_bearer(self):
        import urllib.request
        from aqoe_cli.main import _api_call

        captured_headers = {}

        def mock_urlopen(req, timeout=None):
            captured_headers.update(dict(req.headers))
            mock_resp = MagicMock()
            mock_resp.__enter__ = lambda s: s
            mock_resp.__exit__ = MagicMock(return_value=False)
            mock_resp.read.return_value = b'{"status": "ok"}'
            return mock_resp

        with patch.dict(os.environ, {"AQOE_API_KEY": "aqoe_live_abc"}, clear=False):
            with patch("urllib.request.urlopen", side_effect=mock_urlopen):
                _api_call("GET", "/health")

        # Headers are title-cased by urllib
        self.assertIn("Authorization", captured_headers)
        self.assertTrue(captured_headers["Authorization"].startswith("Bearer aqoe_live_"))

    def test_license_key_uses_x_license_key(self):
        from aqoe_cli.main import _api_call

        captured_headers = {}

        def mock_urlopen(req, timeout=None):
            captured_headers.update(dict(req.headers))
            mock_resp = MagicMock()
            mock_resp.__enter__ = lambda s: s
            mock_resp.__exit__ = MagicMock(return_value=False)
            mock_resp.read.return_value = b'{"status": "ok"}'
            return mock_resp

        with patch.dict(os.environ, {"AQOE_API_KEY": "LIC-123-ABC"}, clear=False):
            with patch("urllib.request.urlopen", side_effect=mock_urlopen):
                _api_call("GET", "/health")

        self.assertIn("X-license-key", captured_headers)


# ---------------------------------------------------------------------------
# TestCertifyCommand
# ---------------------------------------------------------------------------

class TestCertifyCommand(unittest.TestCase):
    def setUp(self):
        self.parser = build_parser()

    def test_certify_parses_domain(self):
        args = self.parser.parse_args(["certify", "pharma"])
        self.assertEqual(args.command, "certify")
        self.assertEqual(args.domain, "pharma")

    def test_certify_default_qubits(self):
        args = self.parser.parse_args(["certify", "logistics"])
        self.assertEqual(args.qubits, 1000)

    def test_certify_custom_qubits(self):
        args = self.parser.parse_args(["certify", "finance", "--qubits", "500"])
        self.assertEqual(args.qubits, 500)

    def test_certify_json_flag(self):
        args = self.parser.parse_args(["certify", "defense", "--json"])
        self.assertTrue(args.json)

    def test_certify_all_valid_domains(self):
        for domain in ["pharma", "logistics", "finance", "government", "defense"]:
            args = self.parser.parse_args(["certify", domain])
            self.assertEqual(args.domain, domain)

    def test_certify_invalid_domain_exits(self):
        with self.assertRaises(SystemExit):
            self.parser.parse_args(["certify", "invalid_domain"])

    def _make_mock_api_response(self, data: dict):
        import json as _json
        mock_resp = MagicMock()
        mock_resp.__enter__ = lambda s: s
        mock_resp.__exit__ = MagicMock(return_value=False)
        mock_resp.read.return_value = _json.dumps(data).encode()
        return mock_resp

    def test_certify_cmd_calls_api_and_prints(self):
        from aqoe_cli.main import cmd_certify
        cert_data = {
            "certificate_id": "sha256:abc123",
            "issued_at": "2026-06-04T10:00:00Z",
            "domain": "pharma",
            "engine": "rust_native",
            "article9_score": 0.94,
            "article9_compliant": True,
        }
        args = self.parser.parse_args(["certify", "pharma"])
        with patch.dict(os.environ, {"AQOE_API_KEY": "aqoe_live_test"}, clear=False):
            with patch("urllib.request.urlopen", return_value=self._make_mock_api_response(cert_data)):
                with patch("sys.stdout", new_callable=io.StringIO) as mock_out:
                    cmd_certify(args)
                    output = mock_out.getvalue()
        self.assertIn("Certificate", output)
        self.assertIn("sha256:abc123", output)

    def test_certify_cmd_json_mode(self):
        from aqoe_cli.main import cmd_certify
        cert_data = {"certificate_id": "sha256:xyz", "article9_compliant": True}
        args = self.parser.parse_args(["certify", "finance", "--json"])
        with patch.dict(os.environ, {"AQOE_API_KEY": "aqoe_live_test"}, clear=False):
            with patch("urllib.request.urlopen", return_value=self._make_mock_api_response(cert_data)):
                with patch("sys.stdout", new_callable=io.StringIO) as mock_out:
                    cmd_certify(args)
                    output = mock_out.getvalue()
        parsed = json.loads(output)
        self.assertEqual(parsed["certificate_id"], "sha256:xyz")


# ---------------------------------------------------------------------------
# TestScreenAdmetHitCorrectEndpoint
#
# 2026-08-21: cmd_screen/cmd_admet called /pharma/screen and /pharma/admet
# (the Compound-object-based, molecular_weight-required endpoints) with bare
# SMILES strings -- live-confirmed 422 against the real API for the README's
# own documented `aqoe screen "SMILES1,SMILES2" --target X` example. The
# right targets are /pharma/screen-smiles and /pharma/admet-smiles (SDK-
# facing, SMILES-native). No prior test exercised the actual request path/
# body, only argument parsing -- these assert on the real urllib.request.
# Request object, not just that urlopen was called.
# ---------------------------------------------------------------------------

class TestScreenAdmetHitCorrectEndpoint(unittest.TestCase):
    def setUp(self):
        self.parser = build_parser()

    def _capture_request(self, response_data: dict):
        """Returns (mock_urlopen, captured) where captured[-1] is the last
        urllib.request.Request object passed to urlopen."""
        import json as _json
        captured = []

        def mock_urlopen(req, timeout=None):
            captured.append(req)
            mock_resp = MagicMock()
            mock_resp.__enter__ = lambda s: s
            mock_resp.__exit__ = MagicMock(return_value=False)
            mock_resp.read.return_value = _json.dumps(response_data).encode()
            return mock_resp

        return mock_urlopen, captured

    def test_screen_calls_screen_smiles_endpoint_with_split_compounds(self):
        from aqoe_cli.main import cmd_screen
        mock_urlopen, captured = self._capture_request({"hits": [], "eu_ai_act_cert": None})
        args = self.parser.parse_args([
            "screen", "CC(=O)Oc1ccccc1C(=O)O,CCO,c1ccccc1", "--target", "EGFR", "--quiet",
        ])
        with patch.dict(os.environ, {"AQOE_API_KEY": "aqoe_live_test"}, clear=False):
            with patch("urllib.request.urlopen", side_effect=mock_urlopen):
                cmd_screen(args)
        req = captured[-1]
        self.assertTrue(req.full_url.endswith("/pharma/screen-smiles"))
        body = json.loads(req.data)
        self.assertEqual(body["compounds"], ["CC(=O)Oc1ccccc1C(=O)O", "CCO", "c1ccccc1"])
        self.assertEqual(body["target_protein"], "EGFR")

    def test_screen_single_smiles_no_comma(self):
        from aqoe_cli.main import cmd_screen
        mock_urlopen, captured = self._capture_request({"hits": [], "eu_ai_act_cert": None})
        args = self.parser.parse_args(["screen", "CCO", "--target", "COX2", "--quiet"])
        with patch.dict(os.environ, {"AQOE_API_KEY": "aqoe_live_test"}, clear=False):
            with patch("urllib.request.urlopen", side_effect=mock_urlopen):
                cmd_screen(args)
        body = json.loads(captured[-1].data)
        self.assertEqual(body["compounds"], ["CCO"])

    def test_admet_calls_admet_smiles_endpoint_with_flat_body(self):
        from aqoe_cli.main import cmd_admet
        mock_urlopen, captured = self._capture_request({"status": "success", "bbb_class": "CNS+"})
        args = self.parser.parse_args(["admet", "CC(=O)Oc1ccccc1C(=O)O", "--quiet"])
        with patch.dict(os.environ, {"AQOE_API_KEY": "aqoe_live_test"}, clear=False):
            with patch("urllib.request.urlopen", side_effect=mock_urlopen):
                cmd_admet(args)
        req = captured[-1]
        self.assertTrue(req.full_url.endswith("/pharma/admet-smiles"))
        body = json.loads(req.data)
        self.assertEqual(body, {"smiles": "CC(=O)Oc1ccccc1C(=O)O"})


class TestEngineFlag(unittest.TestCase):
    """K-319 (19.09.2026, партнер): "перевір в cli утіліті, та мсп, там
    теж ці режими повинні бути" -- --engine sets X-AQOE-Engine-Mode on
    the outbound request; the header this repo's own middleware
    (api/middleware/engine_pref.py) already checks before any license/
    tier lookup, so it works with a plain API key too."""

    def setUp(self):
        self.parser = build_parser()

    def _capture_request(self, response_data: dict):
        import json as _json
        captured = []

        def mock_urlopen(req, timeout=None):
            captured.append(req)
            mock_resp = MagicMock()
            mock_resp.__enter__ = lambda s: s
            mock_resp.__exit__ = MagicMock(return_value=False)
            mock_resp.read.return_value = _json.dumps(response_data).encode()
            return mock_resp

        return mock_urlopen, captured

    def test_screen_engine_flag_sets_header(self):
        from aqoe_cli.main import cmd_screen
        mock_urlopen, captured = self._capture_request({"hits": [], "eu_ai_act_cert": None})
        args = self.parser.parse_args([
            "screen", "CCO", "--target", "EGFR", "--engine", "wasm_unlimited", "--quiet",
        ])
        with patch.dict(os.environ, {"AQOE_API_KEY": "aqoe_live_test"}, clear=False):
            with patch("urllib.request.urlopen", side_effect=mock_urlopen):
                cmd_screen(args)
        headers = dict(captured[-1].headers)
        self.assertEqual(headers.get("X-aqoe-engine-mode"), "wasm_unlimited")

    def test_admet_no_engine_flag_omits_header(self):
        from aqoe_cli.main import cmd_admet
        mock_urlopen, captured = self._capture_request({"status": "success"})
        args = self.parser.parse_args(["admet", "CCO", "--quiet"])
        with patch.dict(os.environ, {"AQOE_API_KEY": "aqoe_live_test"}, clear=False):
            with patch("urllib.request.urlopen", side_effect=mock_urlopen):
                cmd_admet(args)
        headers = dict(captured[-1].headers)
        self.assertNotIn("X-aqoe-engine-mode", headers)

    def test_vqe_engine_flag_sets_header(self):
        from aqoe_cli.main import cmd_vqe
        mock_urlopen, captured = self._capture_request({"result": {}})
        args = self.parser.parse_args(["vqe", "H2O", "--engine", "rust_native", "--quiet"])
        with patch.dict(os.environ, {"AQOE_API_KEY": "aqoe_live_test"}, clear=False):
            with patch("urllib.request.urlopen", side_effect=mock_urlopen):
                cmd_vqe(args)
        headers = dict(captured[-1].headers)
        self.assertEqual(headers.get("X-aqoe-engine-mode"), "rust_native")

    def test_python_not_in_engine_choices(self):
        """K-318: python must never be a user-selectable engine choice,
        including here -- argparse rejects it before any request is made."""
        with self.assertRaises(SystemExit):
            self.parser.parse_args(["admet", "CCO", "--engine", "python"])

    def test_engine_choices_match_backend_valid_modes(self):
        from aqoe_cli.main import ENGINE_CHOICES
        self.assertEqual(set(ENGINE_CHOICES), {"auto", "rust_native", "wasm", "wasm_unlimited"})


if __name__ == "__main__":
    unittest.main()
