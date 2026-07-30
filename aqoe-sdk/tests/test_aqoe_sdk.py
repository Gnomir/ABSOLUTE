"""Tests for aqoe SDK — no network calls, all mocked."""

import json
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch, mock_open

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_screen_response(n=3):
    hits = [
        {
            "smiles": f"CCO{i}",
            "ic50_nm": 2.3 + i,
            "pic50": 8.1 - i * 0.1,
            "qed_score": 0.82,
            "herg_risk": "LOW",
            "drug_size_class": "DRUG_LIKE",
            "selectivity_index": 12.4,
        }
        for i in range(n)
    ]
    return {
        "hits": hits,
        "hits_count": n,
        "total_screened": 100,
        "certificate_hash": "sha256:abc123def456",
        "immutable_hash": "sha256:abc123def456",
        "quantum_engine": "rust_native",
        "computation_time": 0.042,
    }


def _make_admet_response():
    # Flat dict — matches /pharma/admet-smiles response format
    return {
        "smiles": "CC(=O)OC1=CC=CC=C1C(=O)O",
        "caco2_class": "HIGH",
        "bcs_class": "I",
        "bbb_class": "CNS-",
        "oral_bioavailability_class": "HIGH",
        "plasma_protein_binding_pct": 85.2,
        "vd_l_kg": 0.14,
        "cyp3a4_risk": "LOW",
        "metabolic_stability": "HIGH",
        "estimated_half_life_h": 0.3,
        "excretion_route": "RENAL",
        "herg_risk": "LOW",
        "ames_mutagenicity_risk": "LOW",
        "hepatotoxicity_risk": "LOW",
        "improvement_suggestions": ["Consider fluorine bioisostere"],
        "suggestions": ["Consider fluorine bioisostere"],
        "certificate_hash": "sha256:admet123",
        "quantum_engine": "rust_native",
        "status": "success",
    }


def _make_vqe_response():
    return {
        "status": "success",
        "operation": "vqe_compute",
        "result": {
            "ground_state_energy_hartree": -76.026342,
            "homo_lumo_gap_ev": 8.741,
            "num_electrons": 10,
            "quantum_engine": "rust_native",
        },
        "certificate_hash": "sha256:vqe999",
    }


# ---------------------------------------------------------------------------
# AqoeResult tests
# ---------------------------------------------------------------------------

