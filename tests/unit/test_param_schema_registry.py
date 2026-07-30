# -*- coding: utf-8 -*-
"""
Tests for Parameter Schema Registry (Session 52).

Coverage:
  - Registry structural integrity (required fields, valid data types, tier values)
  - Per-module completeness (all expected modules present, min counts)
  - Bound consistency (min_value <= default_value <= max_value)
  - Fixed-parameter rules (is_fixed params use enterprise+ tier)
  - param_key uniqueness and naming convention
  - SCHEMA_BY_KEY / SCHEMA_BY_MODULE lookup correctness
  - get_schema() / get_module_schema() / get_configurable_for_tier()
  - Schema loader helpers (_to_json, seed count)
"""

import json
import pytest

from api.db.param_schema_registry import (
    ALL_SCHEMAS,
    SCHEMA_BY_KEY,
    SCHEMA_BY_MODULE,
    PHARMA_SCHEMA,
    LOGISTICS_SCHEMA,
    FINANCE_SCHEMA,
    DEFENSE_SCHEMA,
    GOVERNMENT_SCHEMA,
    CHEMISTRY_SCHEMA,
    UIT_SCHEMA,
    get_schema,
    get_module_schema,
    get_configurable_for_tier,
)

# ─────────────────────────────────────────────────────────────────
# Constants used across tests
# ─────────────────────────────────────────────────────────────────

VALID_DATA_TYPES = {"float", "int", "bool", "str"}
VALID_CATEGORIES = {"threshold", "scoring_weight", "algorithm_param", "physical_constant"}
VALID_TIERS = {"free", "starter", "professional", "enterprise", "unlimited"}
TIER_ORDER = ["free", "starter", "professional", "enterprise", "unlimited"]

REQUIRED_FIELDS = {
    "module", "param_key", "param_name", "description",
    "data_type", "default_value", "category", "is_fixed", "min_tier",
}

EXPECTED_MODULES = {
    "pharma", "logistics", "finance", "defense", "government", "chemistry", "uit"
}

MIN_COUNTS = {
    "pharma": 20,
    "logistics": 12,
    "finance": 12,
    "defense": 12,
    "government": 8,
    "chemistry": 3,
    "uit": 8,
}


# ─────────────────────────────────────────────────────────────────
# 1. ALL_SCHEMAS sanity
# ─────────────────────────────────────────────────────────────────

class TestAllSchemasSanity:
    def test_all_schemas_not_empty(self):
        assert len(ALL_SCHEMAS) > 0

    def test_total_count_reasonable(self):
        # Registry should have at least 80 configurable parameters
        assert len(ALL_SCHEMAS) >= 80

    def test_sum_of_module_schemas_equals_all(self):
        total = (
            len(PHARMA_SCHEMA)
            + len(LOGISTICS_SCHEMA)
            + len(FINANCE_SCHEMA)
            + len(DEFENSE_SCHEMA)
            + len(GOVERNMENT_SCHEMA)
            + len(CHEMISTRY_SCHEMA)
            + len(UIT_SCHEMA)
        )
        assert total == len(ALL_SCHEMAS)

    def test_all_expected_modules_present(self):
        modules_in_registry = {s["module"] for s in ALL_SCHEMAS}
        assert EXPECTED_MODULES <= modules_in_registry


# ─────────────────────────────────────────────────────────────────
# 2. Required field presence
# ─────────────────────────────────────────────────────────────────

class TestRequiredFields:
    @pytest.mark.parametrize("entry", ALL_SCHEMAS)
    def test_required_fields_present(self, entry):
        missing = REQUIRED_FIELDS - entry.keys()
        assert not missing, (
            f"param_key={entry.get('param_key')} missing fields: {missing}"
        )

    @pytest.mark.parametrize("entry", ALL_SCHEMAS)
    def test_module_not_empty(self, entry):
        assert entry["module"] and isinstance(entry["module"], str)

    @pytest.mark.parametrize("entry", ALL_SCHEMAS)
    def test_param_key_not_empty(self, entry):
        assert entry["param_key"] and isinstance(entry["param_key"], str)

    @pytest.mark.parametrize("entry", ALL_SCHEMAS)
    def test_description_not_empty(self, entry):
        assert entry["description"] and isinstance(entry["description"], str)


