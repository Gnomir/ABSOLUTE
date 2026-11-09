# -*- coding: utf-8 -*-
"""
Tests for core/plateau_n_annealing_curriculum.py.

2026-08-04: covers the partner's own proposed curriculum (quiet epochs ->
breakthrough -> consolidation -> discrete N expansion -> observation ->
repeat), a new, explicitly-experimental idea being tested for the first
time, not an established method. Includes a synthetic reproduction of the
partner's own worked example (loss quietly declining epochs 1-10, a real
breakthrough at epoch 11) to prove the controller's state machine actually
produces the described dynamic, not just that it runs without error --
this caught a real off-by-one bug (quiet_epochs_default fallback firing one
epoch before a natural breakthrough it should have deferred to) while this
file was being written.
"""
import pytest

from core.plateau_n_annealing_curriculum import (
    PlateauTriggeredCurriculum, CurriculumPhase, AdaptivePullScheduler,
)


def _partner_example_losses():
    """Epochs 1-10: quiet steady decline. Epoch 11: real breakthrough (big
    relative jump). Epochs 12-14: small, steady drops (consolidation-shaped).
    Epochs 15-17: still small (no renewed breakthrough -> expects a second
    expansion). Epochs 18-20: a further mild acceleration."""
    return [
        3.0, 2.7, 2.5, 2.35, 2.23, 2.13, 2.05, 1.98, 1.92, 1.87,
        1.20,
        1.15, 1.12, 1.10,
        1.08, 1.06, 1.04,
        1.02, 1.00, 0.98,
    ]


class TestBreakthroughDetection:

    def test_partner_example_detects_breakthrough_at_epoch_11(self):
        curr = PlateauTriggeredCurriculum(initial_n_qubits=4)
        records = [curr.record_epoch(l) for l in _partner_example_losses()]
        breakthrough_epochs = [r.epoch for r in records if r.is_breakthrough]
        assert 11 in breakthrough_epochs
        assert records[10].epoch == 11  # sanity: index 10 is epoch 11

    def test_no_breakthrough_flagged_during_pure_quiet_decline(self):
        """The first 10 epochs of steady, small, monotonically-shrinking
        drops must NOT be flagged as breakthroughs -- otherwise
        'breakthrough' would just mean 'any improving epoch'."""
        curr = PlateauTriggeredCurriculum(initial_n_qubits=4)
        quiet_only = _partner_example_losses()[:10]
        records = [curr.record_epoch(l) for l in quiet_only]
        assert all(not r.is_breakthrough for r in records)

    def test_insufficient_history_never_flags_breakthrough(self):
        """Before the rolling window has enough data (rolling_window=5
        requires 5 prior deltas), breakthrough detection must stay silent
        rather than false-triggering on noise."""
        curr = PlateauTriggeredCurriculum(initial_n_qubits=4, rolling_window=5)
        # Wildly varying losses in the warmup period -- would trigger under
        # a naive "any big drop" rule, but there's no real trend yet.
        wild = [5.0, 1.0, 4.0, 0.5, 3.0, 0.1]
        records = [curr.record_epoch(l) for l in wild]
        assert all(not r.is_breakthrough for r in records)


