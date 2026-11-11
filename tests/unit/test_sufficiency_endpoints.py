# -*- coding: utf-8 -*-
"""Endpoint tests for the Classical Sufficiency Screen (level 2).

Three things are asserted here that the core-module tests cannot cover,
because each is a property of the HTTP layer rather than of the algorithm:

1. The route is actually reachable and the license middleware knows its
   prefix. ISS-090 is the fourth time in this repo that a new route shipped
   with `_gate_free_tier()` and a prefix the middleware had never heard of,
   which turns a valid X-License-Key into a 402. The class guard lives in
   tests/unit/test_license_path_registration.py; the live consequence is
   pinned here.

2. The response still carries no verdict after serialisation. The core tests
   assert this on the dataclass; a response model is a second, independent
   place where a field could be added, so the forbidden-vocabulary check is
   repeated against the real JSON body.

3. The hard regime is reachable over HTTP and is labelled honestly. A planted
   instance whose optimum is proven by construction is sent through the
   endpoint, and the response must report 'weak' and must never claim an
   energy below the proven optimum.
"""
import math
import sys
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from api.gateway import app                                      # noqa: E402
from api.middleware.license_checker import (                     # noqa: E402
    _OPTIONAL_LICENSE_PATHS,
)

# CSRF protection requires a same-origin hint; the key is the documented dev
# key from docs/TESTING.md.
HEADERS = {
    "Origin": "http://localhost:3000",
    "Referer": "http://localhost:3000/",
    "X-License-Key": "UNLIMITED-TEST-KEY-DEV",
}

SCREEN = "/api/v1/sufficiency/screen"
CAPS = "/api/v1/sufficiency/capabilities"

FORBIDDEN = ("quantum", "entangle", "feynman", "verdict", "advantage",
             "required", "qubit")


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def _easy_qubo(n=6):
    """Diagonal +2, off-diagonal -1: all-ones is optimal at 2n - n(n-1)."""
    return [[2.0 if i == j else -1.0 for j in range(n)] for i in range(n)]


def _planted(n, alpha, seed):
    """QUBO whose global optimum is proven by construction, = -(1^T A 1).

    Same construction as experiments/eni_validation/calibrate_confidence.py:
    W is orthogonalised against the planted spin vector, so ||W^T s||^2 is
    zero there and non-negative everywhere, making the minimum exact.
    """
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


class TestReachability:
    """ISS-090: the route exists AND the license middleware knows its prefix."""

    def test_capabilities_responds(self, client):
        assert client.get(CAPS).status_code == 200

    def test_prefix_is_registered_with_the_license_middleware(self):
        # Without this the middleware returns before setting
        # request.state.license and every caller gets 402, key or no key.
        assert "/api/v1/sufficiency" in _OPTIONAL_LICENSE_PATHS

    def test_screen_accepts_a_valid_licensed_request(self, client):
        r = client.post(SCREEN, json={"matrix": _easy_qubo(), "restarts": 50},
                        headers=HEADERS)
        assert r.status_code == 200, (
            f"got {r.status_code}: {r.text[:300]}. A 402 here means the "
            f"prefix fell out of _OPTIONAL_LICENSE_PATHS again (ISS-090).")

    def test_works_without_a_browser_origin(self, client):
        """ISS-093, and this test USED to assert the opposite.

        It was written asserting 403 without Origin/Referer, on the reasonable
        reading that CSRF protection should apply. Then the real `aqoe
        sufficiency` command was run against the deployed container and got
        exactly that 403 on its first call -- because a command-line client has
        no browser origin to send, and never will. The endpoint authenticates
        by X-License-Key, which a cross-origin attacker cannot set, so the
        CSRF check buys nothing here and costs every non-browser client.
        /api/v1/sufficiency is therefore listed in `_EXEMPT_PATHS`
        (api/middleware/csrf_protection.py), alongside every sibling
        X-License-Key route -- /api/v1/dialogue carries the same note from
        K-123/K-125 after the same discovery.

        Per docs/WORK_DISCIPLINE.md Principle 6, the old assertion is replaced
        here rather than used as grounds to revert the fix: a test pinning the
        buggy behaviour is not evidence that the behaviour was right.
        """
        r = client.post(SCREEN, json={"matrix": _easy_qubo(), "restarts": 20},
                        headers={"X-License-Key": "UNLIMITED-TEST-KEY-DEV"})
        assert r.status_code == 200, (
            f"got {r.status_code}: a CLI or SDK client sends no Origin, so a "
            f"403 here means the prefix fell out of _EXEMPT_PATHS (ISS-093)")

    def test_prefix_is_exempt_from_csrf(self):
        from api.middleware.csrf_protection import _EXEMPT_PATHS
        assert "/api/v1/sufficiency" in _EXEMPT_PATHS


