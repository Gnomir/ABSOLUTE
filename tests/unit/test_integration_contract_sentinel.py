# -*- coding: utf-8 -*-
"""
Tests for core/integration_contract_sentinel.py -- the new K-58 sentinel
that catches client-integration-contract drift (the root cause behind
K-55/aqoe-galaxy and K-56/aqoe-nextflow, and audit/findings/D.md's D-04).

Regression discipline: each probe is tested against BOTH a deliberately
broken fixture (must FAIL, and must FAIL for the real reason, not by
accident) and the real, already-fixed wrapper files (must PASS cleanly).
"""
import os

import pytest

os.environ.setdefault("TEST_MODE", "true")
os.environ.setdefault("CACHE_ISOLATION_SECRET", "dummy")
os.environ.setdefault("PYTHONIOENCODING", "utf-8")

from core.integration_contract_sentinel import (
    _extract_hit_field_lookups,
    _extract_labview_path_calls,
    _extract_mathematica_path_calls,
    _load_live_openapi_paths,
    _probe_client_wrapper,
    _probe_openapi_spec_matches_live_routes,
    _probe_path_literals,
    _screen_hit_field_names,
    run_sentinel,
    _PATH_LITERAL_CONSUMERS,
    _SCREEN_HIT_CONSUMERS,
)


class TestFieldExtraction:
    def test_extracts_hit_get_calls(self):
        src = 'x = hit.get("candidate_score", 0.0)\ny = hit.get("herg_risk")'
        assert _extract_hit_field_lookups(src) == {"candidate_score", "herg_risk"}

    def test_extracts_item_get_calls(self):
        src = 'row["score"] = item.get("candidate_score", "")'
        assert _extract_hit_field_lookups(src) == {"candidate_score"}

    def test_ignores_unrelated_get_calls(self):
        """Only hit/item/h receivers count -- a CSV row dict, a config
        dict, etc. are not screening-hit field lookups and must not be
        flagged, or every wrapper in the repo would be a false positive."""
        src = 'name = row.get("name") or row.get("NAME")\nurl = config.get("base_url")'
        assert _extract_hit_field_lookups(src) == set()

    def test_does_not_flag_generic_passthrough_loop(self):
        """`for k, v in item.items(): row[k] = v` is the correct pattern
        for forwarding unknown fields -- it contains no .get() call at
        all, so it must not appear in the extracted set."""
        src = "for k, v in item.items():\n    if k not in row:\n        row[k] = v"
        assert _extract_hit_field_lookups(src) == set()


class TestScreenHitFieldNames:
    def test_includes_known_real_fields(self):
        fields = _screen_hit_field_names()
        for real_field in ("smiles", "candidate_score", "binding_energy_kcal_mol",
                            "pic50", "herg_risk", "qed_score"):
            assert real_field in fields

    def test_excludes_known_fake_fields(self):
        """The exact fields the K-55/K-56 bugs assumed existed."""
        fields = _screen_hit_field_names()
        for fake_field in ("score", "binding_affinity", "compound", "probability"):
            assert fake_field not in fields


class TestProbeClientWrapper:
    def test_catches_artificially_broken_field(self, monkeypatch):
        """Regression test for the real bug class: a wrapper reading a
        field that doesn't exist on ScreenHit must FAIL, not silently
        pass. _probe_client_wrapper resolves its relpath argument against
        _REPO_ROOT, so the fixture is placed there via a temp file under
        a name outside the real aqoe-* tree, then cleaned up."""
        import core.integration_contract_sentinel as sentinel

        broken_relpath = "tests/unit/_tmp_broken_wrapper_fixture.py"
        broken_full = sentinel._REPO_ROOT / broken_relpath
        broken_full.write_text(
            'row["score"] = item.get("score", item.get("binding_affinity", ""))\n',
            encoding="utf-8",
        )
        try:
            result = _probe_client_wrapper(broken_relpath, _screen_hit_field_names())
        finally:
            broken_full.unlink(missing_ok=True)

        assert result.passed is False
        assert "score" in result.detail
        assert "binding_affinity" in result.detail

    def test_missing_file_fails_not_crashes(self):
        result = _probe_client_wrapper("aqoe-does-not-exist/nope.py", _screen_hit_field_names())
        assert result.passed is False
        assert "not found" in result.detail

    @pytest.mark.parametrize("relpath", list(_SCREEN_HIT_CONSUMERS))
    def test_known_wrappers_pass_cleanly(self, relpath):
        """The three wrappers this sentinel already covers were fixed
        this session (K-55 galaxy, K-56 nextflow, and KNIME on
        2026-08-21) -- they must all pass, proving the sentinel would
        have caught each bug before it shipped, not just after."""
        result = _probe_client_wrapper(relpath, _screen_hit_field_names())
        assert result.passed is True, result.detail


