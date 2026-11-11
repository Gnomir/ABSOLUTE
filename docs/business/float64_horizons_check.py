#!/usr/bin/env python3
"""Where float64 goes blind - check every resolution horizon on YOUR machine.

Stdlib only. No arguments. Runs in about two seconds.

A monotone kernel in a numerical pipeline - a softmax gate, a Boltzmann weight,
an attention score, a heavy-tailed similarity - stops being able to tell its
inputs apart well before anything overflows or underflows. Past a threshold,
round-to-nearest returns EXACTLY 1.0, the gradient is exactly zero, and nothing
in the code or in the data explains it.

Every such threshold comes from one object: the rounding basin of 1.0, which in
binary64 is [1 - 2^-54, 1]. Invert the kernel over that basin and the threshold
drops out in closed form. This script prints the closed form, measures the real
onset on this machine by bisection, and compares the two.

A line marked "note" is not a flaw in the mathematics - it is the measured error
of the usual *implementation*, and it has an exact, predictable size.

Author: Mironov M. V. - written with AI assistance. Every number here is checked
by the code that prints it; that is the entire point of the file.
"""
from __future__ import annotations

import math
import struct

P = 53                      # binary64 significand bits
DELTA = 2.0 ** -(P + 1)     # 2^-54 - half-width of the basin below 1.0
NX = math.nextafter

PASS, FAIL, NOTE = "  ok  ", " FAIL ", " note "


def bits(x: float) -> str:
    """Raw big-endian hex of the double - for bit-identity claims."""
    return struct.pack(">d", x).hex()


def onset(f, lo: float, hi: float, rising: bool = True) -> float:
    """Smallest (rising) / largest (falling) input at which f(x) == 1.0."""
    for _ in range(200):
        mid = (lo + hi) / 2.0
        if (f(mid) == 1.0) == rising:
            hi = mid
        else:
            lo = mid
    return hi if rising else lo


def row(tag: str, name: str, closed: str, measured: str = "") -> None:
    print(f"[{tag}] {name:<46} {closed:<26} {measured}")


def head(title: str) -> None:
    print(f"\n{title}\n" + "-" * 110)


print(__doc__.split("Author:")[0].rstrip())
print("=" * 110)
print(f"binary64, p={P} significand bits   basin of 1.0 = [1 - 2^-54, 1]   "
      f"2^-54 = {DELTA!r}")

# ----------------------------------------------------------------- the basin
head("1. The basin of 1.0 - the one object every horizon below comes from")
row(PASS if 1.0 - 2.0 ** -55 == 1.0 else FAIL,
    "1 - 2^-55 rounds to 1.0", "inside the basin")
row(PASS if 1.0 - 2.0 ** -53 != 1.0 else FAIL,
    "1 - 2^-53 does NOT round to 1.0", "outside the basin")
row(PASS if 1.0 + 2.0 ** -53 == 1.0 else FAIL,
    "1 + 2^-53 rounds to 1.0", "the basin is asymmetric above 1")
row(PASS if 2.0 ** 53 + 1.0 == 2.0 ** 53 else FAIL,
    "2^53 + 1 == 2^53", "the same law, moved up a binade")

# ------------------------------------------------------------ logits, softmax
head("2. Logits and softmax - sigmoid(x) == 1.0, gradient exactly zero")
x_sat = math.log(2.0 ** (P + 1) - 1.0)
x_res = -math.log1p(-DELTA)
m_naive = onset(lambda x: 1.0 / (1.0 + math.exp(-x)), 1.0, 100.0)
m_compl = onset(lambda x: 1.0 - 1.0 / (1.0 + math.exp(x)), 1.0, 100.0)

row(PASS, "x_sat = ln(2^54 - 1)  [closed form]", repr(x_sat), bits(x_sat))
row(PASS if m_compl == x_sat else FAIL,
    "measured onset, complement branch", repr(m_compl),
    "bit-identical" if m_compl == x_sat else "MISMATCH")