# ─────────────────────────────────────────────────────────────────
# 3. Data type & category validation
# ─────────────────────────────────────────────────────────────────

class TestDataTypesAndCategories:
    @pytest.mark.parametrize("entry", ALL_SCHEMAS)
    def test_data_type_is_valid(self, entry):
        assert entry["data_type"] in VALID_DATA_TYPES, (
            f"{entry['param_key']}: invalid data_type={entry['data_type']!r}"
        )

    @pytest.mark.parametrize("entry", ALL_SCHEMAS)
    def test_category_is_valid(self, entry):
        assert entry["category"] in VALID_CATEGORIES, (
            f"{entry['param_key']}: invalid category={entry['category']!r}"
        )

    @pytest.mark.parametrize("entry", ALL_SCHEMAS)
    def test_min_tier_is_valid(self, entry):
        assert entry["min_tier"] in VALID_TIERS, (
            f"{entry['param_key']}: invalid min_tier={entry['min_tier']!r}"
        )

    @pytest.mark.parametrize("entry", ALL_SCHEMAS)
    def test_is_fixed_is_bool(self, entry):
        assert isinstance(entry["is_fixed"], bool), (
            f"{entry['param_key']}: is_fixed must be bool"
        )


# ─────────────────────────────────────────────────────────────────
# 4. Bound consistency
# ─────────────────────────────────────────────────────────────────

class TestBoundConsistency:
    @pytest.mark.parametrize("entry", [
        e for e in ALL_SCHEMAS
        if e["min_value"] is not None and e["data_type"] in ("float", "int")
    ])
    def test_default_gte_min(self, entry):
        assert entry["default_value"] >= entry["min_value"], (
            f"{entry['param_key']}: default={entry['default_value']} < "
            f"min={entry['min_value']}"
        )

    @pytest.mark.parametrize("entry", [
        e for e in ALL_SCHEMAS
        if e["max_value"] is not None and e["data_type"] in ("float", "int")
    ])
    def test_default_lte_max(self, entry):
        assert entry["default_value"] <= entry["max_value"], (
            f"{entry['param_key']}: default={entry['default_value']} > "
            f"max={entry['max_value']}"
        )

    @pytest.mark.parametrize("entry", [
        e for e in ALL_SCHEMAS
        if e["min_value"] is not None and e["max_value"] is not None
        and e["data_type"] in ("float", "int")
    ])
    def test_min_lte_max(self, entry):
        assert entry["min_value"] <= entry["max_value"], (
            f"{entry['param_key']}: min={entry['min_value']} > max={entry['max_value']}"
        )

    @pytest.mark.parametrize("entry", [
        e for e in ALL_SCHEMAS
        if e.get("allowed_values") is not None
    ])
    def test_default_in_allowed_values(self, entry):
        assert entry["default_value"] in entry["allowed_values"], (
            f"{entry['param_key']}: default={entry['default_value']!r} "
            f"not in allowed_values={entry['allowed_values']!r}"
        )


# ─────────────────────────────────────────────────────────────────
# 5. Param key uniqueness and naming convention
# ─────────────────────────────────────────────────────────────────

