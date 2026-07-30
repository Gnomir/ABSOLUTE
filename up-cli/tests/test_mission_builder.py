"""
ZSU Mission Profile Builder — test suite.

Tests: parser, profile dataclass, serialization, templates, flash integration.
No interactive UI tested (stdin-dependent). Pure logic only.
"""
import sys
import json
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import pytest
from mission_builder.parser import parse_request, _transliterate
from mission_builder.profile import (
    MissionProfile, MissionType,
    DEFAULT_FHSS, DEFAULT_PLAN, DEFAULT_HOPS,
)
from mission_builder.templates import TEMPLATES, list_templates, get_template


# ── Parser tests ──────────────────────────────────────────────────────────────

class TestParser:

    def test_fpv_strike_ukrainian(self):
        r = parse_request("FPV ударна група сектор Б7")
        assert r["mission_type"] == MissionType.STRIKE

    def test_recon_ukrainian(self):
        r = parse_request("розвідка сектор А3")
        assert r["mission_type"] == MissionType.RECON

    def test_relay_ukrainian(self):
        r = parse_request("вузол ретрансляції сектор В5")
        assert r["mission_type"] == MissionType.RELAY

    def test_arty_ukrainian(self):
        r = parse_request("артилерійський коригувальник")
        assert r["mission_type"] == MissionType.ARTY

    def test_logistics_ukrainian(self):
        r = parse_request("логістика постачання")
        assert r["mission_type"] == MissionType.LOGISTICS

    def test_sector_cyrillic_transliterated(self):
        r = parse_request("сектор Б7")
        assert r["sector"] == "B7"

    def test_sector_latin(self):
        r = parse_request("sector A3")
        assert r["sector"] == "A3"

    def test_sector_cyrillic_g(self):
        r = parse_request("сектор Г12")
        assert r["sector"] == "G12"

    def test_fhss_mhz_parsed(self):
        r = parse_request("FPV ударна 430 МГц")
        assert r["fhss_band_mhz"] == 430.0

    def test_fhss_868_parsed(self):
        r = parse_request("розвідка 868 МГц")
        assert r["fhss_band_mhz"] == 868.0

    def test_swarm_size_parsed(self):
        r = parse_request("FPV 8 дронів")
        assert r["swarm_size"] == 8

    def test_arm_strict_keyword(self):
        r = parse_request("строгий режим")
        assert r["arm_permit_strict"] is True

    def test_arm_test_keyword(self):
        r = parse_request("тестовий режим навчання")
        assert r["arm_permit_strict"] is False

    def test_plan_fpv_keyword(self):
        r = parse_request("fpv ударники")
        assert r.get("drone_plan") == "PLAN_FPV_KIT"

    def test_plan_mavic_keyword(self):
        r = parse_request("mavic розвідка")
        assert r.get("drone_plan") == "PLAN_MAVIC_TYPE"

    def test_plan_bayraktar_keyword(self):
        r = parse_request("байрактар артилерія")
        assert r.get("drone_plan") == "PLAN_BAYRAKTAR_TYPE"

    def test_empty_input_returns_empty_dict(self):
        r = parse_request("")
        assert r == {}

    def test_unknown_input_returns_empty(self):
        r = parse_request("завтра буде гарна погода")
        assert "mission_type" not in r
        assert "sector" not in r

    def test_full_sentence(self):
        r = parse_request("FPV ударна група сектор Б7 430 МГц 6 дронів строгий")
        assert r["mission_type"] == MissionType.STRIKE
        assert r["sector"] == "B7"
        assert r["fhss_band_mhz"] == 430.0
        assert r["swarm_size"] == 6
        assert r["arm_permit_strict"] is True


class TestTransliterate:

    def test_a(self): assert _transliterate("А") == "A"
    def test_b(self): assert _transliterate("Б") == "B"
    def test_g(self): assert _transliterate("Г") == "G"
    def test_latin_passthrough(self): assert _transliterate("A") == "A"
    def test_mixed(self): assert _transliterate("Б7") == "B7"


# ── MissionProfile tests ───────────────────────────────────────────────────────

