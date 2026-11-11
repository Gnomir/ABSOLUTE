# -*- coding: utf-8 -*-
"""Guards for core/classical_sufficiency_screen.py.

The screen exists because ENO's index was never checked against anything it
claimed to predict (ISS-084, ISS-087, ISS-088). These tests exist so the screen
cannot drift into the same state. Three classes of guard:

  1. CORRECTNESS of the measurement itself, against brute force.
  2. The SUBSTITUTION the screen depends on: hit_fraction is computed against
     the best value found, not against the global optimum the client does not
     have. Checked here on sizes where the optimum IS known.
  3. The STRUCTURAL promise: the report carries measurements, never a verdict.
     This is the guard that would have caught ENO's real defect, so it asserts
     on the dataclass and on the rendered text, not on a docstring.
"""
import itertools
import math

import numpy as np
import pytest

from core.classical_sufficiency_screen import (
    CONFIDENCE_CODES,
    DEFAULT_RESTARTS,
    DISCLAIMER,
    DISCLAIMER_ID,
    NOTE_CODES,
    SufficiencyReport,
    screen_qubo,
)


# ----------------------------------------------------------------- helpers
def brute_force(Q):
    """Exact minimum of x^T Q x by enumeration. Only for small n."""
    Qa = np.asarray(Q, dtype=np.float64)
    n = Qa.shape[0]
    best = math.inf
    best_x = None
    for bits in itertools.product((0, 1), repeat=n):
        x = np.asarray(bits, dtype=np.float64)
        e = float(x @ Qa @ x)
        if e < best:
            best, best_x = e, bits
    return best, list(best_x)


def random_qubo(n, seed, density=1.0):
    rng = np.random.default_rng(seed)
    Q = np.zeros((n, n))
    for i in range(n):
        for j in range(i + 1, n):
            if rng.random() < density:
                v = rng.uniform(-10, 10)
                Q[i, j] = Q[j, i] = v
        Q[i, i] = rng.uniform(-10, 10)
    return Q.tolist()


def true_hit_fraction(Q, e_opt, restarts, seed):
    """Share of descents reaching the GLOBAL optimum (needs ground truth)."""
    Qa = np.asarray(Q, dtype=np.float64)
    n = Qa.shape[0]
    S = Qa + Qa.T
    np.fill_diagonal(S, 0.0)
    h = np.diag(Qa).copy()
    rng = np.random.default_rng(seed)
    scale = max(abs(e_opt), 1.0)
    hits = 0
    for _ in range(restarts):
        x = rng.integers(0, 2, size=n).astype(np.float64)
        Sx = S @ x
        while True:
            d = (1.0 - 2.0 * x) * (h + Sx)
            i = int(np.argmin(d))
            if d[i] >= -1e-12:
                break
            x[i] = 1.0 - x[i]
            Sx += S[:, i] * (1.0 if x[i] > 0.5 else -1.0)
        if float(x @ Qa @ x) - e_opt <= 1e-6 * scale:
            hits += 1
    return hits / restarts