class TestParamKeyUniqueness:
    def test_all_param_keys_unique(self):
        keys = [s["param_key"] for s in ALL_SCHEMAS]
        assert len(keys) == len(set(keys)), (
            "Duplicate param_keys found: "
            + str([k for k in keys if keys.count(k) > 1])
        )

    @pytest.mark.parametrize("entry", ALL_SCHEMAS)
    def test_param_key_starts_with_module(self, entry):
        assert entry["param_key"].startswith(entry["module"] + "."), (
            f"param_key={entry['param_key']!r} must start with module={entry['module']!r}"
        )

    @pytest.mark.parametrize("entry", ALL_SCHEMAS)
    def test_param_key_no_spaces(self, entry):
        assert " " not in entry["param_key"], (
            f"param_key={entry['param_key']!r} contains spaces"
        )

    @pytest.mark.parametrize("entry", ALL_SCHEMAS)
    def test_param_key_lowercase(self, entry):
        assert entry["param_key"] == entry["param_key"].lower(), (
            f"param_key={entry['param_key']!r} must be lowercase"
        )


# ─────────────────────────────────────────────────────────────────
# 6. Fixed parameters must use enterprise+ tier
# ─────────────────────────────────────────────────────────────────

class TestFixedParameterRules:
    def test_fixed_params_use_enterprise_or_higher(self):
        allowed = {"enterprise", "unlimited"}
        violators = [
            s["param_key"] for s in ALL_SCHEMAS
            if s["is_fixed"] and s["min_tier"] not in allowed
        ]
        assert not violators, (
            f"is_fixed=True params must have min_tier=enterprise or unlimited: {violators}"
        )

    def test_fixed_params_exist(self):
        # Registry must have at least some physical constants
        fixed = [s for s in ALL_SCHEMAS if s["is_fixed"]]
        assert len(fixed) >= 3, "Expected at least 3 fixed (physical constant) entries"

    @pytest.mark.parametrize("entry", [s for s in ALL_SCHEMAS if s["is_fixed"]])
    def test_fixed_params_have_scientific_ref(self, entry):
        assert entry.get("scientific_ref"), (
            f"{entry['param_key']}: is_fixed=True must have scientific_ref"
        )


# ─────────────────────────────────────────────────────────────────
# 7. Per-module minimum counts
# ─────────────────────────────────────────────────────────────────

class TestPerModuleCounts:
    @pytest.mark.parametrize("module,min_count", MIN_COUNTS.items())
    def test_module_has_enough_params(self, module, min_count):
        count = len(SCHEMA_BY_MODULE.get(module, []))
        assert count >= min_count, (
            f"Module {module!r}: expected >= {min_count} params, got {count}"
        )


# ─────────────────────────────────────────────────────────────────
# 8. SCHEMA_BY_KEY / SCHEMA_BY_MODULE indices
# ─────────────────────────────────────────────────────────────────

class TestLookupIndices:
    def test_schema_by_key_count_matches_all(self):
        assert len(SCHEMA_BY_KEY) == len(ALL_SCHEMAS)

    def test_schema_by_key_values_are_dicts(self):
        for key, val in SCHEMA_BY_KEY.items():
            assert isinstance(val, dict), f"SCHEMA_BY_KEY[{key!r}] is not a dict"

    def test_schema_by_module_all_modules_present(self):
        for module in EXPECTED_MODULES:
            assert module in SCHEMA_BY_MODULE, f"{module!r} missing from SCHEMA_BY_MODULE"

    def test_schema_by_module_values_are_lists(self):
        for module, entries in SCHEMA_BY_MODULE.items():
            assert isinstance(entries, list)
            assert all(isinstance(e, dict) for e in entries)

    def test_schema_by_module_total_count(self):
        total = sum(len(v) for v in SCHEMA_BY_MODULE.values())
        assert total == len(ALL_SCHEMAS)


# ─────────────────────────────────────────────────────────────────
# 9. get_schema() helper
# ─────────────────────────────────────────────────────────────────