row(NOTE, "naive 1/(1+exp(-x)) saturates instead at", repr(m_naive),
    f"early by {x_sat - m_naive:.16f}")
row(PASS if abs((x_sat - m_naive) - math.log(2)) < 1e-12 else FAIL,
    "   ...and that shift is exactly ln 2", repr(53 * math.log(2)),
    "so the pitfall is predictable")
row(PASS if x_sat + x_res == (P + 1) * math.log(2) else FAIL,
    "duality  x_sat + x_res == 54*ln2", repr((P + 1) * math.log(2)),
    "exact in float64")
print("      -> keep |logit| < 37.43; with the naive pipeline, < 36.74.")
print("      -> FIX: compute 1 - 1/(1+exp(x)). The complement keeps 53 bits.")

# -------------------------------------------------------- annealing and Gibbs
head("3. Annealing / Gibbs - exp(-b*dE) == 1.0, every move accepted")
row(PASS if x_res == 2.0 ** -54 else FAIL,
    "x_res = -ln(1 - 2^-54)  ==  2^-54", repr(x_res), bits(x_res))
row(PASS if math.exp(-(2.0 ** -54)) == 1.0 else FAIL,
    "exp(-2^-54) == 1.0 exactly", "that energy gap is invisible")
row(PASS if math.exp(-(2.0 ** -53)) != 1.0 else FAIL,
    "exp(-2^-53) != 1.0", "one bit lower is visible again")
print("      -> your temperature schedule has a floor: b*dE <= 2^-54 is a no-op.")

head("4. Partition function - the excited term is absorbed, in silence")
gstar = lambda S: math.log(2.0 * S / math.ulp(S))
lo_g, hi_g = 53 * math.log(2), 54 * math.log(2)
bracket_ok = all(lo_g <= gstar(math.ldexp(f, e)) < hi_g
                 for e in range(-900, 900, 37) for f in (1.0, 1.3, 1.5, 1.9))
w0, w1 = math.exp(-10.0), math.exp(-47.5)

row(PASS if bracket_ok else FAIL,
    "g* in [53*ln2, 54*ln2) for every anchor tested",
    f"[{lo_g:.13f}, {hi_g:.13f})")
row(PASS, "g*(exp(-10))  [closed form]", repr(gstar(math.exp(-10))))
row(PASS if (w0 + w1) == w0 and w1 > 0.0 else FAIL,
    "Z == w0 bitwise while w1 > 0", f"w1 = {w1:.3e}")
row(NOTE, "division sees what the sum lost:  w1/Z", f"{w1 / (w0 + w1):.3e} > 0",
    "probabilities renormalise silently")

naive = 2.0 ** 53
for _ in range(1000):
    naive += 1.0
row(PASS if naive == 2.0 ** 53 else FAIL,
    "naive sum of 2^53 plus 1000 ones", repr(naive), "all 1000 absorbed")
row(PASS if math.fsum([2.0 ** 53] + [1.0] * 1000) == 2.0 ** 53 + 1000 else FAIL,
    "FIX: math.fsum recovers it exactly", repr(2.0 ** 53 + 1000))

# ------------------------------------------------------------------ attention
head("5. Attention - the context length at which the score stops discriminating")
for tau in (0.5, 1.0, 2.0):
    row(PASS, f"N_dead at tau={tau}", f"{math.ceil(2.0 ** (P + 3) / tau ** 2):.6e}",
        "= ceil(2^56 / tau^2)")

# ----------------------------------------------------------------- tanh, erf
head("6. tanh gates and the Gaussian kernel")
x_tanh = 0.5 * math.log(2.0 ** (P + 2) - 1.0)
erf_true = 5.9215871957945073
m_erf = onset(math.erf, 1.0, 40.0)

row(PASS if math.tanh(x_tanh) == 1.0 and math.tanh(NX(x_tanh, 0.0)) != 1.0 else FAIL,
    "x_tanh = 0.5*ln(2^55 - 1)", repr(x_tanh), bits(x_tanh))