# =============================================================== 1. correctness
class TestMeasurementCorrectness:

    @pytest.mark.parametrize("seed", [1, 2, 3, 4, 5])
    def test_best_energy_equals_its_own_solution(self, seed):
        """best_energy must be x^T Q x of best_solution, not a stale value.

        ISS-071's defect class: a reported energy that no longer matches the
        vector it is attached to. Re-derived here from the returned solution.
        """
        Q = random_qubo(12, seed)
        rep = screen_qubo(Q, restarts=60, seed=seed)
        x = np.asarray(rep.best_solution, dtype=np.float64)
        Qa = np.asarray(Q, dtype=np.float64)
        assert rep.best_energy == pytest.approx(float(x @ Qa @ x), abs=1e-9)

    @pytest.mark.parametrize("seed", [11, 12, 13, 14, 15])
    def test_never_reports_below_the_true_optimum(self, seed):
        """An energy below the global minimum is impossible, so it is a bug."""
        Q = random_qubo(12, seed)
        e_opt, _ = brute_force(Q)
        rep = screen_qubo(Q, restarts=80, seed=seed)
        scale = max(abs(e_opt), 1.0)
        assert rep.best_energy >= e_opt - 1e-9 * scale, (
            f"reported {rep.best_energy!r} below brute-force optimum {e_opt!r}")

    def test_descent_reaches_a_true_local_optimum(self):
        """No single flip may improve the returned solution."""
        Q = random_qubo(14, seed=99)
        Qa = np.asarray(Q, dtype=np.float64)
        rep = screen_qubo(Q, restarts=40, seed=7)
        x = np.asarray(rep.best_solution, dtype=np.float64)
        for i in range(14):
            y = x.copy()
            y[i] = 1.0 - y[i]
            assert float(y @ Qa @ y) >= rep.best_energy - 1e-9

    def test_same_seed_is_reproducible(self):
        Q = random_qubo(12, seed=42)
        a = screen_qubo(Q, restarts=50, seed=5)
        b = screen_qubo(Q, restarts=50, seed=5)
        assert a.best_energy == b.best_energy
        assert a.hit_fraction == b.hit_fraction
        assert a.distinct_local_optima == b.distinct_local_optima
        assert a.best_solution == b.best_solution

    def test_diagonal_only_problem_is_solved_exactly(self):
        """Separable instance: the optimum is picking every negative diagonal."""
        Q = np.diag([-3.0, 2.0, -1.0, 5.0, -0.5]).tolist()
        rep = screen_qubo(Q, restarts=30, seed=1)
        assert rep.best_solution == [1, 0, 1, 0, 1]
        assert rep.best_energy == pytest.approx(-4.5)
        assert rep.hit_fraction == 1.0
        assert rep.distinct_local_optima == 1


# ============================================================== 2. substitution
class TestGroundTruthSubstitution:
    """hit_fraction is measured against the best value FOUND.

    A client has no global optimum, so the screen cannot use one. That
    substitution is the whole tool's load-bearing assumption and is validated
    at n=20 over 103 instances in experiments/eni_validation (Spearman
    rho = 0.9865, mean absolute difference 0.0266). These tests pin the same
    property at a size where the optimum is cheap to enumerate, so a
    regression in the descent or the counting shows up here.
    """

    @pytest.mark.parametrize("seed", [21, 22, 23, 24, 25, 26])
    def test_hit_fraction_tracks_the_true_hit_fraction(self, seed):
        Q = random_qubo(12, seed)
        e_opt, _ = brute_force(Q)
        rep = screen_qubo(Q, restarts=200, seed=0)
        assert rep.best_energy == pytest.approx(e_opt, abs=1e-9), (
            "at n=12 with 200 restarts the screen is expected to find the "
            "optimum; if this fails the substitution premise is not met here")
        p_true = true_hit_fraction(Q, e_opt, restarts=200, seed=12345)
        assert abs(rep.hit_fraction - p_true) < 0.15, (
            f"hit_fraction={rep.hit_fraction:.4f} vs true={p_true:.4f}")

    def test_confidence_strong_implies_the_optimum_was_found(self):
        """The calibration promise, at a size where it can be checked.

        'strong' must never appear on an instance whose optimum was missed.
        """
        checked = 0
        for seed in range(40):
            Q = random_qubo(11, seed, density=0.6)
            rep = screen_qubo(Q, restarts=150, seed=0)
            if rep.optimum_confidence != "strong":
                continue
            e_opt, _ = brute_force(Q)
            checked += 1
            assert rep.best_energy == pytest.approx(e_opt, abs=1e-9), (
                f"seed {seed}: confidence 'strong' but optimum missed "
                f"({rep.best_energy!r} vs {e_opt!r})")
        assert checked >= 3, (
            f"only {checked} 'strong' verdicts in 40 instances — the guard "
            f"needs cases to check, so widen the sample if this trips")


