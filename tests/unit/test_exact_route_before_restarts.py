# -*- coding: utf-8 -*-
"""Guard: the screen must try the cheap exact route before selling restarts.

ISS-101. The Classical Sufficiency Screen enumerated the search space only at
n <= 2 and otherwise always answered with a restart budget
(`restarts_for_99pct`, `projected_ms_for_99pct`) plus a confidence label. So a
client with n = 20 was quoted "234 restarts, 12.2 ms" for a *best value found*,
while a complete enumeration of the same instance proves the optimum in well
under a second on the same laptop.

The boundary was drawn where enumeration is cheap for US (n <= 2 falls out of
the restart loop for free), not where it is cheap for the CALLER -- the same
defect class as ISS-085.

That this is a real gap and not a nicety is stated independently in arXiv
2610.35126 (2026-10) section 12, which lists the exact shortcuts to check
BEFORE choosing any heuristic: enumeration for small n, polynomial algorithms
for planar Max-Cut without fields, and exact contraction when the treewidth
estimate is small. The screen checked none of the three.

What this guard pins:
  * below the threshold the answer is exact, labelled as exact, and equals a
    brute-force minimum -- no restart projection is sold;
  * the reported energy equals x^T Q x of the solution actually returned
    (the ISS-071 rule: never report a number no solution produces);
  * above the threshold the measurement behaviour is unchanged;
  * the threshold cannot be raised past what was measured;
  * the module's vectorised flip delta still agrees with the single source of
    truth in core/qubo_ops.py -- so this fix did not add a fourth copy of the
    identity that ISS-071 was about;
  * a low-treewidth instance is flagged as having an exact route even when it
    is too large to enumerate;
  * the exact route survives serialisation through the HTTP layer (a field the
    API drops is a field the client never sees -- ISS-094's lesson).
"""
import itertools
import math

import numpy as np
import pytest

from core import qubo_ops
from core.classical_sufficiency_screen import (
    EXACT_MAX_VARS,
    EXACT_MAX_VARS_HARD_CAP,
    screen_qubo,
)