class TestAqoeResult(unittest.TestCase):

    def setUp(self):
        sys.path.insert(0, str(Path(__file__).parent.parent))
        from aqoe.result import AqoeResult
        self.AqoeResult = AqoeResult

    def test_attribute_access_hits(self):
        r = self.AqoeResult(_make_screen_response())
        self.assertEqual(r.quantum_engine, "rust_native")
        self.assertAlmostEqual(r.computation_time, 0.042)

    def test_certificate_property(self):
        r = self.AqoeResult(_make_screen_response())
        self.assertEqual(r.certificate, "sha256:abc123def456")

    def test_certificate_none_when_missing(self):
        r = self.AqoeResult({"hits": [], "quantum_engine": "rust"})
        self.assertIsNone(r.certificate)

    def test_cite_returns_bibtex(self):
        r = self.AqoeResult(_make_screen_response(), version="1.0.0")
        bib = r.cite()
        self.assertIn("@software{mironov2026aqoe", bib)
        self.assertIn("Mironov", bib)
        self.assertIn("1.0.0", bib)
        self.assertIn("sha256:abc123def456", bib)

    def test_methods_text_contains_formula(self):
        r = self.AqoeResult(_make_screen_response())
        text = r.methods_text()
        self.assertIn("cos²(2εθ)", text)
        self.assertIn("holomisha", text)
        self.assertIn("0.995", text)

    def test_len_uses_hits(self):
        r = self.AqoeResult(_make_screen_response(5))
        self.assertEqual(len(r), 5)

    def test_len_single_result(self):
        r = self.AqoeResult({"ground_state_energy_hartree": -76.0})
        self.assertEqual(len(r), 1)

    def test_iter_yields_result_objects(self):
        r = self.AqoeResult(_make_screen_response(3))
        items = list(r)
        self.assertEqual(len(items), 3)
        for item in items:
            self.assertIsInstance(item, self.AqoeResult)

    def test_get_with_default(self):
        r = self.AqoeResult({"a": 1})
        self.assertEqual(r.get("a"), 1)
        self.assertIsNone(r.get("missing"))
        self.assertEqual(r.get("missing", 99), 99)

    def test_contains(self):
        r = self.AqoeResult({"hits": [], "quantum_engine": "rust"})
        self.assertIn("hits", r)
        self.assertNotIn("nonexistent", r)

    def test_to_dict(self):
        data = _make_screen_response()
        r = self.AqoeResult(data)
        self.assertEqual(r.to_dict(), data)

    def test_to_json(self):
        r = self.AqoeResult({"key": "value"})
        parsed = json.loads(r.to_json())
        self.assertEqual(parsed["key"], "value")

    def test_repr_contains_endpoint(self):
        r = self.AqoeResult(_make_screen_response(3), endpoint="pharma/screen")
        s = repr(r)
        self.assertIn("pharma/screen", s)
        self.assertIn("n=3", s)

    def test_attribute_error_for_missing(self):
        r = self.AqoeResult({"a": 1})
        with self.assertRaises(AttributeError):
            _ = r.nonexistent_field

    def test_to_df_without_pandas(self):
        """Without pandas installed, to_df returns list of dicts."""
        import importlib
        r = self.AqoeResult(_make_screen_response(2))
        with patch.dict("sys.modules", {"pandas": None}):
            result = r.to_df()
        self.assertIsInstance(result, list)
        self.assertEqual(len(result), 2)

    def test_admet_result_attributes(self):
        # /pharma/admet-smiles returns a flat dict — no nested "compounds" key
        r = self.AqoeResult(_make_admet_response(), endpoint="pharma/admet")
        self.assertEqual(r.caco2_class, "HIGH")
        self.assertEqual(r.bcs_class, "I")
        self.assertEqual(r.herg_risk, "LOW")

    def test_admet_correct_field_names(self):
        """Verify the exact API field names used by the ADMET endpoint."""
        r = self.AqoeResult(_make_admet_response(), endpoint="pharma/admet")
        # These must match api/routes/pharma.py response field names exactly
        self.assertAlmostEqual(r.estimated_half_life_h, 0.3)
        self.assertEqual(r.ames_mutagenicity_risk, "LOW")

    def test_getitem_string_returns_scalar(self):
        """result['key'] must return a scalar, not a pandas Series."""
        r = self.AqoeResult({"status": "ok", "engine": "rust_native"})
        # Must return plain Python str, not a pandas Series
        val = r["status"]
        self.assertEqual(val, "ok")
        self.assertIsInstance(val, str)

    def test_getitem_list_returns_dataframe_columns(self):
        """result[['col1','col2']] returns those columns via pandas."""
        try:
            import pandas  # skip gracefully if not installed
        except ImportError:
            self.skipTest("pandas not installed")
        r = self.AqoeResult(_make_screen_response(3))
        cols = r[["smiles", "herg_risk"]]
        # Should be a pandas DataFrame with 2 columns and 3 rows
        self.assertEqual(list(cols.columns), ["smiles", "herg_risk"])
        self.assertEqual(len(cols), 3)


# ---------------------------------------------------------------------------
# Auth tests
# ---------------------------------------------------------------------------

class TestAuth(unittest.TestCase):

    def setUp(self):
        sys.path.insert(0, str(Path(__file__).parent.parent))

    def test_resolve_from_env(self):
        from aqoe.auth import resolve_api_key
        with patch.dict("os.environ", {"AQOE_API_KEY": "aqoe_live_env123"}):
            key = resolve_api_key()
        self.assertEqual(key, "aqoe_live_env123")

    def test_resolve_direct_overrides_env(self):
        from aqoe.auth import resolve_api_key
        with patch.dict("os.environ", {"AQOE_API_KEY": "aqoe_live_env123"}):
            key = resolve_api_key("aqoe_live_direct")
        self.assertEqual(key, "aqoe_live_direct")

    def test_resolve_returns_none_when_no_key(self):
        from aqoe.auth import resolve_api_key
        env = {k: v for k, v in __import__("os").environ.items() if k != "AQOE_API_KEY"}
        with patch.dict("os.environ", env, clear=True):
            with patch("aqoe.auth._CONFIG_PATH", Path("/nonexistent/config.json")):
                key = resolve_api_key()
        self.assertIsNone(key)


# ---------------------------------------------------------------------------
# HTTP transport tests
# ---------------------------------------------------------------------------