class TestGetSchema:
    def test_get_schema_known_key(self):
        # pharma binding threshold is a known stable entry
        key = "pharma.screen.default_binding_threshold_kcal_mol"
        entry = get_schema(key)
        assert entry["param_key"] == key
        assert entry["module"] == "pharma"
        assert entry["data_type"] == "float"

    def test_get_schema_returns_dict(self):
        first_key = ALL_SCHEMAS[0]["param_key"]
        assert isinstance(get_schema(first_key), dict)

    def test_get_schema_unknown_key_raises_keyerror(self):
        with pytest.raises(KeyError):
            get_schema("nonexistent.module.unknown_param")

    def test_get_schema_all_keys_resolvable(self):
        for entry in ALL_SCHEMAS:
            result = get_schema(entry["param_key"])
            assert result is entry


# ─────────────────────────────────────────────────────────────────
# 10. get_module_schema() helper
# ─────────────────────────────────────────────────────────────────

class TestGetModuleSchema:
    def test_known_module_returns_non_empty(self):
        result = get_module_schema("pharma")
        assert len(result) >= 20

    def test_unknown_module_returns_empty_list(self):
        assert get_module_schema("nonexistent_module") == []

    def test_all_entries_match_module(self):
        for module in EXPECTED_MODULES:
            entries = get_module_schema(module)
            for e in entries:
                assert e["module"] == module

    @pytest.mark.parametrize("module", list(EXPECTED_MODULES))
    def test_each_module_returns_list(self, module):
        result = get_module_schema(module)
        assert isinstance(result, list)
        assert len(result) > 0


# ─────────────────────────────────────────────────────────────────
# 11. get_configurable_for_tier() helper
# ─────────────────────────────────────────────────────────────────

class TestGetConfigurableForTier:
    def test_starter_excludes_fixed(self):
        result = get_configurable_for_tier("starter")
        assert all(not e["is_fixed"] for e in result)

    def test_starter_excludes_professional_params(self):
        result = get_configurable_for_tier("starter")
        for e in result:
            assert TIER_ORDER.index(e["min_tier"]) <= TIER_ORDER.index("starter")

    def test_professional_includes_starter(self):
        starter = get_configurable_for_tier("starter")
        professional = get_configurable_for_tier("professional")
        starter_keys = {e["param_key"] for e in starter}
        prof_keys = {e["param_key"] for e in professional}
        assert starter_keys <= prof_keys, "professional must include all starter params"

    def test_enterprise_includes_professional(self):
        professional = get_configurable_for_tier("professional")
        enterprise = get_configurable_for_tier("enterprise")
        prof_keys = {e["param_key"] for e in professional}
        ent_keys = {e["param_key"] for e in enterprise}
        assert prof_keys <= ent_keys

    def test_unlimited_includes_enterprise(self):
        enterprise = get_configurable_for_tier("enterprise")
        unlimited = get_configurable_for_tier("unlimited")
        ent_keys = {e["param_key"] for e in enterprise}
        unl_keys = {e["param_key"] for e in unlimited}
        assert ent_keys <= unl_keys

    def test_unknown_tier_returns_empty_or_minimal(self):
        result = get_configurable_for_tier("unknown_tier")
        # unknown tier gets index 0 ("free") — only free-tier params returned
        for e in result:
            assert e["min_tier"] == "free"

    def test_unlimited_returns_all_non_fixed(self):
        result = get_configurable_for_tier("unlimited")
        non_fixed = [e for e in ALL_SCHEMAS if not e["is_fixed"]]
        assert len(result) == len(non_fixed)

    def test_starter_has_at_least_some_params(self):
        result = get_configurable_for_tier("starter")
        assert len(result) >= 10


# ─────────────────────────────────────────────────────────────────
# 12. Schema loader helpers
# ─────────────────────────────────────────────────────────────────