class TestPhaseTransitions:

    def test_quiet_to_consolidating_on_breakthrough(self):
        curr = PlateauTriggeredCurriculum(initial_n_qubits=4)
        records = [curr.record_epoch(l) for l in _partner_example_losses()[:11]]
        assert records[9].phase_after == CurriculumPhase.QUIET  # epoch 10
        assert records[10].phase_after == CurriculumPhase.CONSOLIDATING  # epoch 11

    def test_consolidation_lasts_exactly_configured_epochs_no_expansion(self):
        curr = PlateauTriggeredCurriculum(initial_n_qubits=4, consolidation_epochs=3)
        records = [curr.record_epoch(l) for l in _partner_example_losses()[:14]]
        # Epochs 12, 13: still consolidating, N unchanged.
        assert records[11].phase_after == CurriculumPhase.CONSOLIDATING
        assert records[11].n_qubits == 4
        assert records[12].phase_after == CurriculumPhase.CONSOLIDATING
        assert records[12].n_qubits == 4
        # Epoch 14: 3rd consolidation epoch complete -> expansion fires.
        assert records[13].expanded_this_epoch is True
        assert records[13].n_qubits == 5
        assert records[13].phase_after == CurriculumPhase.OBSERVING_EXPANSION

    def test_no_renewed_breakthrough_triggers_second_expansion(self):
        curr = PlateauTriggeredCurriculum(initial_n_qubits=4)
        records = [curr.record_epoch(l) for l in _partner_example_losses()[:17]]
        # After the epoch-14 expansion, epochs 15-16 show no breakthrough;
        # epoch 17 completes a 3-epoch observation window with none ->
        # second expansion.
        assert records[16].expanded_this_epoch is True
        assert records[16].n_qubits == 6

    def test_renewed_breakthrough_during_observation_reopens_consolidation(self):
        """If a real breakthrough happens WHILE observing post-expansion
        progress, the curriculum must open a fresh consolidation window
        instead of blindly expanding again on a timer.

        Uses a GEOMETRIC decline (constant relative delta each epoch,
        loss *= 0.95) for the quiet phase, not a linear/constant-absolute
        decline -- a linear absolute decline against a shrinking base
        produces an ACCELERATING relative delta, which the z-score detector
        correctly flags as an outlier on its own (found while writing this
        test: an earlier linear-decline draft broke out of the quiet phase
        one epoch early for exactly this reason). Constant relative delta is
        the realistic 'quiet, steady, non-accelerating' shape."""
        curr = PlateauTriggeredCurriculum(
            initial_n_qubits=4, quiet_epochs_default=5, rolling_window=3,
        )
        losses = [3.0]
        for _ in range(5):
            losses.append(losses[-1] * 0.95)
        losses.append(losses[-1] * 0.5)  # sharp breakthrough-shaped drop
        records = [curr.record_epoch(l) for l in losses]
        assert records[5].expanded_this_epoch is True  # forced at epoch 6
        assert records[5].phase_after == CurriculumPhase.OBSERVING_EXPANSION
        assert records[6].is_breakthrough is True
        assert records[6].phase_after == CurriculumPhase.CONSOLIDATING


class TestForcedExpansionFallback:

    def test_quiet_epochs_default_forces_expansion_without_blocking_natural_breakthrough(self):
        """Regression guard for the off-by-one bug found while writing this
        module: the quiet_epochs_default fallback must not fire ON or BEFORE
        the epoch where a real, natural breakthrough occurs."""
        curr = PlateauTriggeredCurriculum(initial_n_qubits=4, quiet_epochs_default=10)
        records = [curr.record_epoch(l) for l in _partner_example_losses()[:11]]
        epoch_10 = records[9]
        epoch_11 = records[10]
        assert epoch_10.expanded_this_epoch is False, (
            "quiet_epochs_default fallback fired at epoch 10, pre-empting "
            "the natural epoch-11 breakthrough by one epoch"
        )
        assert epoch_11.is_breakthrough is True
        assert epoch_11.phase_after == CurriculumPhase.CONSOLIDATING

    def test_fallback_fires_when_no_breakthrough_ever_occurs(self):
        """Geometric decline (constant relative delta), not linear-absolute
        -- see the class docstring note on test_renewed_breakthrough_during_
        observation_reopens_consolidation for why a linear-absolute sequence
        is the wrong fixture here (it self-accelerates in relative terms and
        eventually looks like a breakthrough on its own)."""
        curr = PlateauTriggeredCurriculum(initial_n_qubits=4, quiet_epochs_default=8)
        geometric_decline = [3.0]
        for _ in range(11):
            geometric_decline.append(geometric_decline[-1] * 0.95)
        records = [curr.record_epoch(l) for l in geometric_decline]
        assert any(r.expanded_this_epoch for r in records)
        assert all(not r.is_breakthrough for r in records)


class TestStateReport:

    def test_state_report_reflects_last_epoch(self):
        curr = PlateauTriggeredCurriculum(initial_n_qubits=4)
        for l in _partner_example_losses():
            curr.record_epoch(l)
        report = curr.state_report()
        assert report["epoch"] == 20
        assert report["n_qubits"] == curr.current_n_qubits
        assert report["any_breakthrough_ever"] is True
        assert report["total_expansions"] == 2

    def test_empty_state_report_before_any_epoch(self):
        curr = PlateauTriggeredCurriculum(initial_n_qubits=4)
        report = curr.state_report()
        assert report["epoch"] == 0
        assert report["val_loss"] is None