# ================================================================ 3. structural
class TestNoVerdictByConstruction:
    """The screen reports measurements. It must never emit a verdict.

    ENO's defect was not a wrong number, it was an unvalidated number promoted
    to a decision ('quantum_beneficial', 'quantum_required'). These guards make
    that regression fail a test rather than ship.
    """

    FORBIDDEN = ("quantum", "entangle", "feynman", "verdict", "advantage",
                 "required", "qubit")

    def test_report_has_no_verdict_or_quantum_field(self):
        fields = set(SufficiencyReport.__dataclass_fields__)
        for bad in self.FORBIDDEN:
            assert not any(bad in f.lower() for f in fields), (
                f"SufficiencyReport gained a field containing {bad!r}: "
                f"{sorted(fields)}")
        assert "domain" not in fields
        assert "classification" not in fields

    def test_rendered_output_makes_no_quantum_claim(self):
        rep = screen_qubo(random_qubo(10, seed=3), restarts=40, seed=1)
        text = " ".join([
            rep.summary(), rep.optimum_confidence, rep.confidence_basis,
            *rep.notes,
        ]).lower()
        for bad in self.FORBIDDEN:
            assert bad not in text, (
                f"rendered report mentions {bad!r}: {text}")

    def test_disclaimer_is_in_the_payload_not_only_the_docs(self):
        """The limits must travel with the answer (WORK_DISCIPLINE P4).

        Since ISS-101 there are two statements: n=8 is enumerated and gets the
        exact one, n=40 is sampled and gets the original. Both must deny the
        quantum-advantage reading; only the sampled one may deny a proof.
        """
        from core.classical_sufficiency_screen import DISCLAIMER_EXACT

        exact = screen_qubo(random_qubo(8, seed=4), restarts=20, seed=1)
        assert exact.is_exact is True
        assert exact.disclaimer == DISCLAIMER_EXACT
        assert "not a proven global optimum" not in exact.disclaimer
        assert "quantum-advantage" in exact.disclaimer
        assert exact.disclaimer in str(exact.to_dict().values())

        sampled = screen_qubo(random_qubo(40, seed=4), restarts=20, seed=1)
        assert sampled.is_exact is False
        assert sampled.disclaimer == DISCLAIMER
        assert "not a proven global optimum" in sampled.disclaimer
        assert "quantum-advantage" in sampled.disclaimer
        assert sampled.disclaimer in str(sampled.to_dict().values())

    def test_confidence_is_one_of_three_stated_levels(self):
        seen = set()
        for seed in range(25):
            rep = screen_qubo(random_qubo(10, seed, density=0.5),
                              restarts=60, seed=0)
            seen.add(rep.optimum_confidence)
        assert seen <= {"weak", "moderate", "strong"}, seen


# =============================================================== 4. the numbers
class TestDerivedNumbers:

    def test_restarts_for_99pct_matches_its_own_definition(self):
        for seed in (31, 32, 33, 34):
            rep = screen_qubo(random_qubo(12, seed), restarts=120, seed=0)
            if rep.hit_fraction >= 1.0:
                assert rep.restarts_for_99pct == 1
                continue
            expected = math.ceil(math.log(0.01)
                                 / math.log(1.0 - rep.hit_fraction))
            assert rep.restarts_for_99pct == expected
            # and the definition must actually deliver 99%
            miss = (1.0 - rep.hit_fraction) ** rep.restarts_for_99pct
            assert miss <= 0.01 + 1e-12

    def test_expected_restarts_is_the_reciprocal(self):
        rep = screen_qubo(random_qubo(12, seed=35), restarts=100, seed=0)
        assert rep.expected_restarts == pytest.approx(1.0 / rep.hit_fraction)

    def test_single_hit_is_flagged_as_a_resolution_floor(self):
        """hit_fraction at 1/restarts is a lower bound and must say so."""
        rng = np.random.default_rng(0)
        for seed in range(60):
            Q = random_qubo(16, seed + 500, density=0.9)
            rep = screen_qubo(Q, restarts=25, seed=int(rng.integers(0, 10_000)))
            if rep.hit_fraction == 1.0 / rep.restarts:
                assert any("lower bound" in nt for nt in rep.notes), rep.notes
                return
        pytest.skip("no single-hit instance in this sample")

    def test_tiny_n_is_reported_as_enumerated(self):
        rep = screen_qubo([[-1.0, 2.0], [2.0, -1.0]], restarts=30, seed=1)
        assert rep.optimum_confidence == "strong"
        assert any("enumerate" in nt for nt in rep.notes)
        e_opt, _ = brute_force([[-1.0, 2.0], [2.0, -1.0]])
        assert rep.best_energy == pytest.approx(e_opt)

    def test_cost_projection_is_consistent(self):
        """ISS-101 moved what elapsed_ms contains, so the identity moved with it.

        n=14 is now solved exactly as well as sampled, and elapsed_ms covers
        both. ms_per_restart must therefore divide `sampling_ms`, not the total
        -- otherwise the cost of the PROOF would be billed to the restarts and
        the per-restart figure would silently inflate. `sampling_ms` exists so
        this stays checkable by the caller (RULES П3); the old assertion
        asserted the pre-ISS-101 contract and is updated with the code, not
        used as grounds to revert it (WORK_DISCIPLINE Принцип 6).
        """
        rep = screen_qubo(random_qubo(14, seed=36), restarts=100, seed=0)
        assert rep.ms_per_restart == pytest.approx(
            rep.sampling_ms / rep.restarts)
        assert rep.projected_ms_for_99pct == pytest.approx(
            rep.ms_per_restart * rep.restarts_for_99pct)
        assert rep.elapsed_ms > 0.0
        assert rep.is_exact is True, "n=14 is inside the enumeration threshold"
        assert rep.exact_ms is not None
        assert rep.elapsed_ms >= rep.sampling_ms + rep.exact_ms - 1e-6, (
            "elapsed_ms must cover both phases it now performs")


