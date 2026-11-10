# -*- coding: utf-8 -*-
"""ISS-052: measurement conditions must be read from the machine, not printed.

`benchmark_precognition_timing.py` and the session's claim script used to
print "AC, Windows 'Best performance', pinned CPU 2" unconditionally. On
10.11.2026 that line appeared while the host was on the Balanced power
mode, so a figure entered the record with conditions that were never true.
The same confusion ran the other way minutes later: `powercfg
/getactivescheme` reports "Balanced" even when the Windows 11 "Best
performance" *overlay* is active, which made a correctly configured
machine look misconfigured.

These tests pin the reader's contract and keep the hardcoded-conditions
pattern from coming back into the benchmarks.
"""
import re
from pathlib import Path

import pytest

from scripts.measurement_conditions import (
    _OVERLAYS,
    describe,
    is_reference_setup,
    snapshot,
)

REPO = Path(__file__).resolve().parents[2]


class TestReaderContract:
    def test_snapshot_has_every_condition_rules_p6_requires(self):
        s = snapshot()
        for key in ("power_source", "power_mode", "cpu_affinity", "platform", "python"):
            assert s.get(key), f"{key} missing -- a figure without it is unlabelled"

    def test_power_source_is_classified_not_guessed(self):
        assert snapshot()["power_source"].startswith(("AC", "battery", "unknown"))

    def test_describe_is_one_pasteable_line(self):
        line = describe()
        assert "\n" not in line
        assert line.startswith("conditions: ")

    def test_describe_carries_extra_context(self):
        assert "batch 10k" in describe("batch 10k")

    def test_reference_setup_requires_both_ac_and_best_performance(self, monkeypatch):
        import scripts.measurement_conditions as mc

        monkeypatch.setattr(mc, "_power_source", lambda: "battery (50%)")
        monkeypatch.setattr(mc, "_power_mode", lambda: "Best performance")
        assert mc.is_reference_setup() is False, "battery is never the reference setup"

        monkeypatch.setattr(mc, "_power_source", lambda: "AC")
        monkeypatch.setattr(mc, "_power_mode", lambda: "Best power efficiency")
        assert mc.is_reference_setup() is False, "power saving is not the reference setup"

        monkeypatch.setattr(mc, "_power_mode", lambda: "Best performance")
        assert mc.is_reference_setup() is True

    def test_known_overlay_guids_are_mapped(self):
        """The Windows 11 overlay is the thing that actually changes speed."""
        assert _OVERLAYS["ded574b5-45a0-4f42-8737-46345c09c238"] == "Best performance"
        assert "efficiency" in _OVERLAYS["961cc777-2547-4f9d-8174-7d86181b8a7a"]

    def test_is_reference_setup_runs_on_this_machine(self):
        assert isinstance(is_reference_setup(), bool)


class TestBenchmarksDoNotAssertTheirConditions:
    """The mechanism, not the two files that were caught (RULES.md П1)."""

    # A hardcoded power-mode/power-source claim in a benchmark's own output.
    HARDCODED = re.compile(
        r"""print\s*\(\s*f?["'][^"']*(Best performance|AC power|AC,\s*Windows|pinned\s+CPU)""",
        re.IGNORECASE)

    @pytest.mark.parametrize("rel", [
        p.relative_to(REPO).as_posix()
        for p in sorted(REPO.glob("benchmark_*.py"))
    ] or ["benchmark_precognition_timing.py"])
    def test_no_printed_condition_claims(self, rel):
        path = REPO / rel
        if not path.is_file():
            pytest.skip(f"{rel} absent")
        offenders = [
            line.strip()[:120]
            for line in path.read_text(encoding="utf-8", errors="replace").splitlines()
            if self.HARDCODED.search(line)
        ]
        assert not offenders, (
            f"{rel} prints its measurement conditions as a fixed string. Use "
            f"scripts.measurement_conditions.describe() so the line states what "
            f"the machine was actually doing (ISS-052).\n" + "\n".join(offenders))

    def test_precognition_benchmark_reports_read_conditions(self):
        text = (REPO / "benchmark_precognition_timing.py").read_text(
            encoding="utf-8", errors="replace")
        assert "measurement_conditions" in text, (
            "the benchmark must print machine-read conditions (ISS-052)")
