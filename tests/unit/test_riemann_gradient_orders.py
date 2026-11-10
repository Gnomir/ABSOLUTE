# -*- coding: utf-8 -*-
"""Guard: each Taylor order must really have its order of accuracy (ISS-077).

`RiemannSphereAtlas._chart2_taylor_gradient(taylor_order=2)` read

    8εθ² - (32/3)ε³θ⁴

where the derivation gives 64/3. With u = 4εθ:

    ∂P_fail/∂ε = 2θ·sin(u) = 2θ·(u - u³/6 + O(u⁵))
               = 8εθ² - 2θ·64ε³θ³/6
               = 8εθ² - (64/3)ε³θ⁴

Half the coefficient removes half the leading error, so the result still
decayed as O(ε³) -- the same order as the first-order formula, just with a
smaller constant. It was a second-order expansion in name only. Measured at
θ = 0.5 against the exact closed form:

    ε       first order   32/3 (was)   64/3 (correct)
    1e-2    1.333e-06     6.666e-07    2.667e-11
    1e-3    1.333e-09     6.667e-10    2.667e-16
    1e-1    1.331e-03     6.640e-04    2.664e-06

Nothing caught it, because the only test touching this function asserted the
pre-May-2026 formula (16εθ²) and so was failing for an unrelated reason --
its red said nothing about the coefficient.

A fixed tolerance would not have caught it either: 6.67e-7 at ε = 1e-2 looks
small on its own. What distinguishes a real second-order expansion is how
the error SCALES, so that is what is asserted here. Halving ε must cut the
first-order error ~8x (ε³) and the second-order error ~32x (ε⁵).
"""

import math
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from core.riemann_sphere import RiemannSphereAtlas

THETA = 0.5


def _exact(epsilon: float, theta: float = THETA) -> float:
    """The closed form both charts approximate: ∂sin²(2εθ)/∂ε = 2θ·sin(4εθ)."""
    return 2.0 * theta * math.sin(4.0 * epsilon * theta)


def test_chart1_is_the_exact_closed_form():
    """Chart 1 claims to be exact, so it must match to machine precision."""
    atlas = RiemannSphereAtlas()
    for epsilon in (1e-6, 1e-3, 1e-2, 0.1, 0.25, 0.5):
        got = atlas._chart1_standard_gradient(epsilon, THETA)
        assert got == pytest.approx(_exact(epsilon), rel=1e-15, abs=1e-18), (
            f"ε={epsilon}: chart 1 is documented as exact but differs"
        )


@pytest.mark.parametrize("order,expected_ratio", [(1, 8.0), (2, 32.0)])
def test_taylor_error_decays_at_the_claimed_order(order, expected_ratio):
    """Error ~ ε^(2k+1): halving ε must cut it by 2^(2k+1).

    order 1 -> O(ε³) -> ratio 8;  order 2 -> O(ε⁵) -> ratio 32.
    """
    atlas = RiemannSphereAtlas(taylor_order=order)

    def err(epsilon):
        return abs(atlas._chart2_taylor_gradient(epsilon, THETA)
                   - _exact(epsilon))

    # ε small enough that float64 still resolves the error, large enough that
    # the truncation term dominates rounding.
    e_hi, e_lo = 2e-2, 1e-2
    hi, lo = err(e_hi), err(e_lo)
    assert lo > 0.0, "error underflowed; pick a larger ε for this check"
    ratio = hi / lo
    assert ratio == pytest.approx(expected_ratio, rel=0.15), (
        f"taylor_order={order} decays as ratio {ratio:.2f} between "
        f"ε={e_hi} and ε={e_lo}; order {order} requires ~{expected_ratio} "
        f"(a wrong coefficient keeps the lower order's scaling — ISS-077)"
    )


def test_second_order_is_actually_better_than_first():
    """Not "a bit better" — orders of magnitude, or it is not second order."""
    first = RiemannSphereAtlas(taylor_order=1)
    second = RiemannSphereAtlas(taylor_order=2)
    for epsilon in (1e-2, 1e-3):
        e1 = abs(first._chart2_taylor_gradient(epsilon, THETA)
                 - _exact(epsilon))
        e2 = abs(second._chart2_taylor_gradient(epsilon, THETA)
                 - _exact(epsilon))
        assert e2 * 1000.0 < e1, (
            f"ε={epsilon}: second order error {e2:.3e} vs first order "
            f"{e1:.3e} — under 1000x is the 32/3 signature (ISS-077)"
        )


def test_colab_copy_agrees_with_core():
    """ABSOLUTE_COLAB carries its own copy of this module.

    Two copies of one derivation is how ISS-071 happened, so while both
    exist they must at least agree bit-for-bit.
    """
    import importlib.util

    path = PROJECT_ROOT / "ABSOLUTE_COLAB/core/riemann_sphere.py"
    if not path.exists():
        pytest.skip("no Colab copy in this checkout")
    spec = importlib.util.spec_from_file_location("_colab_riemann", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    for order in (1, 2):
        a = RiemannSphereAtlas(taylor_order=order)
        b = module.RiemannSphereAtlas(taylor_order=order)
        for epsilon in (1e-8, 1e-3, 1e-2, 0.1):
            assert (a._chart2_taylor_gradient(epsilon, THETA)
                    == b._chart2_taylor_gradient(epsilon, THETA)), (
                f"order={order}, ε={epsilon}: the Colab copy of "
                f"riemann_sphere.py has drifted from core/"
            )