# ================================================================ 5. input
class TestInputValidation:

    @pytest.mark.parametrize("bad,msg", [
        ([[1.0, 2.0]], "square"),
        ([], "square"),
        ([[float("nan"), 0.0], [0.0, 1.0]], "NaN"),
        ([[float("inf"), 0.0], [0.0, 1.0]], "NaN"),
    ])
    def test_malformed_matrix_raises(self, bad, msg):
        with pytest.raises(ValueError, match=msg):
            screen_qubo(bad)

    def test_mismatched_n_raises(self):
        with pytest.raises(ValueError, match="does not match"):
            screen_qubo(random_qubo(5, seed=1), n=7)

    def test_zero_restarts_raises(self):
        with pytest.raises(ValueError, match="restarts must be"):
            screen_qubo(random_qubo(5, seed=1), restarts=0)

    def test_all_zero_matrix_is_degenerate_but_does_not_crash(self):
        rep = screen_qubo(np.zeros((6, 6)).tolist(), restarts=20, seed=1)
        assert rep.best_energy == pytest.approx(0.0)
        assert rep.hit_fraction == 1.0
        assert rep.distinct_local_optima == 1

    def test_default_restart_count_is_the_studied_one(self):
        """300 is the figure the validation study used; drift would silently
        invalidate the published calibration."""
        assert DEFAULT_RESTARTS == 300

    def test_core_does_not_import_api_or_domain_modules(self):
        """core independence contract (docs/ARCHITECTURE.md)."""
        import ast
        from pathlib import Path
        src = (Path(__file__).resolve().parent.parent.parent
               / "core" / "classical_sufficiency_screen.py")
        tree = ast.parse(src.read_text(encoding="utf-8"))
        mods = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                mods += [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                mods.append(node.module)
        for m in mods:
            top = m.split(".")[0]
            assert top not in {"api", "engines", "medicine_portal",
                               "license_server"}, f"core imports {m}"


# ============================================ 6. the calibrated failure regime
class TestFailureRegimeIsAnnounced:
    """Guards for what the screen does when local search is NOT enough.

    The first calibration attempt reported 100% for every confidence label and
    proved nothing: at n=20 with 300 restarts the screen never missed, so there
    were no failures to calibrate against. The regime is reached here with a
    planted construction whose optimum is proven rather than solved for:

        W (n x m) Gaussian, then W <- W - s*(s*^T W)/n  so  W^T s* = 0.
        E(s) = ||W^T s||^2 >= 0 for all s, and E(s*) = 0.

    Mapping s = 2x - 1 gives min x^T Q x = -(1^T A 1) with A = W W^T. That is a
    proof and needs no uniqueness assumption. Full study with 112 instances up
    to n=160: experiments/eni_validation/calibrate_confidence.py.
    """

    @staticmethod
    def planted(n, alpha, seed):
        m = max(1, int(round(alpha * n)))
        rng = np.random.default_rng(seed)
        s = rng.choice([-1.0, 1.0], size=n)
        W = rng.standard_normal((n, m))
        W -= np.outer(s, (s @ W) / n)
        A = W @ W.T
        ones = np.ones(n)
        Q = 4.0 * A.copy()
        np.fill_diagonal(Q, 4.0 * np.diag(A) - 4.0 * (A @ ones))
        return Q.tolist(), -float(ones @ A @ ones)

    @pytest.mark.parametrize("n,alpha", [(8, 0.5), (10, 1.0), (12, 2.0),
                                         (12, 0.25)])
    def test_planted_optimum_matches_brute_force(self, n, alpha):
        """The reference itself must be right, or nothing below means anything."""
        Q, claimed = self.planted(n, alpha, seed=3)
        assert brute_force(Q)[0] == pytest.approx(
            claimed, rel=1e-9, abs=1e-7 * max(abs(claimed), 1.0))

    def test_screen_never_beats_the_proven_optimum(self):
        """An energy below a proven global minimum is impossible."""
        for n, alpha, seed in [(40, 0.5, 1), (60, 1.0, 2), (80, 0.25, 3)]:
            Q, opt = self.planted(n, alpha, seed)
            rep = screen_qubo(Q, restarts=60, seed=0)
            assert rep.best_energy >= opt - 1e-6 * max(abs(opt), 1.0)

    def test_a_missed_optimum_is_never_labelled_strong(self):
        """The calibration property that makes the label worth printing."""
        misses = 0
        for n, alpha in [(40, 0.25), (60, 0.5), (80, 1.0), (120, 0.25)]:
            for seed in range(3):
                Q, opt = self.planted(n, alpha, seed)
                rep = screen_qubo(Q, restarts=120, seed=0)
                if (rep.best_energy - opt) > 1e-6 * max(abs(opt), 1.0):
                    misses += 1
                    assert rep.optimum_confidence != "strong", (
                        f"n={n} alpha={alpha} seed={seed}: missed a proven "
                        f"optimum by {rep.best_energy - opt:.3e} yet reported "
                        f"confidence 'strong'")
        assert misses >= 4, (
            f"only {misses} misses in this sample — the guard needs real "
            f"failures to be meaningful; widen n or lower alpha if this trips")

    def test_resolution_ceiling_on_distinct_optima_is_announced(self):
        """distinct == restarts means the count is a lower bound, and says so."""
        Q, _ = self.planted(80, 0.25, seed=1)
        rep = screen_qubo(Q, restarts=40, seed=0)
        assert rep.distinct_local_optima == rep.restarts, (
            "expected every restart to find its own basin at n=80, alpha=0.25")
        assert any("LOWER bound" in nt for nt in rep.notes), rep.notes
        assert rep.optimum_confidence == "weak"
        assert "resolution ceiling" in rep.confidence_basis

    def test_hard_regime_reports_a_large_restart_budget(self):
        """The screen must not quietly claim a cheap answer where none exists."""
        Q, _ = self.planted(120, 0.5, seed=2)
        rep = screen_qubo(Q, restarts=100, seed=0)
        assert rep.hit_fraction <= 0.05
        assert rep.restarts_for_99pct >= 90
        assert rep.projected_ms_for_99pct > rep.elapsed_ms / 2


class TestMachineReadableCodes:
    """ISS-094: the conditional English sentences carry their own identity.

    A client that renders this report in another language has two ways to do
    it. It can match on the English words -- which means re-encoding, in the
    client, the condition that produced the sentence; that second copy drifts
    the moment the wording here changes, and nothing fails when it does. Or it
    can key on a code emitted beside the sentence by the same branch that wrote
    it, which keeps the condition in exactly one place.

    The second way was chosen. These tests pin the part that makes it safe:
    the codes are a closed set, there is exactly one per sentence, and each
    code appears precisely when its condition holds -- so a new branch that
    forgets its code, or a code emitted under the wrong condition, fails here
    rather than in a silently mistranslated UI.
    """

    @staticmethod
    def cases():
        """A spread wide enough to exercise every branch."""
        out = []
        # n <= 2: the restarts enumerate the space
        out.append(screen_qubo([[-1.0, 0.5], [0.5, -1.0]], restarts=20, seed=0))
        # a single basin: diagonal-only and negative, so every descent agrees
        n = 5
        out.append(screen_qubo([[-1.0 if i == j else 0.0 for j in range(n)]
                                for i in range(n)], restarts=30, seed=0))
        # the easy landscape the UI example uses
        n = 6
        out.append(screen_qubo([[2.0 if i == j else -1.0 for j in range(n)]
                                for i in range(n)], restarts=300, seed=0))
        # The same easy landscape ABOVE the enumeration threshold. Since
        # ISS-101 the n=6 case is answered exactly, so it no longer produces
        # the sampled 'converged' label -- and a label no case produces is one
        # whose translation never renders. n=30 keeps that path covered.
        n = 30
        out.append(screen_qubo([[2.0 if i == j else -1.0 for j in range(n)]
                                for i in range(n)], restarts=300, seed=0))
        # genuinely hard: distinct optima saturate and the best is rare
        for n, alpha, seed, r in ((80, 0.25, 1, 40), (120, 0.5, 2, 100),
                                  (60, 0.5, 3, 300)):
            Q, _ = TestFailureRegimeIsAnnounced.planted(n, alpha, seed)
            out.append(screen_qubo(Q, restarts=r, seed=0))
        # a mid-sized random instance, no particular regime intended
        out.append(screen_qubo(random_qubo(24, seed=11), restarts=120, seed=0))
        # ISS-101: enumerable, but with so few descents that none of them is
        # expected to reach the proven optimum -- the only way
        # `local_search_missed_exact` can be produced, and a declared code
        # nobody can produce is a translation that never renders.
        Q20, _ = TestFailureRegimeIsAnnounced.planted(20, 0.5, 4)
        out.append(screen_qubo(Q20, restarts=1, seed=0))
        return out

    def test_one_code_per_note_at_the_same_index(self):
        for rep in self.cases():
            assert len(rep.note_codes) == len(rep.notes), (
                f"n={rep.n_vars}: {len(rep.notes)} notes but "
                f"{len(rep.note_codes)} codes -- a branch appended one list "
                f"and not the other, so the pairing by index is broken")

    def test_codes_come_from_the_closed_sets(self):
        for rep in self.cases():
            unknown = [c for c in rep.note_codes if c not in NOTE_CODES]
            assert not unknown, (
                f"{unknown} is not in NOTE_CODES. A client keys its "
                f"translation on these, so an unlisted code renders as "
                f"nothing at all")
            assert rep.confidence_code in CONFIDENCE_CODES, rep.confidence_code

    def test_each_code_appears_exactly_when_its_condition_holds(self):
        """The condition lives in the module; this pins the code to it."""
        for rep in self.cases():
            got = set(rep.note_codes)
            where = f"n={rep.n_vars} restarts={rep.restarts}"
            assert ("space_enumerated" in got) == (rep.n_vars <= 2), where
            assert ("single_basin" in got) == (
                rep.hits == rep.restarts and rep.distinct_local_optima == 1
            ), where
            assert ("distinct_at_ceiling" in got) == (
                rep.distinct_local_optima == rep.restarts and rep.restarts > 1
            ), where
            assert ("hit_once" in got) == (rep.hits == 1), where
            # ISS-101's three codes, pinned the same way.
            assert ("exact_enumerated" in got) == (
                rep.is_exact and rep.n_vars > 2), where
            assert ("local_search_missed_exact" in got) == (
                rep.is_exact and rep.hits == 0), where
            assert ("exact_route_treewidth" in got) == (
                rep.treewidth_upper_bound is not None
                and rep.treewidth_upper_bound <= 25), where

    def test_no_code_is_emitted_twice(self):
        for rep in self.cases():
            assert len(set(rep.note_codes)) == len(rep.note_codes), (
                f"duplicate code in {rep.note_codes}: a UI keyed on codes "
                f"would render the same sentence twice")

    def test_confidence_code_agrees_with_the_label(self):
        expected = {"enumerated": "strong", "exact_enumerated": "strong",
                    "converged": "strong", "partial": "moderate",
                    "sparse": "weak"}
        for rep in self.cases():
            assert expected[rep.confidence_code] == rep.optimum_confidence, (
                f"code {rep.confidence_code!r} and label "
                f"{rep.optimum_confidence!r} disagree -- a UI colouring the "
                f"zone by code would show a different zone than the label")

    def test_hits_is_the_count_hit_fraction_was_computed_from(self):
        for rep in self.cases():
            assert rep.hits == pytest.approx(
                rep.hit_fraction * rep.restarts, abs=1e-9), (
                "hits must be the exact numerator of hit_fraction, not a "
                "rounded reconstruction of it")
            # 0 became reachable with ISS-101: when the optimum is proven by
            # enumeration, best_energy can be a value no restart ever reached.
            # That is a finding, not an invalid state -- and the one case where
            # expected_restarts/restarts_for_99pct are null instead of
            # fabricated.
            assert 0 <= rep.hits <= rep.restarts
            if rep.hits == 0:
                assert rep.is_exact is True
                assert rep.restarts_for_99pct is None
                assert rep.expected_restarts is None
                assert rep.projected_ms_for_99pct is None

    def test_every_declared_code_is_reachable(self):
        """A code nobody can produce is a translation that never renders."""
        seen_notes, seen_conf = set(), set()
        for rep in self.cases():
            seen_notes.update(rep.note_codes)
            seen_conf.add(rep.confidence_code)
        assert set(NOTE_CODES) - seen_notes == set(), (
            f"never produced by any case: {set(NOTE_CODES) - seen_notes}")
        assert set(CONFIDENCE_CODES) - seen_conf == set(), (
            f"never produced by any case: {set(CONFIDENCE_CODES) - seen_conf}")

    def test_disclaimer_id_is_pinned_to_the_disclaimer_text(self):
        """P3: the translation contract is checked by a machine, not a comment.

        medicine-portal/lib/sufficiency-text.ts renders the Ukrainian
        disclaimer for this exact id and falls back to the English string for
        any other. Editing DISCLAIMER without bumping DISCLAIMER_ID would leave
        the Ukrainian UI asserting the OLD limits of a tool that now states
        different ones -- which is a regulatory statement, not a typo
        (docs/WORK_DISCIPLINE.md Principle 4).
        """
        import hashlib
        digest = hashlib.sha256(DISCLAIMER.encode("utf-8")).hexdigest()[:16]
        assert digest == "9a7aa8d660fabec1", (
            f"DISCLAIMER changed (sha256[:16] is now {digest}). Bump "
            f"DISCLAIMER_ID, update UA_DISCLAIMERS in "
            f"medicine-portal/lib/sufficiency-text.ts and its test, then put "
            f"the new digest here.")
        assert DISCLAIMER_ID == "sufficiency-screen-v1"

    def test_the_exact_disclaimer_is_pinned_the_same_way(self):
        """ISS-101 added a second statement of the service's limits.

        It exists because the sampled one denies a proven optimum, and on the
        exact path that denial is false -- the browser showed both claims in
        one frame. A second regulatory text needs the same machine check as
        the first, or it drifts from its translation unnoticed.
        """
        import hashlib

        from core.classical_sufficiency_screen import (
            DISCLAIMER_EXACT, DISCLAIMER_EXACT_ID)

        digest = hashlib.sha256(DISCLAIMER_EXACT.encode("utf-8")).hexdigest()
        assert digest[:16] == "7e9993d54a88e372", (
            f"DISCLAIMER_EXACT changed (sha256[:16] is now {digest[:16]}). "
            f"Bump DISCLAIMER_EXACT_ID, update UA_DISCLAIMERS in "
            f"medicine-portal/lib/sufficiency-text.ts and its test, then put "
            f"the new digest here.")
        assert DISCLAIMER_EXACT_ID == "sufficiency-screen-exact-v1"
        assert DISCLAIMER_EXACT_ID != DISCLAIMER_ID
        assert "not a proven global optimum" not in DISCLAIMER_EXACT

    def test_the_report_dict_carries_the_codes(self):
        d = screen_qubo([[-1.0, 0.0], [0.0, -1.0]], restarts=10, seed=0).to_dict()
        for key in ("note_codes", "confidence_code", "disclaimer_id", "hits"):
            assert key in d, f"{key} missing from to_dict()"
        assert d["note_codes"] is not None