def _random_qubo(n: int, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    Q = rng.normal(size=(n, n))
    return (Q + Q.T) / 2.0


def _brute_force_min(Qa: np.ndarray) -> float:
    """Independent reference: plain Python, no shared code with the module."""
    n = Qa.shape[0]
    best = math.inf
    for bits in itertools.product((0, 1), repeat=n):
        x = np.array(bits, dtype=np.float64)
        e = float(x @ Qa @ x)
        if e < best:
            best = e
    return best


@pytest.mark.parametrize("n", [3, 5, 8, 12, 16, 20])
def test_small_instance_is_solved_exactly_not_projected(n):
    """The whole point of ISS-101: do not quote a budget for a provable answer."""
    Qa = _random_qubo(n, seed=n)
    r = screen_qubo(Qa, restarts=300, seed=0)

    assert r.is_exact is True, (
        f"n={n} is enumerable (threshold {EXACT_MAX_VARS}) yet the screen "
        f"returned a sampled answer and a restart projection "
        f"({r.restarts_for_99pct} restarts). ISS-101: check the exact route "
        f"first.")
    assert r.confidence_code == "exact_enumerated", r.confidence_code
    assert r.optimum_confidence == "strong"
    assert "exact_enumerated" in r.note_codes
    assert r.exact_ms is not None and r.exact_ms > 0.0
    assert len(r.notes) == len(r.note_codes)
    # The restart statistics KEEP their own definition: they describe how often
    # random descent reaches best_energy, which is now a proven optimum. An
    # earlier draft of this guard demanded restarts_for_99pct == 1 on the exact
    # path; that would have destroyed the field's meaning to make a test read
    # nicely (RULES П7.4 -- my own instrument was the defect). What the client
    # must not be sold is a budget INSTEAD of the proof, and `is_exact` plus the
    # note is what says the proof is there.
    if r.hits:
        assert r.restarts_for_99pct == math.ceil(
            math.log(0.01) / math.log(1.0 - r.hit_fraction)
        ) if r.hit_fraction < 1.0 else r.restarts_for_99pct == 1
    else:
        assert r.restarts_for_99pct is None, (
            "no restart reached the proven optimum, so no budget is "
            "projectable -- the field must be null, not a fabricated number")


@pytest.mark.parametrize("n", [3, 6, 11])
def test_exact_energy_equals_an_independent_brute_force(n):
    Qa = _random_qubo(n, seed=100 + n)
    r = screen_qubo(Qa, restarts=50, seed=0)
    ref = _brute_force_min(Qa)
    assert abs(r.best_energy - ref) <= 1e-9 * max(abs(ref), 1.0), (
        f"n={n}: screen said {r.best_energy!r}, brute force {ref!r}")


@pytest.mark.parametrize("n", [4, 9, 14])
def test_reported_energy_equals_xQx_of_the_returned_solution(n):
    """ISS-071's rule applied to the new path."""
    Qa = _random_qubo(n, seed=200 + n)
    r = screen_qubo(Qa, restarts=30, seed=0)
    x = np.asarray(r.best_solution, dtype=np.float64)
    assert abs(float(x @ Qa @ x) - r.best_energy) <= 1e-9 * max(
        abs(r.best_energy), 1.0)


def test_above_the_threshold_the_measurement_is_unchanged():
    n = EXACT_MAX_VARS + 20
    Qa = _random_qubo(n, seed=7)
    r = screen_qubo(Qa, restarts=120, seed=0)
    assert r.is_exact is False
    assert r.confidence_code in ("converged", "partial", "sparse")
    assert r.restarts_for_99pct >= 1
    assert "exact_enumerated" not in r.note_codes


def test_the_threshold_cannot_be_raised_past_what_was_measured():
    """Measured 11.11.2026 on the project laptop, AC power, Windows plan
    "Збалансована": blocked enumeration costs 0.797 s at n=20, 1.86 s at 21,
    4.05 s at 22, 8.6 s at 23, 15.0 s at 24. The default sits at the ~1 s
    interactive budget; the hard cap at the last size that still finishes in a
    normal HTTP timeout. arXiv 2610.35126 says "n <= 30", which is 2^30 * 30
    flops and a billion candidate rows -- a different budget on different
    hardware, so it is not our number (RULES П6)."""
    assert EXACT_MAX_VARS == 20
    assert EXACT_MAX_VARS_HARD_CAP == 22
    assert EXACT_MAX_VARS <= EXACT_MAX_VARS_HARD_CAP


def test_caller_may_lower_or_disable_the_exact_route():
    Qa = _random_qubo(12, seed=3)
    off = screen_qubo(Qa, restarts=100, seed=0, exact_max_vars=0)
    assert off.is_exact is False, "exact_max_vars=0 must disable the route"
    on = screen_qubo(Qa, restarts=100, seed=0)
    assert on.is_exact is True
    # The sampled run may or may not find it; the exact one defines the truth.
    assert on.best_energy <= off.best_energy + 1e-9


def test_caller_cannot_exceed_the_hard_cap():
    with pytest.raises(ValueError, match="exact_max_vars"):
        screen_qubo(_random_qubo(4, seed=1),
                    exact_max_vars=EXACT_MAX_VARS_HARD_CAP + 1)


@pytest.mark.parametrize("n,seed", [(25, 1), (40, 2), (64, 3)])
def test_the_vectorised_flip_delta_still_agrees_with_qubo_ops(n, seed):
    """No fourth copy of the identity ISS-071 was about.

    The module computes flip gains vectorised over all i at once; core/qubo_ops
    computes one at a time in plain Python. Two formulations of one identity are
    acceptable only while a test proves they agree -- that is exactly what was
    missing when five hand-written copies of the swap delta drifted.
    """
    from core.classical_sufficiency_screen import _flip_deltas

    rng = np.random.default_rng(seed)
    Qa = _random_qubo(n, seed=seed)
    S = Qa + Qa.T
    np.fill_diagonal(S, 0.0)
    h = np.diag(Qa).astype(np.float64).copy()

    for _ in range(5):
        x = rng.integers(0, 2, size=n).astype(np.float64)
        vec = _flip_deltas(h, S @ x, x)
        xl = [int(v) for v in x]
        Ql = Qa.tolist()
        for i in range(n):
            ref = qubo_ops.flip_delta(Ql, xl, n, i)
            assert abs(vec[i] - ref) <= 1e-9 * max(abs(ref), 1.0), (
                f"i={i}: vectorised {vec[i]!r} vs qubo_ops {ref!r}")


def test_low_treewidth_instance_is_flagged_even_when_too_big_to_enumerate():
    """A path-structured QUBO has treewidth 1: exactly contractible, and far
    outside the enumeration threshold. The screen must say so instead of
    quoting restarts as if sampling were the only option."""
    n = 60
    Qa = np.zeros((n, n), dtype=np.float64)
    rng = np.random.default_rng(11)
    for i in range(n):
        Qa[i, i] = rng.normal()
    for i in range(n - 1):
        w = rng.normal()
        Qa[i, i + 1] = w
        Qa[i + 1, i] = w

    r = screen_qubo(Qa, restarts=60, seed=0)
    assert r.is_exact is False, "n=60 is not enumerated"
    assert "exact_route_treewidth" in r.note_codes, (
        f"a path graph (treewidth 1) was not flagged as exactly contractible; "
        f"notes={r.note_codes}")
    assert r.treewidth_upper_bound is not None
    assert r.treewidth_upper_bound <= 2, r.treewidth_upper_bound
    assert len(r.notes) == len(r.note_codes)


def test_a_dense_instance_is_not_flagged_as_low_treewidth():
    r = screen_qubo(_random_qubo(60, seed=5), restarts=40, seed=0)
    assert "exact_route_treewidth" not in r.note_codes
    assert r.treewidth_upper_bound is not None
    assert r.treewidth_upper_bound > 25


@pytest.mark.parametrize("n", [4, 12, 20, 30, 45])
def test_the_disclaimer_never_denies_the_answer_it_is_attached_to(n):
    """The level-4 finding inside ISS-101, pinned as a class.

    The page rendered "ДОВЕДЕНИЙ ОПТИМУМ -18.000000" with the sampled
    disclaimer underneath it -- "best_energy is the best value these restarts
    found, not a proven global optimum". Both sentences came from the same
    response. No unit test could see it: each half was correct on its own.
    """
    r = screen_qubo(_random_qubo(n, seed=n), restarts=60, seed=0)
    denial = "not a proven global optimum"
    if r.is_exact:
        assert denial not in r.disclaimer, (
            f"n={n}: the answer is a proven optimum and the disclaimer denies "
            f"it. {r.disclaimer!r}")
        assert r.disclaimer_id == "sufficiency-screen-exact-v1"
        assert "proven global optimum" in r.disclaimer
    else:
        assert denial in r.disclaimer, (
            f"n={n}: a sampled answer must still say it is not proven")
        assert r.disclaimer_id == "sufficiency-screen-v1"


def test_the_exact_route_survives_the_http_layer():
    """A field the API drops is a field the client never sees (ISS-094)."""
    from fastapi.testclient import TestClient

    from api.gateway import app

    with TestClient(app) as client:
        resp = client.post(
            "/api/v1/sufficiency/screen",
            json={"matrix": _random_qubo(12, seed=42).tolist(),
                  "restarts": 100, "seed": 0},
            headers={"X-License-Key": "UNLIMITED-TEST-KEY-DEV",
                     "Origin": "http://localhost:3000"},
        )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["is_exact"] is True, body
    assert body["confidence_code"] == "exact_enumerated"
    assert "exact_enumerated" in body["note_codes"]
    assert body["exact_ms"] is not None
    assert "treewidth_upper_bound" in body