class TestMeasurementOverHttp:
    def test_easy_instance_is_solved_and_called_strong(self, client):
        n = 6
        r = client.post(SCREEN, json={"matrix": _easy_qubo(n), "restarts": 300},
                        headers=HEADERS)
        assert r.status_code == 200
        d = r.json()
        # all-ones: n diagonal terms of +2, n*(n-1) off-diagonal of -1
        expected = 2.0 * n - float(n * (n - 1))
        assert d["best_energy"] == pytest.approx(expected, abs=1e-9)
        assert d["best_solution"] == [1] * n
        assert d["optimum_confidence"] == "strong"
        assert 0.0 < d["hit_fraction"] <= 1.0

    def test_derived_numbers_are_self_consistent(self, client):
        r = client.post(SCREEN, json={"matrix": _easy_qubo(8), "restarts": 120},
                        headers=HEADERS)
        d = r.json()
        assert d["restarts"] == 120
        assert d["expected_restarts"] == pytest.approx(
            1.0 / d["hit_fraction"], rel=1e-9)
        if d["hit_fraction"] < 1.0:
            want = math.ceil(math.log(0.01) / math.log(1.0 - d["hit_fraction"]))
            assert d["restarts_for_99pct"] == want
        assert d["projected_ms_for_99pct"] == pytest.approx(
            d["ms_per_restart"] * d["restarts_for_99pct"], rel=1e-6)

    def test_seed_makes_the_response_reproducible(self, client):
        body = {"matrix": _easy_qubo(10), "restarts": 60, "seed": 7}
        a = client.post(SCREEN, json=body, headers=HEADERS).json()
        b = client.post(SCREEN, json=body, headers=HEADERS).json()
        for k in ("best_energy", "hit_fraction", "distinct_local_optima",
                  "best_solution", "restarts_for_99pct"):
            assert a[k] == b[k], f"{k} is not reproducible under a fixed seed"


class TestNoVerdictInTheResponse:
    def test_no_response_field_names_a_verdict(self, client):
        r = client.post(SCREEN, json={"matrix": _easy_qubo(), "restarts": 20},
                        headers=HEADERS)
        offenders = [k for k in r.json()
                     if any(w in k.lower() for w in FORBIDDEN)]
        assert not offenders, (
            f"these response fields reintroduce verdict vocabulary: "
            f"{offenders}. The screen reports measurements; ISS-087/088 "
            f"measured that an index-plus-verdict does not predict hardness.")

    def test_disclaimer_travels_in_the_payload(self, client):
        """ISS-101: which of the two statements comes back must match the
        answer. n=6 is enumerated, so denying a proof here would contradict
        the very number in the same payload; n=40 is sampled and must deny it.
        """
        small = client.post(SCREEN,
                            json={"matrix": _easy_qubo(), "restarts": 20},
                            headers=HEADERS).json()
        assert small["is_exact"] is True
        assert "not a proven global optimum" not in small["disclaimer"]
        assert "proven global optimum" in small["disclaimer"]
        assert "quantum-advantage" in small["disclaimer"]      # as a denial

        big = client.post(SCREEN,
                          json={"matrix": _easy_qubo(40), "restarts": 20},
                          headers=HEADERS).json()
        assert big["is_exact"] is False
        assert "not a proven global optimum" in big["disclaimer"]
        assert "quantum-advantage" in big["disclaimer"]

    def test_basis_states_the_callers_own_matrix_was_used(self, client):
        """ISS-085: the ENO-backed fields analyse a synthesised archetype."""
        d = client.post(SCREEN, json={"matrix": _easy_qubo(6), "restarts": 20},
                        headers=HEADERS).json()
        assert "6 variables" in d["basis"]
        assert "supplied in this request" in d["basis"]