class TestHttpTransport(unittest.TestCase):

    def setUp(self):
        sys.path.insert(0, str(Path(__file__).parent.parent))

    def _make_transport(self):
        from aqoe._http import HttpTransport
        return HttpTransport(api_key="aqoe_live_test123", base_url="https://test.api")

    def test_headers_developer_key(self):
        t = self._make_transport()
        h = t._headers()
        self.assertIn("Authorization", h)
        self.assertTrue(h["Authorization"].startswith("Bearer"))

    def test_headers_license_key(self):
        from aqoe._http import HttpTransport
        t = HttpTransport(api_key="STARTER-KEY-001", base_url="https://test.api")
        h = t._headers()
        self.assertIn("X-License-Key", h)
        self.assertNotIn("Authorization", h)

    def test_post_calls_correct_url(self):
        import urllib.request
        t = self._make_transport()

        mock_resp = MagicMock()
        mock_resp.read.return_value = json.dumps({"status": "ok"}).encode()
        mock_resp.__enter__ = lambda s: s
        mock_resp.__exit__ = MagicMock(return_value=False)

        with patch("urllib.request.urlopen", return_value=mock_resp) as mock_open:
            result = t.get("/health")

        call_args = mock_open.call_args
        req = call_args[0][0]
        self.assertIn("/api/v1/health", req.full_url)
        self.assertEqual(result["status"], "ok")

    def test_get_direct_no_api_v1_prefix(self):
        """get_direct() must NOT prepend /api/v1 — used for /health endpoint."""
        import urllib.request
        t = self._make_transport()

        mock_resp = MagicMock()
        mock_resp.read.return_value = json.dumps({"status": "healthy"}).encode()
        mock_resp.__enter__ = lambda s: s
        mock_resp.__exit__ = MagicMock(return_value=False)

        with patch("urllib.request.urlopen", return_value=mock_resp) as mock_open:
            result = t.get_direct("/health")

        req = mock_open.call_args[0][0]
        self.assertNotIn("/api/v1", req.full_url)
        self.assertTrue(req.full_url.endswith("/health"))
        self.assertEqual(result["status"], "healthy")

    def test_raises_authentication_error_on_401(self):
        import urllib.error
        from aqoe.exceptions import AuthenticationError
        t = self._make_transport()

        err = urllib.error.HTTPError(
            url="https://test.api/api/v1/health",
            code=401,
            msg="Unauthorized",
            hdrs=MagicMock(get=lambda k, d="": d),
            fp=io_mock(b'{"detail":"Invalid key"}'),
        )
        with patch("urllib.request.urlopen", side_effect=err):
            with self.assertRaises(AuthenticationError):
                t.get("/health")

    def test_raises_rate_limit_error_on_429(self):
        import urllib.error
        from aqoe.exceptions import RateLimitError
        t = self._make_transport()

        headers_mock = MagicMock()
        headers_mock.get = lambda k, d="60": "60" if k == "Retry-After" else d

        err = urllib.error.HTTPError(
            url="https://test.api/api/v1/health",
            code=429,
            msg="Too Many Requests",
            hdrs=headers_mock,
            fp=io_mock(b'{"detail":"Rate limited"}'),
        )
        with patch("urllib.request.urlopen", side_effect=err):
            with self.assertRaises(RateLimitError) as ctx:
                t.get("/health")
        self.assertEqual(ctx.exception.retry_after, 60)

    def test_raises_connection_error_on_url_error(self):
        import urllib.error
        from aqoe.exceptions import AqoeConnectionError
        t = self._make_transport()

        err = urllib.error.URLError(reason="Name or service not known")
        with patch("urllib.request.urlopen", side_effect=err):
            with self.assertRaises(AqoeConnectionError):
                t.get("/health")


def io_mock(data: bytes):
    import io
    return io.BytesIO(data)


# ---------------------------------------------------------------------------
# AqoeClient input resolution tests
# ---------------------------------------------------------------------------

class TestClientInputResolution(unittest.TestCase):

    def setUp(self):
        sys.path.insert(0, str(Path(__file__).parent.parent))

    def _make_client(self):
        from aqoe.client import AqoeClient
        with patch("aqoe.auth.resolve_api_key", return_value="aqoe_live_test"):
            return AqoeClient()

    def test_resolve_smiles_list(self):
        client = self._make_client()
        smiles, n = client._resolve_compounds(["CCO", "c1ccccc1"])
        self.assertEqual(smiles, ["CCO", "c1ccccc1"])
        self.assertEqual(n, 2)

    def test_resolve_filters_empty(self):
        client = self._make_client()
        smiles, n = client._resolve_compounds(["CCO", "", "  ", "c1ccccc1"])
        self.assertEqual(smiles, ["CCO", "c1ccccc1"])
        self.assertEqual(n, 2)

    def test_resolve_csv_file(self):
        client = self._make_client()
        csv_content = "smiles,name\nCCO,ethanol\nc1ccccc1,benzene\n"
        with patch("builtins.open", mock_open(read_data=csv_content)):
            with patch("pathlib.Path.exists", return_value=True):
                with patch("pathlib.Path.suffix", new_callable=lambda: property(lambda self: ".csv")):
                    pass

    def test_resolve_invalid_type_raises(self):
        from aqoe.exceptions import InvalidInputError
        client = self._make_client()
        with self.assertRaises(InvalidInputError):
            client._resolve_compounds(12345)

    def test_resolve_file_not_found(self):
        from aqoe.exceptions import InvalidInputError
        client = self._make_client()
        with self.assertRaises(InvalidInputError):
            client._resolve_compounds("/nonexistent/path/library.csv")