class TestOpenApiDriftProbe:
    def test_catches_wrong_path(self, monkeypatch):
        """A documented path that doesn't exist on the live app (renamed,
        re-prefixed, or removed) must FAIL -- the exact shape of the real
        bugs found and fixed this session (/synergy/certified-nas missing
        its /api/v1 prefix, /api/v1/energy/optimize missing its /grid/
        segment)."""
        import core.integration_contract_sentinel as sentinel

        monkeypatch.setattr(
            sentinel, "_load_documented_openapi_paths",
            lambda yaml_path=None: {"/this/path/does/not/exist"})

        result = _probe_openapi_spec_matches_live_routes()
        assert result.passed is False
        assert "/this/path/does/not/exist" in result.detail

    def test_real_spec_matches_live_routes(self):
        """The real aqoe-openapi/openapi.yaml, after the K-58 path fixes
        (/api/v1/synergy/certified-nas, /api/v1/energy/grid/optimize),
        must resolve cleanly against the live app."""
        result = _probe_openapi_spec_matches_live_routes()
        assert result.passed is True, result.detail


class TestMathematicaPathExtraction:
    def test_extracts_prefixed_and_raw_calls(self):
        src = (
            'AqoeHealth[] := aqoeJSON[aqoeGetRaw["/health"]]\n'
            'AqoeBenchmark[] := aqoeJSON[aqoeGet["/benchmark/quick"]]\n'
            'AqoeCompute[q_] := aqoeJSON[aqoePost["/optimize", body]]\n'
        )
        assert _extract_mathematica_path_calls(src) == [
            ("/health", True),
            ("/benchmark/quick", False),
            ("/optimize", False),
        ]

    def test_ignores_unrelated_string_literals(self):
        """A doc-string or usage message mentioning a path-shaped string
        that is NOT an argument to aqoeGet/aqoeGetRaw/aqoePost must not be
        extracted -- otherwise this probe would flag comments/usage text,
        not real call sites."""
        src = 'AqoeHealth::usage = "AqoeHealth[] -- GET /health. Returns status."'
        assert _extract_mathematica_path_calls(src) == []


class TestLabviewPathExtraction:
    def test_extracts_raw_and_prefixed_calls(self):
        src = (
            'resp = _request(base_url, api_key, "GET", "/health", raw_path=True)\n'
            'resp = _request(base_url, api_key, "GET", "/benchmark/quick")\n'
            'resp = _request(base_url, api_key, "POST", "/optimize", body)\n'
        )
        assert _extract_labview_path_calls(src) == [
            ("/health", True),
            ("/benchmark/quick", False),
            ("/optimize", False),
        ]


class TestProbePathLiterals:
    def test_catches_artificially_broken_mathematica_path(self, monkeypatch):
        """Regression test for the real bug class (K-60): a hardcoded call
        site targeting a path that isn't live must FAIL, even though the
        path is never documented anywhere in openapi.yaml -- this probe is
        independent of probe #1's documented-path check."""
        import core.integration_contract_sentinel as sentinel

        broken_relpath = "tests/unit/_tmp_broken_mathematica_fixture.m"
        broken_full = sentinel._REPO_ROOT / broken_relpath
        broken_full.write_text(
            'AqoeHealth[] := aqoeJSON[aqoeGet["/health"]]\n',  # should be aqoeGetRaw
            encoding="utf-8",
        )
        try:
            live = _load_live_openapi_paths()
            result = _probe_path_literals(
                broken_relpath, _extract_mathematica_path_calls, live)
        finally:
            broken_full.unlink(missing_ok=True)

        assert result.passed is False
        assert "/api/v1/health" in result.detail

    def test_missing_file_fails_not_crashes(self):
        live = _load_live_openapi_paths()
        result = _probe_path_literals(
            "aqoe-does-not-exist/nope.m", _extract_mathematica_path_calls, live)
        assert result.passed is False
        assert "not found" in result.detail

    @pytest.mark.parametrize("relpath,extractor", list(_PATH_LITERAL_CONSUMERS.items()))
    def test_known_consumers_pass_cleanly(self, relpath, extractor):
        """AQOE.m (K-60) and aqoe_labview_bridge.py (K-63) were both fixed
        this session -- must pass, proving this probe would have caught
        both bugs before they shipped."""
        live = _load_live_openapi_paths()
        result = _probe_path_literals(relpath, extractor, live)
        assert result.passed is True, result.detail


class TestRunSentinel:
    def test_all_probes_pass_on_current_codebase(self):
        report = run_sentinel()
        failures = [p for p in report.probes if not p.passed]
        assert not failures, [(p.name, p.detail) for p in failures]
        assert report.all_passed is True
        assert report.n_tested == report.n_passed
        assert report.n_tested >= 6  # 1 openapi probe + 11 wrappers + 2 path-literal consumers