class TestFailureRegimeOverHttp:
    def test_planted_hard_instance_is_labelled_weak_and_never_overclaims(
            self, client):
        Q, optimum = _planted(60, 0.5, 3)
        r = client.post(SCREEN, json={"matrix": Q, "restarts": 300},
                        headers=HEADERS)
        assert r.status_code == 200
        d = r.json()
        scale = max(abs(optimum), 1.0)
        assert d["best_energy"] >= optimum - 1e-6 * scale, (
            "reported an energy below a provably optimal value - this is the "
            "ISS-071 class of defect")
        assert d["optimum_confidence"] == "weak", (
            f"n=60 alpha=0.5 is the measured failure regime (61% miss rate); "
            f"the label must warn, got {d['optimum_confidence']!r}")
        assert d["notes"], "the failure regime must announce itself in notes"

    def test_resolution_ceiling_is_announced_as_a_lower_bound(self, client):
        Q, _ = _planted(60, 0.5, 3)
        d = client.post(SCREEN, json={"matrix": Q, "restarts": 300},
                        headers=HEADERS).json()
        if d["distinct_local_optima"] >= d["restarts"]:
            joined = " ".join(d["notes"]).lower()
            assert "lower bound" in joined, (
                "distinct_local_optima saturated at the restart count and the "
                "response did not say it is a lower bound")


class TestInputValidation:
    @pytest.mark.parametrize("body,why", [
        ({"matrix": [[1.0, 2.0]]}, "non-square"),
        ({"matrix": [[1.0], [2.0, 3.0]]}, "ragged"),
        ({"matrix": []}, "empty"),
        ({"matrix": [[1.0]], "restarts": 5000}, "restarts over the cap"),
        ({"matrix": [[1.0]], "restarts": 0}, "restarts below 1"),
        ({"matrix": [[1.0]], "seed": -1}, "negative seed"),
    ])
    def test_malformed_input_is_rejected(self, client, body, why):
        r = client.post(SCREEN, json=body, headers=HEADERS)
        assert r.status_code == 422, f"{why} was accepted: {r.status_code}"

    def test_non_finite_entries_are_rejected(self, client):
        """json.loads accepts the NaN literal, so this does reach the model."""
        r = client.post(SCREEN, content=b'{"matrix": [[NaN]]}',
                        headers={**HEADERS,
                                 "Content-Type": "application/json"})
        assert r.status_code == 422

    def test_matrix_larger_than_the_cap_is_rejected(self, client):
        big = [[0.0] * 257 for _ in range(257)]
        r = client.post(SCREEN, json={"matrix": big}, headers=HEADERS)
        assert r.status_code == 422