# ---------------------------------------------------------------------------
# Module-level function tests (mocked HTTP)
# ---------------------------------------------------------------------------

class TestModuleFunctions(unittest.TestCase):

    def setUp(self):
        sys.path.insert(0, str(Path(__file__).parent.parent))

    def _mock_post(self, response_data):
        from aqoe._http import HttpTransport
        return patch.object(HttpTransport, "post", return_value=response_data)

    def _mock_get(self, response_data=None, *, side_effect=None):
        from aqoe._http import HttpTransport
        if side_effect is not None:
            return patch.object(HttpTransport, "get", side_effect=side_effect)
        return patch.object(HttpTransport, "get", return_value=response_data)

    def _mock_get_direct(self, response_data=None, *, side_effect=None):
        from aqoe._http import HttpTransport
        if side_effect is not None:
            return patch.object(HttpTransport, "get_direct", side_effect=side_effect)
        return patch.object(HttpTransport, "get_direct", return_value=response_data)

    def test_screen_returns_aqoe_result(self):
        import aqoe
        with patch("aqoe.auth.resolve_api_key", return_value="aqoe_live_test"):
            with self._mock_post(_make_screen_response(3)):
                hits = aqoe.screen(["CCO", "c1ccccc1"], target="COX2")
        from aqoe.result import AqoeResult
        self.assertIsInstance(hits, AqoeResult)
        self.assertEqual(len(hits), 3)
        self.assertIsNotNone(hits.certificate)

    def test_screen_accepts_list(self):
        import aqoe
        with patch("aqoe.auth.resolve_api_key", return_value="aqoe_live_test"):
            with self._mock_post(_make_screen_response(2)):
                hits = aqoe.screen(["CCO", "c1ccccc1"], target="EGFR", top=10)
        self.assertEqual(len(hits), 2)

    def test_admet_returns_result(self):
        import aqoe
        with patch("aqoe.auth.resolve_api_key", return_value="aqoe_live_test"):
            with self._mock_post(_make_admet_response()):
                profile = aqoe.admet("CC(=O)OC1=CC=CC=C1C(=O)O")
        from aqoe.result import AqoeResult
        self.assertIsInstance(profile, AqoeResult)
        # /pharma/admet-smiles returns flat dict — all fields are top-level
        self.assertEqual(profile.caco2_class, "HIGH")
        self.assertEqual(profile.bcs_class, "I")
        self.assertEqual(profile.quantum_engine, "rust_native")

    def test_vqe_returns_result(self):
        import aqoe
        with patch("aqoe.auth.resolve_api_key", return_value="aqoe_live_test"):
            with self._mock_post(_make_vqe_response()):
                result = aqoe.vqe("H2O")
        from aqoe.result import AqoeResult
        self.assertIsInstance(result, AqoeResult)

    def test_health_returns_dict(self):
        import aqoe
        with patch("aqoe.auth.resolve_api_key", return_value="aqoe_live_test"):
            with self._mock_get_direct({"status": "ok", "quantum_engine": "rust_native", "version": "1.0.0"}):
                h = aqoe.health()
        self.assertEqual(h["status"], "ok")
        self.assertEqual(h["engine"], "rust_native")
        self.assertIn("latency_ms", h)

    def test_health_error_returns_error_dict(self):
        import aqoe
        from aqoe.exceptions import AqoeConnectionError
        with patch("aqoe.auth.resolve_api_key", return_value="aqoe_live_test"):
            with self._mock_get_direct(side_effect=AqoeConnectionError("offline")):
                h = aqoe.health()
        self.assertEqual(h["status"], "error")
        self.assertIn("error", h)

    def test_screen_cite_contains_bibtex(self):
        import aqoe
        with patch("aqoe.auth.resolve_api_key", return_value="aqoe_live_test"):
            with self._mock_post(_make_screen_response()):
                hits = aqoe.screen(["CCO"], target="COX2")
        cite = hits.cite()
        self.assertIn("@software", cite)
        self.assertIn("Mironov", cite)

    def test_admet_empty_smiles_raises(self):
        import aqoe
        from aqoe.exceptions import InvalidInputError
        with patch("aqoe.auth.resolve_api_key", return_value="aqoe_live_test"):
            with self.assertRaises(InvalidInputError):
                aqoe.admet("")

    def test_optimize_unknown_module_raises(self):
        import aqoe
        from aqoe.exceptions import InvalidInputError
        with patch("aqoe.auth.resolve_api_key", return_value="aqoe_live_test"):
            with self.assertRaises(InvalidInputError):
                aqoe.optimize({}, module="quantum_teleportation")

    def test_configure_sets_default_client(self):
        import aqoe
        aqoe._default_client = None
        with patch("aqoe.auth.resolve_api_key", return_value="aqoe_live_test"):
            aqoe.configure("aqoe_live_testkey123")
        self.assertIsNotNone(aqoe._default_client)
        self.assertEqual(aqoe._default_client._http.api_key, "aqoe_live_testkey123")
        aqoe._default_client = None  # clean up

    def test_save_api_key_callable(self):
        import aqoe
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            config = Path(d) / ".aqoe" / "config.json"
            with patch("aqoe.auth._CONFIG_PATH", config):
                aqoe.save_api_key("aqoe_live_saved")
            import json
            data = json.loads(config.read_text())
            self.assertEqual(data["api_key"], "aqoe_live_saved")

    def test_route_calls_api(self):
        import aqoe
        route_resp = {
            "routes": [{"vehicle": 1, "stops": ["A", "B"]}],
            "total_distance_km": 42.5,
            "certificate_hash": "sha256:route123",
        }
        with patch("aqoe.auth.resolve_api_key", return_value="aqoe_live_test"):
            with self._mock_post(route_resp):
                result = aqoe.route(
                    [{"name": "Depot", "lat": 50.4, "lon": 30.5}],
                    n_vehicles=1,
                )
        from aqoe.result import AqoeResult
        self.assertIsInstance(result, AqoeResult)
        self.assertIsNotNone(result.certificate)

    def test_var_calls_api(self):
        import aqoe
        var_resp = {
            "var_95_usd": 4800.0,
            "var_99_usd": 7200.0,
            "cvar_95_usd": 6000.0,
            "cvar_99_usd": 9000.0,
            "certificate_hash": "sha256:var456",
        }
        with patch("aqoe.auth.resolve_api_key", return_value="aqoe_live_test"):
            with self._mock_post(var_resp):
                result = aqoe.var(
                    [{"symbol": "AAPL", "weight_pct": 100, "annual_vol_pct": 28}],
                    portfolio_value=100_000,
                )
        from aqoe.result import AqoeResult
        self.assertIsInstance(result, AqoeResult)
        self.assertEqual(result.var_99_usd, 7200.0)

    def test_bond_analysis_calls_api(self):
        import aqoe
        bond_resp = {
            "result": {
                "bond_length_angstrom": 0.957,
                "bond_energy_kj_mol": 459.0,
                "bond_order": 1.0,
                "bond_type": "O-H",
                "hybridization": "sp3",
            },
            "certificate_hash": "sha256:bond789",
        }
        with patch("aqoe.auth.resolve_api_key", return_value="aqoe_live_test"):
            with self._mock_post(bond_resp):
                result = aqoe.bond_analysis("H2O")
        from aqoe.result import AqoeResult
        self.assertIsInstance(result, AqoeResult)

    def test_mol_properties_calls_api(self):
        import aqoe
        props_resp = {
            "result": {
                "formula": "CH4",
                "molecular_weight": 16.04,
                "num_electrons": 10,
                "homo_lumo_gap_ev": 12.3,
            },
            "certificate_hash": "sha256:props012",
        }
        with patch("aqoe.auth.resolve_api_key", return_value="aqoe_live_test"):
            with self._mock_post(props_resp):
                result = aqoe.mol_properties("CH4")
        from aqoe.result import AqoeResult
        self.assertIsInstance(result, AqoeResult)

    def test_benchmark_calls_api(self):
        import aqoe
        bench_resp = {
            "throughput_ops_sec": 197_800_000,
            "latency_ms": 0.05,
            "engine": "rust_native",
            "complexity": "O(1) per oracle call",
        }
        with patch("aqoe.auth.resolve_api_key", return_value="aqoe_live_test"):
            with self._mock_get(bench_resp):
                result = aqoe.benchmark()
        from aqoe.result import AqoeResult
        self.assertIsInstance(result, AqoeResult)
        self.assertEqual(result.engine, "rust_native")

    def test_admet_posts_to_smiles_endpoint(self):
        """admet() must call /pharma/admet-smiles, not /pharma/admet."""
        import aqoe
        from aqoe._http import HttpTransport
        calls = []

        def capture_post(path, body):
            calls.append((path, body))
            return _make_admet_response()

        with patch("aqoe.auth.resolve_api_key", return_value="aqoe_live_test"):
            with patch.object(HttpTransport, "post", side_effect=capture_post):
                aqoe.admet("CC(=O)OC1=CC=CC=C1C(=O)O")

        self.assertEqual(len(calls), 1)
        path, body = calls[0]
        self.assertEqual(path, "/pharma/admet-smiles")
        self.assertIn("smiles", body)
        self.assertNotIn("compounds", body)
        self.assertNotIn("n_compounds", body)

    def test_screen_posts_to_smiles_endpoint(self):
        """screen() must call /pharma/screen-smiles, not /pharma/screen."""
        import aqoe
        from aqoe._http import HttpTransport
        calls = []

        def capture_post(path, body):
            calls.append((path, body))
            return _make_screen_response(2)

        with patch("aqoe.auth.resolve_api_key", return_value="aqoe_live_test"):
            with patch.object(HttpTransport, "post", side_effect=capture_post):
                aqoe.screen(["CCO", "c1ccccc1"], target="COX2")

        self.assertEqual(len(calls), 1)
        path, body = calls[0]
        self.assertEqual(path, "/pharma/screen-smiles")
        # Body must contain a raw SMILES list, not Compound objects
        self.assertIn("compounds", body)
        self.assertIsInstance(body["compounds"][0], str)

    def test_admet_suggestions_alias(self):
        """admet result exposes improvement_suggestions as suggestions too."""
        import aqoe
        with patch("aqoe.auth.resolve_api_key", return_value="aqoe_live_test"):
            with self._mock_post(_make_admet_response()):
                profile = aqoe.admet("CC(=O)OC1=CC=CC=C1C(=O)O")
        self.assertIsNotNone(profile.improvement_suggestions)
        self.assertIsNotNone(profile.suggestions)
        self.assertEqual(profile.improvement_suggestions, profile.suggestions)

    def test_all_exports_present(self):
        import aqoe
        for name in aqoe.__all__:
            self.assertTrue(hasattr(aqoe, name), f"Missing: {name}")

    def test_invalid_input_error_importable(self):
        from aqoe.exceptions import InvalidInputError
        from aqoe import InvalidInputError as IE2
        self.assertIs(InvalidInputError, IE2)


