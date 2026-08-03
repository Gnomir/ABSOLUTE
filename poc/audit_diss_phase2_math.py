# -*- coding: utf-8 -*-
"""Dissertation audit Phase 2: math checks.

1) Does compute_p_fail_log2 (log_scalar_regime) match reality (slope -N vs -N/2)?
2) Is theta = pi/(4*floor(sqrt(N))) "equivalent" to arcsin(1/sqrt(N)) (Diss 3.3)?
"""
import math
import sys

import mpmath as mp

sys.path.insert(0, r"d:\A.B.S.O.L.U.T.E")

from core.log_scalar_regime import compute_p_fail_log2, compute_theta_dispatch
from core.amplitude_manifold import AmplitudeManifold

mp.mp.dps = 60

print("=== 1) log2(P_fail) slope check (eps=0.3, M=1) ===")
print(f"{'N':>5} {'code(regime)':>14} {'manifold':>14} {'exact(mpmath)':>16} {'diss 2+2lg|e|-N':>16}")
eps = 0.3
for n in (60, 80, 100, 120, 200, 400, 800):
    code_val = compute_p_fail_log2(n, eps, 1.0)
    man_val = AmplitudeManifold().missing_pi_log2_pfail.__doc__ and None
    # exact: theta = arcsin(sqrt(1/2^n)); pfail = sin^2(2*eps*theta)
    theta = mp.asin(mp.sqrt(mp.mpf(1) / mp.power(2, n)))
    pfail = mp.sin(2 * eps * theta) ** 2
    exact = float(mp.log(pfail, 2))
    diss = 2.0 + 2.0 * math.log2(abs(eps)) - n
    print(f"{n:>5} {code_val:>14.2f} {'':>14} {exact:>16.2f} {diss:>16.2f}")

print()
print("=== manifold.missing_pi_log2_pfail (auto-eps) vs exact for same eps path ===")
m = AmplitudeManifold()
for n in (60, 100, 200, 400):
    lt = m.compute_log_theta(n)
    e = m.compute_epsilon(n, lt)
    man_val = m.missing_pi_log2_pfail(n)
    theta = mp.asin(mp.sqrt(mp.mpf(1) / mp.power(2, n)))
    pfail = mp.sin(2 * mp.mpf(e) * theta) ** 2 if e != 0 else mp.mpf(0)
    exact = float(mp.log(pfail, 2)) if pfail > 0 else float("-inf")
    print(f"N={n:>4} eps={e:+.6f} manifold={man_val:>12.2f} exact={exact:>12.2f}")

print()
print("=== 2) theta forms: pi/(4*floor(sqrt(N))) vs arcsin(1/sqrt(N)) ===")
print(f"{'N':>10} {'pi/(4*fsq)':>14} {'arcsin':>14} {'ratio':>8}")
for N in (4, 16, 100, 1024, 10**6):
    fsq = max(1, math.floor(math.sqrt(N)))
    t1 = math.pi / (4.0 * fsq)
    t2 = math.asin(1.0 / math.sqrt(N))
    print(f"{N:>10} {t1:>14.6e} {t2:>14.6e} {t1/t2:>8.4f}")
print("ratio -> pi/4 = 0.7854 (NOT equivalent; proportional only)")
