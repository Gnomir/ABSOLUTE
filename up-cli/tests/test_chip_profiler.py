"""
Chip Profiler test suite
Tests: IDCODE mapping, simulation probe, profile loading, chip list
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import pytest
from chip_profiler import probe_chip, identify_from_idcode, list_supported_chips
from chip_profiler.profiler import _IDCODE_TABLE, _NAME_ALIASES


class TestIDCodeMapping:

    def test_stm32h743_idcode(self):
        assert identify_from_idcode(0x10016450) == "stm32h743"

    def test_stm32h7b0_idcode(self):
        assert identify_from_idcode(0x10016480) == "stm32h7b0"

    def test_stm32f767_idcode(self):
        assert identify_from_idcode(0x10016452) == "stm32f767"

    def test_stm32f429_idcode(self):
        assert identify_from_idcode(0x10016419) == "stm32f429"

    def test_stm32f103_idcode(self):
        assert identify_from_idcode(0x10016410) == "stm32f103"

    def test_unknown_idcode_returns_none(self):
        assert identify_from_idcode(0xDEAD0000) is None

    def test_idcode_table_non_empty(self):
        assert len(_IDCODE_TABLE) > 5

    def test_name_aliases_coverage(self):
        # All alias values must map to known chip_ids in supported profiles
        supported = set(list_supported_chips())
        for alias, chip_id in _NAME_ALIASES.items():
            assert chip_id in supported, f"Alias {alias!r} → {chip_id!r} not in profiles"


class TestSimulationProbe:

    def test_default_port_returns_stm32h743(self):
        result = probe_chip("SIM", simulation=True)
        assert result.chip_id == "stm32h743"
        assert result.simulated is True

    def test_port_with_chip_name_hint(self):
        result = probe_chip("sim://nrf52840", simulation=True)
        assert result.chip_id == "nrf52840"

    def test_rp2040_hint(self):
        result = probe_chip("sim://rp2040", simulation=True)
        assert result.chip_id == "rp2040"
        assert result.tier == "B"

    def test_result_has_required_fields(self):
        r = probe_chip("SIM", simulation=True)
        assert r.chip_name
        assert r.tier in ("A", "B", "C")
        assert r.sram_kb > 0
        assert isinstance(r.has_fpu, bool)
        assert r.protocol == "simulation"

    def test_stm32h743_tier_a(self):
        r = probe_chip("sim://stm32h743", simulation=True)
        assert r.tier == "A"
        assert r.sram_kb == 1024
        assert r.has_fpu is True

    def test_stm32h7b0_sram(self):
        r = probe_chip("sim://stm32h7b0", simulation=True)
        assert r.sram_kb == 1400

    def test_stm32f103_tier_b(self):
        r = probe_chip("sim://stm32f103", simulation=True)
        assert r.tier == "B"
        assert r.has_fpu is False

    def test_esp32s3_detected(self):
        r = probe_chip("sim://esp32s3", simulation=True)
        assert r.chip_id == "esp32s3"
        assert r.tier == "B"


class TestSupportedChips:

    def test_list_returns_all_tier_a(self):
        chips = list_supported_chips()
        for expected in ["stm32h743", "stm32h7b0", "stm32f767", "stm32f429", "nrf52840", "rp2040"]:
            assert expected in chips, f"{expected} missing from profile list"

    def test_list_includes_tier_b(self):
        chips = list_supported_chips()
        for expected in ["stm32f103", "esp32s3"]:
            assert expected in chips

    def test_list_sorted(self):
        chips = list_supported_chips()
        assert chips == sorted(chips)

    def test_list_non_empty(self):
        assert len(list_supported_chips()) >= 9