# ---------------------------------------------------------------------------
# Exceptions tests
# ---------------------------------------------------------------------------

class TestExceptions(unittest.TestCase):

    def setUp(self):
        sys.path.insert(0, str(Path(__file__).parent.parent))

    def test_aqoe_error_has_status_code(self):
        from aqoe.exceptions import AqoeError
        e = AqoeError("test", status_code=500)
        self.assertEqual(e.status_code, 500)
        self.assertEqual(str(e), "test")

    def test_rate_limit_has_retry_after(self):
        from aqoe.exceptions import RateLimitError
        e = RateLimitError("too many", retry_after=120)
        self.assertEqual(e.retry_after, 120)
        self.assertEqual(e.status_code, 429)

    def test_exception_hierarchy(self):
        from aqoe.exceptions import (
            AqoeError, AuthenticationError, RateLimitError,
            QuotaExceededError, AqoeConnectionError
        )
        self.assertTrue(issubclass(AuthenticationError, AqoeError))
        self.assertTrue(issubclass(RateLimitError, AqoeError))
        self.assertTrue(issubclass(QuotaExceededError, AqoeError))
        self.assertTrue(issubclass(AqoeConnectionError, AqoeError))


# ---------------------------------------------------------------------------
# CLI tests
# ---------------------------------------------------------------------------