class TestAdaptivePullScheduler:
    """
    2026-08-04: added after a real GPU run showed the fixed pull_epochs=2
    soft-pull (see GroverProjectionLayer.pull_theta_toward) was not enough
    once the model had converged deep enough before the first expansion --
    +42.6% val_loss shock on Tesla T4 vs +1.0% for the same mechanism on a
    less-converged CPU run. This scheduler reacts to the actual measured
    shock instead of trying to predict it from a convergence-depth formula.
    """

    def test_inactive_before_start(self):
        sched = AdaptivePullScheduler()
        assert sched.active is False

    def test_start_activates_with_correct_initial_step_size(self):
        sched = AdaptivePullScheduler()
        sched.start(target_n_qubits=2, pre_pull_val_loss=2.0, initial_pull_epochs=2)
        assert sched.active is True
        assert sched.step_size == pytest.approx(0.5)
        assert sched.target_n_qubits == 2

    def test_normal_pace_reaches_blend_one_in_two_steps_when_no_shock(self):
        sched = AdaptivePullScheduler()
        sched.start(target_n_qubits=2, pre_pull_val_loss=2.0, initial_pull_epochs=2)

        b1 = sched.next_blend()
        assert b1 == pytest.approx(0.5)
        assert sched.active is True
        sched.report_val_loss(2.02)  # +1% -- well under 10% shock threshold

        b2 = sched.next_blend()
        assert b2 == pytest.approx(1.0)
        assert sched.active is False

    def test_shock_halves_step_size_and_extends_the_pull(self):
        sched = AdaptivePullScheduler()
        sched.start(target_n_qubits=2, pre_pull_val_loss=1.7834, initial_pull_epochs=2)

        b1 = sched.next_blend()
        assert b1 == pytest.approx(0.5)
        assert sched.active is True
        # Real GPU number: 1.7834 -> 2.5423 is a +42.6% shock
        sched.report_val_loss(2.5423)
        assert sched.step_size == pytest.approx(0.25)
        assert sched.slowdowns_applied == 1

        b2 = sched.next_blend()
        assert b2 == pytest.approx(0.75)  # NOT 1.0 -- pull genuinely extended
        assert sched.active is True

    def test_repeated_shock_keeps_halving_down_to_floor(self):
        sched = AdaptivePullScheduler(min_step_fraction=1.0 / 8)
        sched.start(target_n_qubits=2, pre_pull_val_loss=1.0, initial_pull_epochs=2)
        sched.next_blend()
        sched.report_val_loss(2.0)  # +100% shock -> halve: 0.5 -> 0.25
        sched.next_blend()
        sched.report_val_loss(2.0)  # shock again -> halve: 0.25 -> 0.125 (== floor)
        sched.next_blend()
        sched.report_val_loss(2.0)  # shock again -> would be 0.0625, floored to 0.125
        assert sched.step_size == pytest.approx(1.0 / 8)

    def test_max_epochs_in_pull_forces_completion(self):
        sched = AdaptivePullScheduler(max_epochs_in_pull=3, min_step_fraction=1.0 / 100)
        sched.start(target_n_qubits=2, pre_pull_val_loss=1.0, initial_pull_epochs=2)
        sched.next_blend()
        sched.report_val_loss(2.0)  # shock every epoch -> would stall near-forever
        sched.next_blend()
        sched.report_val_loss(2.0)
        b3 = sched.next_blend()
        # 3rd epoch hits max_epochs_in_pull -> forced to 1.0 regardless of pace
        assert b3 == pytest.approx(1.0)
        assert sched.active is False

    def test_no_pre_pull_val_loss_is_a_safe_noop(self):
        sched = AdaptivePullScheduler()
        # report_val_loss called without start() -- must not raise
        sched.report_val_loss(5.0)
        assert sched.step_size == pytest.approx(0.5)

    def test_state_dict_round_trip_mid_pull(self):
        sched = AdaptivePullScheduler()
        sched.start(target_n_qubits=3, pre_pull_val_loss=2.0, initial_pull_epochs=2)
        sched.next_blend()
        sched.report_val_loss(2.5)  # trigger a slowdown before saving

        restored = AdaptivePullScheduler.from_state_dict(sched.to_state_dict())
        assert restored.active == sched.active
        assert restored.current_blend == pytest.approx(sched.current_blend)
        assert restored.step_size == pytest.approx(sched.step_size)
        assert restored.target_n_qubits == sched.target_n_qubits
        assert restored.pre_pull_val_loss == pytest.approx(sched.pre_pull_val_loss)
        assert restored.slowdowns_applied == sched.slowdowns_applied

        # restored scheduler must continue correctly, not restart from 0
        blend_before_resume = restored.current_blend
        b_next = restored.next_blend()
        assert b_next > blend_before_resume
        assert b_next == pytest.approx(blend_before_resume + restored.step_size)


