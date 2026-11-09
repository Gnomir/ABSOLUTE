# -*- coding: utf-8 -*-
"""
Tests for AlphaPullScheduler (2026-08-05) -- linear-space sibling of
core/plateau_n_annealing_curriculum.py::AdaptivePullScheduler.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from alpha_pull_scheduler import AlphaPullScheduler  # noqa: E402


class TestAlphaPullScheduler:

    def test_inactive_before_start(self):
        sched = AlphaPullScheduler()
        assert sched.active is False

    def test_start_activates_with_correct_initial_step_size(self):
        sched = AlphaPullScheduler()
        sched.start(from_alpha=1.0, target_alpha=0.85, pre_pull_val_loss=2.0, initial_pull_epochs=2)
        assert sched.active is True
        assert sched.step_size == pytest.approx(0.5)

    def test_normal_pace_reaches_target_in_two_steps_when_no_shock(self):
        sched = AlphaPullScheduler()
        sched.start(from_alpha=1.0, target_alpha=0.5, pre_pull_val_loss=2.0, initial_pull_epochs=2)

        a1 = sched.next_alpha()
        assert a1 == pytest.approx(0.75)  # halfway from 1.0 to 0.5
        assert sched.active is True
        sched.report_val_loss(2.01)  # negligible shock

        a2 = sched.next_alpha()
        assert a2 == pytest.approx(0.5)
        assert sched.active is False

    def test_shock_halves_step_and_extends_the_pull(self):
        sched = AlphaPullScheduler()
        sched.start(from_alpha=1.0, target_alpha=0.0, pre_pull_val_loss=1.78, initial_pull_epochs=2)

        a1 = sched.next_alpha()
        assert a1 == pytest.approx(0.5)
        sched.report_val_loss(2.54)  # real +42.6% shock (same as N-Annealing's original finding)
        assert sched.step_size == pytest.approx(0.25)
        assert sched.slowdowns_applied == 1

        a2 = sched.next_alpha()
        assert a2 == pytest.approx(0.25)  # NOT 0.0 -- pull genuinely extended
        assert sched.active is True

    def test_max_epochs_in_pull_forces_completion(self):
        sched = AlphaPullScheduler(max_epochs_in_pull=3, min_step_fraction=1.0 / 100)
        sched.start(from_alpha=1.0, target_alpha=0.0, pre_pull_val_loss=1.0, initial_pull_epochs=2)
        sched.next_alpha()
        sched.report_val_loss(2.0)  # shock every epoch -> would stall
        sched.next_alpha()
        sched.report_val_loss(2.0)
        a3 = sched.next_alpha()
        assert a3 == pytest.approx(0.0)  # forced to target
        assert sched.active is False

    def test_supports_increasing_direction_too(self):
        """Unlike theta (which only ever grows with n_qubits), alpha can
        move in either direction -- verify the interpolation works for
        target > start, not just target < start."""
        sched = AlphaPullScheduler()
        sched.start(from_alpha=0.5, target_alpha=1.0, pre_pull_val_loss=2.0, initial_pull_epochs=2)
        a1 = sched.next_alpha()
        assert a1 == pytest.approx(0.75)
        a2 = sched.next_alpha()
        assert a2 == pytest.approx(1.0)
        assert sched.active is False