class TestCapabilitiesHonesty:
    def test_capabilities_lists_what_it_refuses_to_claim(self, client):
        d = client.get(CAPS).json()
        joined = " ".join(d["does_not_return"]).lower()
        assert "verdict" in joined
        assert "quantum" in joined
        assert "global optimum" in joined

    def test_capabilities_admits_the_unbounded_strong_label(self, client):
        d = client.get(CAPS).json()
        assert "unbounded" in d["confidence_levels"]["strong"].lower(), (
            "'strong' never appeared in the failure regime, so its error rate "
            "is unbounded rather than measured - that must be stated")

    def test_capabilities_names_the_benchmarks_it_was_not_run_on(self, client):
        d = client.get(CAPS).json()
        assert "QPLIB" in d["limits"]["not_validated_on"]

    def test_measured_cost_carries_its_conditions(self, client):
        """P6: a performance number without conditions is not comparable."""
        cond = client.get(CAPS).json()["measured_cost"]["conditions"]
        assert "numpy" in cond and "not controlled" in cond


class TestMachineReadableCodesOverHttp:
    """ISS-094: the Ukrainian UI renders by code, so the codes must ship.

    The page at medicine-portal/app/(dashboard)/sufficiency renders every
    conditional sentence through lib/sufficiency-text.ts, keyed on these
    fields. If one stops being serialised the UI silently falls back to the
    English prose -- which is exactly the level-4 defect this closes, so the
    contract is pinned here rather than only in the core tests.
    """

    def test_codes_are_serialised(self, client):
        d = client.post(SCREEN, json={"matrix": _easy_qubo(), "restarts": 50},
                        headers=HEADERS).json()
        for key in ("confidence_code", "note_codes", "disclaimer_id", "hits",
                    "seed"):
            assert key in d, f"{key} is missing from the response body"

    def test_notes_and_codes_stay_paired_through_the_response_model(self,
                                                                    client):
        Q, _ = _planted(60, 0.5, 3)
        d = client.post(SCREEN, json={"matrix": Q, "restarts": 300},
                        headers=HEADERS).json()
        assert len(d["note_codes"]) == len(d["notes"]) >= 1
        assert "distinct_at_ceiling" in d["note_codes"], d["note_codes"]
        assert d["confidence_code"] == "sparse"

    def test_hits_matches_hit_fraction(self, client):
        d = client.post(SCREEN, json={"matrix": _easy_qubo(8), "restarts": 120},
                        headers=HEADERS).json()
        assert d["hits"] == pytest.approx(
            d["hit_fraction"] * d["restarts"], abs=1e-9)

    def test_seed_is_echoed_so_basis_can_be_rebuilt_client_side(self, client):
        """The UI prints the seed of THIS measurement, not of its form state."""
        d = client.post(SCREEN,
                        json={"matrix": _easy_qubo(), "restarts": 20,
                              "seed": 4242},
                        headers=HEADERS).json()
        assert d["seed"] == 4242
        assert "seed 4242" in d["basis"]

    def test_disclaimer_id_matches_the_translated_one(self, client):
        """A bump here without a translation shows English on a Ukrainian UI.

        medicine-portal/lib/sufficiency-text.ts holds UA_DISCLAIMERS keyed on
        this exact string; its own test asserts the key exists.
        """
        d = client.get(CAPS).json()
        # Both ids are advertised, because the service has two answer kinds
        # since ISS-101 and a client must be able to translate either.
        assert d["disclaimer_id"] == "sufficiency-screen-v1"
        assert d["disclaimer_exact_id"] == "sufficiency-screen-exact-v1"

        exact = client.post(SCREEN, json={"matrix": _easy_qubo()},
                            headers=HEADERS).json()
        assert exact["disclaimer_id"] == d["disclaimer_exact_id"]
        assert exact["disclaimer"] == d["disclaimer_exact"]

        sampled = client.post(SCREEN, json={"matrix": _easy_qubo(40)},
                              headers=HEADERS).json()
        assert sampled["disclaimer_id"] == d["disclaimer_id"]
        assert sampled["disclaimer"] == d["disclaimer"]

    def test_capabilities_advertises_the_code_fields(self, client):
        returns = client.get(CAPS).json()["returns"]
        for key in ("confidence_code", "note_codes", "disclaimer_id"):
            assert key in returns, f"{key} is returned but not advertised"