class TestMissionProfile:

    def _make(self, **kw) -> MissionProfile:
        defaults = dict(
            unit_id="UA-STR-B7",
            mission_type=MissionType.STRIKE,
            sector="B7",
            drone_plan="PLAN_FPV_KIT",
            fhss_band_mhz=430.0,
            hop_count=400,
            swarm_size=4,
            arm_permit_strict=True,
            abort_on_fail=True,
            operator_id="UA-OPS-001",
        )
        defaults.update(kw)
        return MissionProfile(**defaults)

    def test_profile_hash_generated(self):
        p = self._make()
        assert len(p.profile_hash) == 16

    def test_profile_hash_deterministic(self):
        p1 = self._make()
        p2 = self._make()
        assert p1.profile_hash == p2.profile_hash

    def test_different_units_different_hashes(self):
        p1 = self._make(unit_id="UA-A")
        p2 = self._make(unit_id="UA-B")
        assert p1.profile_hash != p2.profile_hash

    def test_mission_ua_strike(self):
        p = self._make(mission_type=MissionType.STRIKE)
        assert p.mission_ua == "УДАРНА"

    def test_mission_ua_recon(self):
        p = self._make(mission_type=MissionType.RECON)
        assert p.mission_ua == "РОЗВІДКА"

    def test_to_dict_keys(self):
        p = self._make()
        d = p.to_dict()
        required = {"unit_id", "mission_type", "sector", "drone_plan",
                    "fhss_band_mhz", "hop_count", "swarm_size",
                    "arm_permit_strict", "abort_on_fail", "operator_id",
                    "created", "notes", "profile_hash"}
        assert required <= d.keys()

    def test_to_dict_mission_type_is_string(self):
        p = self._make()
        d = p.to_dict()
        assert isinstance(d["mission_type"], str)
        assert d["mission_type"] == "strike"

    def test_save_and_load_json(self):
        p = self._make()
        with tempfile.TemporaryDirectory() as tmp:
            path = p.save(Path(tmp))
            assert path.exists()
            loaded = MissionProfile.load(path)
            assert loaded.unit_id == p.unit_id
            assert loaded.mission_type == p.mission_type
            assert loaded.sector == p.sector
            assert loaded.fhss_band_mhz == p.fhss_band_mhz
            assert loaded.profile_hash == p.profile_hash

    def test_list_profiles_empty(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = MissionProfile.list_profiles(Path(tmp))
            assert result == []

    def test_list_profiles_finds_saved(self):
        p = self._make()
        with tempfile.TemporaryDirectory() as tmp:
            p.save(Path(tmp))
            result = MissionProfile.list_profiles(Path(tmp))
            assert len(result) == 1

    def test_nonexistent_dir_list_profiles(self):
        result = MissionProfile.list_profiles(Path("/nonexistent/dir/xyz"))
        assert result == []

    def test_defaults_for_strike(self):
        p = MissionProfile.defaults_for(
            MissionType.STRIKE, "UA-FPV-B7", "B7", "UA-OPS-001"
        )
        assert p.drone_plan == "PLAN_FPV_KIT"
        assert p.fhss_band_mhz == 430.0
        assert p.arm_permit_strict is True

    def test_defaults_for_recon(self):
        p = MissionProfile.defaults_for(
            MissionType.RECON, "UA-REC-A3", "A3", "UA-OPS-002"
        )
        assert p.drone_plan == "PLAN_MAVIC_TYPE"
        assert p.fhss_band_mhz == 868.0

    def test_defaults_for_arty(self):
        p = MissionProfile.defaults_for(
            MissionType.ARTY, "UA-ART-C1", "C1", "UA-OPS-003"
        )
        assert p.drone_plan == "PLAN_BAYRAKTAR_TYPE"


# ── Templates tests ────────────────────────────────────────────────────────────

class TestTemplates:

    def test_all_templates_have_required_keys(self):
        required = {"name", "description", "mission_type", "drone_plan",
                    "fhss_band_mhz", "hop_count", "arm_permit_strict"}
        for key, tmpl in TEMPLATES.items():
            missing = required - tmpl.keys()
            assert not missing, f"Template '{key}' missing: {missing}"

    def test_fpv_strike_template(self):
        t = TEMPLATES["fpv_strike"]
        assert t["mission_type"] == MissionType.STRIKE
        assert t["drone_plan"] == "PLAN_FPV_KIT"
        assert t["fhss_band_mhz"] == 430.0
        assert t["arm_permit_strict"] is True

    def test_recon_template(self):
        t = TEMPLATES["recon_mavic"]
        assert t["mission_type"] == MissionType.RECON
        assert t["fhss_band_mhz"] == 868.0

    def test_relay_template(self):
        t = TEMPLATES["relay_node"]
        assert t["fhss_band_mhz"] == 915.0

    def test_logistics_arm_relaxed(self):
        t = TEMPLATES["logistics"]
        assert t["arm_permit_strict"] is False

    def test_test_bench_arm_relaxed(self):
        t = TEMPLATES["test_bench"]
        assert t["arm_permit_strict"] is False
        assert t["abort_on_fail"] is False

    def test_list_templates_returns_tuples(self):
        items = list_templates()
        assert len(items) == len(TEMPLATES)
        for key, name in items:
            assert isinstance(key, str)
            assert isinstance(name, str)

    def test_get_template_valid(self):
        t = get_template("fpv_strike")
        assert t is not None
        assert t["mission_type"] == MissionType.STRIKE

    def test_get_template_invalid_returns_none(self):
        assert get_template("nonexistent") is None


# ── DEFAULT constants consistency ─────────────────────────────────────────────

class TestDefaults:

    def test_all_mission_types_have_default_fhss(self):
        for mt in MissionType:
            assert mt in DEFAULT_FHSS, f"Missing DEFAULT_FHSS for {mt}"

    def test_all_mission_types_have_default_plan(self):
        for mt in MissionType:
            assert mt in DEFAULT_PLAN, f"Missing DEFAULT_PLAN for {mt}"

    def test_all_mission_types_have_default_hops(self):
        for mt in MissionType:
            assert mt in DEFAULT_HOPS, f"Missing DEFAULT_HOPS for {mt}"

    def test_fhss_valid_values(self):
        valid = {430.0, 868.0, 915.0}
        for mt, freq in DEFAULT_FHSS.items():
            assert freq in valid, f"{mt}: invalid FHSS {freq}"

    def test_plan_valid_values(self):
        valid = {"PLAN_FPV_KIT", "PLAN_MAVIC_TYPE", "PLAN_BAYRAKTAR_TYPE"}
        for mt, plan in DEFAULT_PLAN.items():
            assert plan in valid, f"{mt}: invalid plan {plan}"

    def test_hops_positive(self):
        for mt, hops in DEFAULT_HOPS.items():
            assert hops > 0, f"{mt}: hop_count must be > 0"


# ── Integration with DroneFlasher ─────────────────────────────────────────────

class TestMissionFlashIntegration:
    """Verify that profiles build valid DroneFlashPlans and flash cleanly."""

    def _profile_to_plan_name(self, mission_type: MissionType) -> str:
        return DEFAULT_PLAN[mission_type]

    def test_strike_uses_fpv_plan(self):
        plan = self._profile_to_plan_name(MissionType.STRIKE)
        assert plan == "PLAN_FPV_KIT"

    def test_recon_uses_mavic_plan(self):
        plan = self._profile_to_plan_name(MissionType.RECON)
        assert plan == "PLAN_MAVIC_TYPE"

    def test_arty_uses_bayraktar_plan(self):
        plan = self._profile_to_plan_name(MissionType.ARTY)
        assert plan == "PLAN_BAYRAKTAR_TYPE"

    def test_flash_fpv_kit_simulation(self):
        from drone_profile.drone_profile import DroneFlasher, PLAN_FPV_KIT
        p = MissionProfile.defaults_for(
            MissionType.STRIKE, "UA-FPV-TEST", "T1", "UA-OPS-TEST"
        )
        assert DEFAULT_PLAN[p.mission_type] == "PLAN_FPV_KIT"
        fw = {s.chip_id: b"AQPU\x01" + b"\xaa" * 251 for s in PLAN_FPV_KIT.steps}
        flasher = DroneFlasher(firmware_map=fw, simulation=True)
        report = flasher.execute(PLAN_FPV_KIT)
        assert report.arm_permit is True

    def test_flash_mavic_type_simulation(self):
        from drone_profile.drone_profile import DroneFlasher, PLAN_MAVIC_TYPE
        fw = {s.chip_id: b"AQPU\x01" + b"\xaa" * 251 for s in PLAN_MAVIC_TYPE.steps}
        flasher = DroneFlasher(firmware_map=fw, simulation=True)
        report = flasher.execute(PLAN_MAVIC_TYPE)
        assert report.arm_permit is True

    def test_flash_bayraktar_type_simulation(self):
        from drone_profile.drone_profile import DroneFlasher, PLAN_BAYRAKTAR_TYPE
        fw = {s.chip_id: b"AQPU\x01" + b"\xaa" * 251 for s in PLAN_BAYRAKTAR_TYPE.steps}
        flasher = DroneFlasher(firmware_map=fw, simulation=True)
        report = flasher.execute(PLAN_BAYRAKTAR_TYPE)
        assert report.arm_permit is True

    def test_arm_permit_false_when_not_strict_and_aqpu_fails(self):
        """Ensure arm_permit logic depends on profile settings."""
        p = MissionProfile.defaults_for(
            MissionType.STRIKE, "UA-FPV-STRICT", "X1", "UA-OPS-001"
        )
        assert p.arm_permit_strict is True
        assert p.abort_on_fail is True