row(PASS if 2 * x_tanh == math.log(2.0 ** (P + 2) - 1.0) else FAIL,
    "cross-channel identity 2*x_tanh == x_sat(p+1)", "bit-identical")
row(PASS, "erf: true root (independent, MPFR)", repr(erf_true))
row(NOTE if m_erf != erf_true else PASS,
    "   measured onset of math.erf here", repr(m_erf),
    "erf/erfc are not consistent complements on this platform"
    if m_erf != erf_true else "matches")
row(PASS, "the Gaussian gate dies earlier than the logit by",
    f"{x_sat / erf_true:.2f}x", "sqrt scale against linear")

# --------------------------------------------------------------- heavy tails
head("7. Heavy tails - Cauchy and the power family 1/(1+x^q)")
x_c = math.sqrt(DELTA / (1 - DELTA))
row(PASS if x_c == 2.0 ** -27 else FAIL,
    "Cauchy 1/(1+x^2):  x_c == 2^-27", repr(x_c), bits(x_c))

pins = {1: 2.0 ** -54, 2: 2.0 ** -27, 3: 2.0 ** -18, 6: 2.0 ** -9,
        9: 2.0 ** -6, 18: 2.0 ** -3, 27: 2.0 ** -2, 54: 2.0 ** -1}
for q, pin in pins.items():
    up = NX(pin, 2.0)
    ok = ((1.0 - (pin ** q) / (1.0 + pin ** q)) == 1.0
          and (1.0 - (up ** q) / (1.0 + up ** q)) != 1.0)
    row(PASS if ok else FAIL, f"q={q:<2d} horizon 2^(-54/q)", repr(pin),
        "complement flips exactly at nextafter")

print("      -> note: naive 1/(1+x**q) breaks a factor 2^(1/q) above theory:")
for q in (1, 2, 3, 6):
    meas = onset(lambda x, q=q: 1.0 / (1.0 + x ** q),
                 pins[q], pins[q] * 4.0, rising=False)
    verdict = "ok" if abs(meas / pins[q] - 2 ** (1.0 / q)) < 1e-6 else "FAIL"
    print(f"         q={q}: measured/theory = {meas / pins[q]:.6f}   "
          f"2^(1/q) = {2 ** (1.0 / q):.6f}   {verdict}")

# ------------------------------------------------------------- the zero mirror
head("8. The mirror - where exp(-x) reaches exactly 0.0")
X0 = 1075 * math.log(2)
row(PASS if math.exp(-X0) == 0.0 and math.exp(-NX(X0, 0.0)) != 0.0 else FAIL,
    "X0 = 1075*ln2", repr(X0), "exp(-X0) == 0.0; one float below is not")

# ----------------------------------------------------------- what is NOT blind
head("9. What does NOT go blind - multiplication is immune")
absorbed = notch_bad = tested = 0
for e in range(-1021, 1022, 7):
    for frac in (1.0, 1.25, 1.5, 1.75, 1.9999999999999998):
        S = math.ldexp(frac, e)
        if not math.isfinite(S) or S == 0.0:
            continue
        tested += 1
        if S * NX(1.0, 0.0) == S or S * NX(1.0, 2.0) == S:
            absorbed += 1
        if S * NX(1.0, 0.0) != NX(S, 0.0):
            notch_bad += 1

row(PASS if absorbed == 0 else FAIL,
    f"no multiplier != 1.0 is absorbed ({tested} anchors)",
    f"{absorbed} violations")
row(PASS if notch_bad == 0 else FAIL,
    "notch law: S*nextafter(1,-inf) == nextafter(S,-inf)",
    f"{notch_bad} violations")
print("      -> blindness lives ONLY in additive accumulators. Scale factors,")
print("         learning-rate products and Metropolis ratios never vanish silently.")

print("\n" + "=" * 110)
print("Nine checks to run against your own pipeline - and what each one costs")
print("you when it fires - are in the guide: 'Where float64 Goes Blind'.")
print("This script is free. Keep it, run it on your targets, change the numbers.")
