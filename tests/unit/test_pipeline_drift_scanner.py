# -*- coding: utf-8 -*-
"""
Tests for core/pipeline_drift_scanner.py -- the client-facing
generalization of core/integration_contract_sentinel.py's field-usage
drift probe (K-55/K-56/K-59/K-65's bug class, now scannable against
arbitrary client pipeline source, not just our own known aqoe-*
wrappers).

Regression discipline matches the internal sentinel: a deliberately
broken fixture must be caught, and real already-fixed client-shaped
source must pass cleanly.
"""
import os

import pytest

os.environ.setdefault("TEST_MODE", "true")
os.environ.setdefault("PYTHONIOENCODING", "utf-8")

from core.pipeline_drift_scanner import (
    InvalidVariableName,
    scan_pipeline_source,
)


class TestScanPipelineSource:
    def test_catches_unknown_field(self):
        src = 'score = hit.get("score", 0.0)\n'
        result = scan_pipeline_source(src, ["hit"])
        assert [f.field_name for f in result.unknown_fields] == ["score"]
        assert result.matched_fields == []

    def test_real_field_passes_clean(self):
        src = 'score = hit.get("candidate_score", 0.0)\n'
        result = scan_pipeline_source(src, ["hit"])
        assert result.unknown_fields == []
        assert result.matched_fields == ["candidate_score"]

    def test_not_a_drift_field_treated_as_matched(self):
        """rank/name/etc. are legitimate client-synthesized defaults, not
        real API fields -- same allowlist the internal sentinel uses,
        reused here rather than duplicated with different judgment calls."""
        src = 'r = hit.get("rank", 1)\n'
        result = scan_pipeline_source(src, ["hit"])
        assert result.unknown_fields == []
        assert "rank" in result.matched_fields

    def test_custom_variable_name(self):
        """A client whose code names the response object something other
        than hit/item/h must specify it -- narrow by design, same
        false-positive-avoidance trade-off as the internal sentinel."""
        src = 'x = compound.get("score", 0.0)\n'
        # Default names (hit/item/h) don't match "compound" at all.
        result_default = scan_pipeline_source(src, ["hit", "item", "h"])
        assert result_default.field_lookups_found == []

        result_custom = scan_pipeline_source(src, ["compound"])
        assert [f.field_name for f in result_custom.unknown_fields] == ["score"]

    def test_ignores_unrelated_get_calls(self):
        src = 'url = config.get("base_url")\nname = row.get("NAME")\n'
        result = scan_pipeline_source(src, ["hit", "item", "h"])
        assert result.field_lookups_found == []

    def test_multiple_variable_names_all_scanned(self):
        src = 'a = hit.get("score")\nb = item.get("id")\nc = h.get("smiles")\n'
        result = scan_pipeline_source(src, ["hit", "item", "h"])
        assert set(result.field_lookups_found) == {"score", "id", "smiles"}
        assert "id" in result.matched_fields  # real ScreenHit field
        assert "smiles" in result.matched_fields  # real ScreenHit field
        assert "score" in [f.field_name for f in result.unknown_fields]

    def test_empty_variable_names_raises(self):
        with pytest.raises(InvalidVariableName):
            scan_pipeline_source("x = hit.get('a')", [])

    def test_too_many_variable_names_raises(self):
        with pytest.raises(InvalidVariableName):
            scan_pipeline_source("x = 1", [f"v{i}" for i in range(11)])

    def test_invalid_identifier_rejected(self):
        """Variable names are spliced directly into a regex -- must reject
        anything that isn't a plain identifier to avoid regex injection
        (e.g. a client passing ".*" or unbalanced parens)."""
        with pytest.raises(InvalidVariableName):
            scan_pipeline_source("x = 1", ["hit)(evil"])

    def test_real_already_fixed_knime_source_scans_clean(self):
        """Live regression anchor: our own already-fixed
        aqoe-knime/knime_extension.py (K-59-era, confirmed clean by the
        internal sentinel) must also scan clean through this generalized
        scanner using its actual variable name."""
        from pathlib import Path
        knime_path = Path(__file__).parent.parent.parent / "aqoe-knime" / "knime_extension.py"
        if not knime_path.is_file():
            pytest.skip("aqoe-knime/knime_extension.py not present in this checkout")
        source = knime_path.read_text(encoding="utf-8")
        result = scan_pipeline_source(source, ["hit", "item", "h"])
        assert result.unknown_fields == [], \
            f"known-clean source flagged as drifted: {result.unknown_fields}"