class TestCLI(unittest.TestCase):

    def setUp(self):
        sys.path.insert(0, str(Path(__file__).parent.parent.parent / "aqoe-cli"))

    def test_parser_screen_command(self):
        from aqoe_cli.main import build_parser
        p = build_parser()
        args = p.parse_args(["screen", "library.csv", "--target", "COX2", "--top", "25"])
        self.assertEqual(args.command, "screen")
        self.assertEqual(args.compounds, "library.csv")
        self.assertEqual(args.target, "COX2")
        self.assertEqual(args.top, 25)

    def test_parser_admet_command(self):
        from aqoe_cli.main import build_parser
        p = build_parser()
        args = p.parse_args(["admet", "CC(=O)OC1=CC=CC=C1C(=O)O"])
        self.assertEqual(args.command, "admet")
        self.assertEqual(args.smiles, "CC(=O)OC1=CC=CC=C1C(=O)O")

    def test_parser_vqe_command(self):
        from aqoe_cli.main import build_parser
        p = build_parser()
        args = p.parse_args(["vqe", "H2O", "--basis", "sto-3g"])
        self.assertEqual(args.molecule, "H2O")
        self.assertEqual(args.basis, "sto-3g")

    def test_parser_auth_set_key(self):
        from aqoe_cli.main import build_parser
        p = build_parser()
        args = p.parse_args(["auth", "set-key", "aqoe_live_abc123"])
        self.assertEqual(args.auth_command, "set-key")
        self.assertEqual(args.key, "aqoe_live_abc123")

    def test_parser_optimize_default_module(self):
        from aqoe_cli.main import build_parser
        p = build_parser()
        args = p.parse_args(["optimize", "problem.json"])
        self.assertEqual(args.module, "logistics")

    def test_load_smiles_from_string(self):
        from aqoe_cli.main import _load_smiles
        result = _load_smiles("CC(=O)OC1=CC=CC=C1C(=O)O")
        self.assertEqual(result, ["CC(=O)OC1=CC=CC=C1C(=O)O"])

    def test_cite_command_outputs_bibtex(self, capsys=None):
        from aqoe_cli.main import build_parser, cmd_cite
        import io, sys
        p = build_parser()
        args = p.parse_args(["cite"])
        captured = io.StringIO()
        old_stdout = sys.stdout
        sys.stdout = captured
        try:
            cmd_cite(args)
        finally:
            sys.stdout = old_stdout
        out = captured.getvalue()
        self.assertIn("@software", out)
        self.assertIn("Mironov", out)
        self.assertIn("AQOE", out)

    def test_print_table_no_crash_empty(self):
        from aqoe_cli.main import _print_table
        import io, sys
        captured = io.StringIO()
        old_stdout = sys.stdout
        sys.stdout = captured
        try:
            _print_table([])
        finally:
            sys.stdout = old_stdout
        self.assertIn("no results", captured.getvalue())

    def test_print_table_formats_columns(self):
        from aqoe_cli.main import _print_table
        import io, sys
        rows = [{"smiles": "CCO", "ic50_nm": 2.3, "herg_risk": "LOW"}]
        captured = io.StringIO()
        old_stdout = sys.stdout
        sys.stdout = captured
        try:
            _print_table(rows, ["smiles", "ic50_nm", "herg_risk"])
        finally:
            sys.stdout = old_stdout
        out = captured.getvalue()
        self.assertIn("CCO", out)
        self.assertIn("herg_risk", out)