class TestCurriculumPullSchedulerCoordination:
    """
    2026-08-05: found live on the first real GPU V19 run. PlateauTriggered
    Curriculum's phase counters advance every epoch regardless of whether
    AdaptivePullScheduler is still mid-pull -- and a heavily slowed-down
    pull (2+ shocks) can legitimately still be active when curriculum's
    observation_epochs window elapses and decides to expand again. The
    training scripts (scripts/train_aqua_plateau_curriculum.py,
    ABSOLUTE_COLAB/benchmarks/aqua_plateau_curriculum_gpu.py) used to call
    pull_scheduler.start() unconditionally on curriculum.just_expanded,
    which RESETS current_blend/step_size to 0/initial -- discarding real
    slowdown progress and skipping the in-progress target entirely (verified
    live: n_qubits jumped 1->3, never visiting 2). These tests exercise the
    fix's exact orchestration pattern (queued_target) against the literal
    val_loss sequence from that real run.
    """

    REAL_V19_LOSSES = {
        1: 2.4800, 2: 2.3335, 3: 2.2697, 4: 2.1963, 5: 2.1122, 6: 2.0615,
        7: 2.0033, 8: 1.9233, 9: 1.8838, 10: 1.8280, 11: 1.7834,
        12: 2.4169, 13: 2.4209, 14: 2.1643, 15: 2.2381, 16: 2.2257,
        17: 2.1971, 18: 2.1923, 19: 2.1850, 20: 2.1669,
    }

    def _run_fixed_orchestration(self, losses, pull_epochs=2):
        """The exact loop shape used in both training scripts, with the
        2026-08-05 queued_target fix applied."""
        curriculum = PlateauTriggeredCurriculum(initial_n_qubits=1, quiet_epochs_default=10)
        sched = AdaptivePullScheduler()
        model_n_qubits = 1
        queued_target = None
        model_n_history = []

        for epoch in sorted(losses):
            val_loss = losses[epoch]
            was_pulling = sched.active
            if was_pulling:
                blend = sched.next_blend()
                if blend >= 1.0:
                    model_n_qubits = sched.target_n_qubits
            just_finished = was_pulling and not sched.active

            if was_pulling:
                sched.report_val_loss(val_loss)

            curriculum.record_epoch(val_loss)
            if curriculum.just_expanded:
                if sched.active:
                    queued_target = curriculum.current_n_qubits
                else:
                    sched.start(curriculum.current_n_qubits, pre_pull_val_loss=val_loss,
                               initial_pull_epochs=pull_epochs)
                    queued_target = None

            if just_finished and queued_target is not None and queued_target != model_n_qubits:
                sched.start(queued_target, pre_pull_val_loss=val_loss, initial_pull_epochs=pull_epochs)
                queued_target = None

            model_n_history.append(model_n_qubits)

        return model_n_history, curriculum, sched

    def test_real_shock_sequence_never_skips_a_target(self):
        """The exact bug this fix closes: with 2 real shocks slowing the
        first pull down, curriculum's 3-epoch observation window elapses
        before that pull finishes -- the model must still visit n_qubits=2
        on its way to 3, never jump straight 1->3."""
        history, curriculum, sched = self._run_fixed_orchestration(self.REAL_V19_LOSSES)
        assert 2 in history, "n_qubits=2 must be reached, not skipped"
        # and it must be reached BEFORE 3 first appears
        first_2 = history.index(2)
        first_3 = history.index(3) if 3 in history else len(history)
        assert first_2 < first_3

    def test_no_collision_case_behaves_as_before(self):
        """When pulls always finish well within the observation window (no
        shocks), the fix must be a no-op -- same behavior as the old
        unconditional start()."""
        clean_losses = {i: 3.0 - i * 0.05 for i in range(1, 21)}
        history, curriculum, sched = self._run_fixed_orchestration(clean_losses)
        # no shocks -> no collisions -> every intermediate n_qubits visited
        seen = sorted(set(history))
        assert seen == list(range(1, seen[-1] + 1)), "no target should be skipped even without shocks"

    def test_queued_target_is_dropped_if_pull_already_reached_it(self):
        """If, by the time the active pull finishes, the model has already
        arrived exactly at the queued target (edge case), don't re-start a
        zero-length pull."""
        curriculum = PlateauTriggeredCurriculum(initial_n_qubits=1)
        sched = AdaptivePullScheduler()
        sched.start(target_n_qubits=2, pre_pull_val_loss=2.0, initial_pull_epochs=1)
        model_n_qubits = 1
        queued_target = 2  # coincidentally the same as the active pull's target

        blend = sched.next_blend()
        if blend >= 1.0:
            model_n_qubits = sched.target_n_qubits
        just_finished = not sched.active

        if just_finished and queued_target is not None and queued_target != model_n_qubits:
            sched.start(queued_target, pre_pull_val_loss=2.0, initial_pull_epochs=1)

        assert model_n_qubits == 2
        assert sched.active is False  # must NOT have restarted a redundant pull