class TestSchemaLoaderHelpers:
    def test_to_json_none_returns_none(self):
        from api.db.param_schema_loader import _to_json
        assert _to_json(None) is None

    def test_to_json_float(self):
        from api.db.param_schema_loader import _to_json
        result = _to_json(-7.0)
        assert result == json.dumps(-7.0)

    def test_to_json_int(self):
        from api.db.param_schema_loader import _to_json
        result = _to_json(5)
        assert result == json.dumps(5)

    def test_to_json_list(self):
        from api.db.param_schema_loader import _to_json
        val = [1, 2, 3]
        result = _to_json(val)
        assert json.loads(result) == val

    def test_to_json_bool(self):
        from api.db.param_schema_loader import _to_json
        assert _to_json(True) == "true"
        assert _to_json(False) == "false"

    def test_to_json_dict(self):
        from api.db.param_schema_loader import _to_json
        val = {"key": "value", "num": 42}
        result = _to_json(val)
        assert json.loads(result) == val

    def test_loader_module_importable(self):
        from api.db import param_schema_loader  # noqa: F401
        assert hasattr(param_schema_loader, "seed_parameter_schemas")
        assert hasattr(param_schema_loader, "ensure_schemas_seeded")
        assert hasattr(param_schema_loader, "get_schema_count")

    def test_all_schemas_json_serializable(self):
        """Every default_value must be JSON-serializable (required for JSONB INSERT)."""
        from api.db.param_schema_loader import _to_json
        for entry in ALL_SCHEMAS:
            serialized = _to_json(entry["default_value"])
            assert serialized is not None, (
                f"{entry['param_key']}: default_value not JSON-serializable"
            )
            # Must round-trip correctly
            json.loads(serialized)

    def test_all_min_max_json_serializable(self):
        from api.db.param_schema_loader import _to_json
        for entry in ALL_SCHEMAS:
            for field in ("min_value", "max_value", "allowed_values"):
                val = entry.get(field)
                if val is not None:
                    serialized = _to_json(val)
                    json.loads(serialized)


# ─────────────────────────────────────────────────────────────────
# 13. Specific known parameter values (regression guard)
# ─────────────────────────────────────────────────────────────────

class TestKnownParameterValues:
    def test_pharma_binding_threshold_default(self):
        e = get_schema("pharma.screen.default_binding_threshold_kcal_mol")
        assert e["default_value"] == -7.0
        assert e["unit"] == "kcal/mol"
        assert e["min_tier"] == "starter"

    def test_pharma_lipinski_mw_default(self):
        e = get_schema("pharma.screen.lipinski.max_mw_daltons")
        assert e["default_value"] == 500.0
        assert e["unit"] == "Da"

    def test_pharma_temperature_is_fixed(self):
        e = get_schema("pharma.folding.temperature_kelvin")
        assert e["is_fixed"] is True
        assert e["min_tier"] in ("enterprise", "unlimited")

    def test_finance_mc_simulations_default(self):
        e = get_schema("finance.var.default_simulations")
        assert e["default_value"] == 10000
        assert e["data_type"] == "int"

    def test_finance_confidence_level_default(self):
        e = get_schema("finance.var.default_confidence_level_pct")
        assert e["default_value"] == 99.0   # stored as percentage (99 = 99%)
        assert 90.0 <= e["default_value"] <= 100.0

    def test_defense_sitrep_go_threshold(self):
        e = get_schema("defense.sitrep.go_threshold")
        assert e["default_value"] == 0.75
        assert e["min_tier"] == "starter"

    def test_government_standstill_days(self):
        e = get_schema("government.procurement.standstill_days")
        assert e["default_value"] == 10
        assert e["is_fixed"] is True

    def test_logistics_hos_max_driving_minutes(self):
        e = get_schema("logistics.hos.max_continuous_driving_min")
        assert e["default_value"] == 270
        assert e["min_tier"] == "starter"

    def test_uit_max_iterations_default(self):
        e = get_schema("uit.synthesis.max_iterations")
        assert e["default_value"] == 300
        assert e["data_type"] == "int"

    def test_chemistry_vqe_convergence_default(self):
        e = get_schema("chemistry.vqe.convergence_threshold")
        assert e["default_value"] == 1e-6
        assert e["data_type"] == "float"