# ---------------------------------------------------------------------------
# certify() tests (D-01 fix — EU AI Act certified NAS)
# ---------------------------------------------------------------------------

class TestCertify(unittest.TestCase):

    def setUp(self):
        sys.path.insert(0, str(Path(__file__).parent.parent))

    def _make_cert_response(self):
        return {
            "status": "certified",
            "search": {
                "pareto_front": 100,
                "best_params": 12_500_000,
                "engine": "rust_native",
            },
            "verification": {
                "certainty": 1.0,
                "holomisha_status": "VERIFIED",
            },
            "certificate": {
                "certificate_id": "cert_abc123",
                "sha256": "sha256:certified456",
                "eu_ai_act_compliant": True,
                "issued_at": "2026-06-03T12:00:00Z",
            },
            "pipeline_time_ms": 84.3,
        }

    def _mock_post(self, response_data):
        from aqoe._http import HttpTransport
        return patch.object(HttpTransport, "post", return_value=response_data)

    def test_certify_returns_aqoe_result(self):
        from aqoe.client import AqoeClient
        from aqoe.result import AqoeResult
        client = AqoeClient.__new__(AqoeClient)
        from aqoe._http import HttpTransport
        client._http = HttpTransport(api_key="aqoe_live_test",
                                     base_url="http://localhost:8000")
        with self._mock_post(self._make_cert_response()):
            result = client.certify(param_budget=1_000_000)
        self.assertIsInstance(result, AqoeResult)

    def test_certify_posts_to_synergy_endpoint(self):
        from aqoe.client import AqoeClient
        from aqoe._http import HttpTransport
        client = AqoeClient.__new__(AqoeClient)
        client._http = HttpTransport(api_key="aqoe_live_test",
                                     base_url="http://localhost:8000")
        calls = []
        def capture(path, body):
            calls.append((path, body))
            return self._make_cert_response()
        with patch.object(HttpTransport, "post", side_effect=capture):
            client.certify(param_budget=500_000)
        self.assertEqual(len(calls), 1)
        path, body = calls[0]
        self.assertEqual(path, "/synergy/certified-nas")

    def test_certify_sends_param_budget(self):
        from aqoe.client import AqoeClient
        from aqoe._http import HttpTransport
        client = AqoeClient.__new__(AqoeClient)
        client._http = HttpTransport(api_key="aqoe_live_test",
                                     base_url="http://localhost:8000")
        calls = []
        def capture(path, body):
            calls.append(body)
            return self._make_cert_response()
        with patch.object(HttpTransport, "post", side_effect=capture):
            client.certify(param_budget=12_000_000)
        self.assertEqual(calls[0]["param_budget"], 12_000_000)

    def test_certify_default_task_type_nlp(self):
        from aqoe.client import AqoeClient
        from aqoe._http import HttpTransport
        client = AqoeClient.__new__(AqoeClient)
        client._http = HttpTransport(api_key="aqoe_live_test",
                                     base_url="http://localhost:8000")
        calls = []
        def capture(path, body):
            calls.append(body)
            return self._make_cert_response()
        with patch.object(HttpTransport, "post", side_effect=capture):
            client.certify(param_budget=1_000_000)
        self.assertEqual(calls[0]["task_type"], "nlp")

    def test_certify_custom_task_type(self):
        from aqoe.client import AqoeClient
        from aqoe._http import HttpTransport
        client = AqoeClient.__new__(AqoeClient)
        client._http = HttpTransport(api_key="aqoe_live_test",
                                     base_url="http://localhost:8000")
        calls = []
        def capture(path, body):
            calls.append(body)
            return self._make_cert_response()
        with patch.object(HttpTransport, "post", side_effect=capture):
            client.certify(param_budget=1_000_000, task_type="vision")
        self.assertEqual(calls[0]["task_type"], "vision")

    def test_certify_too_small_param_budget_raises(self):
        from aqoe.client import AqoeClient
        from aqoe.exceptions import InvalidInputError
        from aqoe._http import HttpTransport
        client = AqoeClient.__new__(AqoeClient)
        client._http = HttpTransport(api_key="aqoe_live_test",
                                     base_url="http://localhost:8000")
        with self.assertRaises(InvalidInputError):
            client.certify(param_budget=500)

    def test_certify_endpoint_in_result(self):
        from aqoe.client import AqoeClient
        from aqoe._http import HttpTransport
        client = AqoeClient.__new__(AqoeClient)
        client._http = HttpTransport(api_key="aqoe_live_test",
                                     base_url="http://localhost:8000")
        with self._mock_post(self._make_cert_response()):
            result = client.certify(param_budget=1_000_000)
        self.assertIn("synergy", result._endpoint)

    def test_certify_optional_latency_ms(self):
        from aqoe.client import AqoeClient
        from aqoe._http import HttpTransport
        client = AqoeClient.__new__(AqoeClient)
        client._http = HttpTransport(api_key="aqoe_live_test",
                                     base_url="http://localhost:8000")
        calls = []
        def capture(path, body):
            calls.append(body)
            return self._make_cert_response()
        with patch.object(HttpTransport, "post", side_effect=capture):
            client.certify(param_budget=1_000_000, latency_ms=50.0)
        self.assertIn("latency_ms", calls[0])
        self.assertEqual(calls[0]["latency_ms"], 50.0)

    def test_certify_no_latency_ms_when_not_specified(self):
        from aqoe.client import AqoeClient
        from aqoe._http import HttpTransport
        client = AqoeClient.__new__(AqoeClient)
        client._http = HttpTransport(api_key="aqoe_live_test",
                                     base_url="http://localhost:8000")
        calls = []
        def capture(path, body):
            calls.append(body)
            return self._make_cert_response()
        with patch.object(HttpTransport, "post", side_effect=capture):
            client.certify(param_budget=1_000_000)
        self.assertNotIn("latency_ms", calls[0])

    def test_certify_has_certify_method(self):
        from aqoe.client import AqoeClient
        self.assertTrue(hasattr(AqoeClient, "certify"))
        self.assertTrue(callable(AqoeClient.certify))


if __name__ == "__main__":
    unittest.main(verbosity=2)
