# Where float64 Goes Blind

### Resolution horizons in softmax, attention and annealing — exact thresholds, and a script that checks every one of them on your machine

**Mironov M. V.**
*Written with AI assistance. Every number in this guide is produced by the
companion script `float64_horizons_check.py`, which is free and included — run
it before you believe anything here.*

Draft, §1–§4. Version 0.1, 11 November 2026.

---

## Before you start

This guide is for one specific kind of bug.

You are in the right place if you have seen any of these, and found nothing
wrong in your code or your data:

- logits grew, and the loss stopped moving — the gradient is not small, it is
  **exactly** zero;
- a two-way softmax became hard one-hot and stayed there;
- simulated annealing began accepting every move regardless of the energy gap;
- a partition function stopped changing when you added more excited states;
- attention stopped discriminating at long context, with no NaN and no overflow;
- you swapped a sigmoid gate for a Gaussian one and lost resolution immediately;
- two mathematically identical expressions disagreed, and the "wrong" one was
  the one written the obvious way.

Every one of those has the same cause, and the cause is not imprecision.
Floating point did not get the answer approximately wrong. It got a **different
question exactly right**, and then told you nothing about the substitution.

There is a closed-form threshold for each of these channels. You can compute it
for your own kernel in one line. That is what this guide is.

### What this guide is not

It is not an introduction to floating-point arithmetic, and it is not a
numerical-methods course. It covers one defect class, completely. If you want
Goldberg's *What Every Computer Scientist Should Know About Floating-Point
Arithmetic*, read that — it is free and excellent, and it does not contain the
thresholds below.

### How to read it

Every section has the same shape: the symptom you recognise, the mechanism, the
threshold in closed form, the number measured on a real machine, the fix, and
what it costs you if you skip the fix. Nothing is asserted that the script does
not check.

All numbers are binary64 (IEEE 754 double, `p = 53` significand bits) under the
default rounding mode, round-to-nearest-ties-to-even. Where a number depends on
the platform's math library rather than on the format, it is marked as such and
the platform is named.

---

## §1. The basin of 1.0

> **The one object.** Every threshold in this guide is the same fact seen
> through a different function.

### The mechanism

Round-to-nearest does not map reals to nearby floats loosely. It partitions the
real line into exact intervals, one per float, and the interval belonging to
`1.0` has an exact, asymmetric width.

Below `1.0`, the neighbouring float is `1 − 2⁻⁵³`. The midpoint between them is
`1 − 2⁻⁵⁴`. A tie is resolved to the candidate with the even significand, and
between `1 − 2⁻⁵³` (odd) and `1.0` (all-zero significand, even), that is `1.0`.
So the tie itself is absorbed:

```
every real x with  1 − 2⁻⁵⁴ ≤ x ≤ 1   rounds to exactly 1.0
```

Above `1.0` the exponent steps up, the spacing doubles, and the basin is twice
as wide: the next float is `1 + 2⁻⁵²`, the midpoint is `1 + 2⁻⁵³`, and that tie
also lands on `1.0`. The full absorption basin of `1.0` is therefore

```
[ 1 − 2⁻⁵⁴ ,  1 + 2⁻⁵³ ]        2⁻⁵⁴ = 5.551115123125783e-17
```

Kernels that approach `1.0` from below only ever see the left half. That half —
width `2⁻⁵⁴` — is the object this whole guide is about. Call it `δ`.

### The inversion

Let `φ` be any continuous, strictly decreasing function with `φ(0) = 1`: a
Boltzmann weight `e^(−βΔE)`, a Cauchy similarity `1/(1+x²)`, an attention
score, whatever your pipeline uses. Then

```
fl( φ(x) ) == 1.0     ⟺     φ(x) ≥ 1 − δ     ⟺     x ≤ φ⁻¹(1 − δ)
```

That last quantity is the **resolution horizon**:

```
x_res = φ⁻¹( 1 − 2⁻⁵⁴ )
```

Below the horizon your kernel returns the bit pattern `1.0` for every input and
carries **zero** discriminating bits. Not few. Zero. Two different inputs are
indistinguishable in the output, so anything downstream — a comparison, a
gradient, an acceptance test — is reading a constant.

For a kernel that *rises* to `1.0`, such as a sigmoid, the same inversion
applies to the complement and the inequality flips. That case is §2.

This is the entire method. Every later section is one substitution into that
one formula.

### Verified

```
[  ok  ] 1 - 2^-55 rounds to 1.0                 inside the basin
[  ok  ] 1 - 2^-53 does NOT round to 1.0         outside the basin
[  ok  ] 1 + 2^-53 rounds to 1.0                 the basin is asymmetric above 1
[  ok  ] 2^53 + 1 == 2^53                        the same law, moved up a binade
```

That last line is the famous one, and it is worth noticing that it is not a
separate curiosity. `2⁵³ + 1 == 2⁵³` is the absorption basin of `2⁵³` — the same
geometry, scaled by the exponent. The basin exists around **every** float, and
§7 of the full guide uses that to explain why a partition function freezes.

### Why this is good news

An approximation error would be a fog: you would not know how much you had
lost. This is not fog. It is a hard edge at a computable place. You can derive
the edge for your own kernel in one line of algebra, print it, and keep your
inputs on the right side of it.

---

## §2. Logits and softmax

> **Symptom.** Loss plateaus with no NaN, no overflow, and a gradient of
> exactly `0.0`. A two-way softmax is pinned at `1.0 / 0.0`. Raising the
> learning rate does nothing, because there is nothing to descend.

### The mechanism

The logistic gate `σ(x) = 1/(1 + e^(−x))` rises to `1.0` and never reaches it in
exact arithmetic. In float64 it reaches it at a specific, finite input.

Use the complement, `1 − σ(x) = 1/(1 + eˣ)`, which decreases to zero. By §1:

```
fl( σ(x) ) == 1.0
  ⟺  σ(x) ≥ 1 − δ
  ⟺  1/(1 + eˣ) ≤ δ = 2⁻⁵⁴
  ⟺  eˣ ≥ 2⁵⁴ − 1
  ⟺  x ≥ ln(2⁵⁴ − 1)
```

### The threshold

```
x_sat = ln(2⁵⁴ − 1) = 37.42994775023705
```

It is worth seeing why that is the same float as `54·ln 2`. Exactly,
`ln(2⁵⁴ − 1) = 54 ln 2 + ln(1 − 2⁻⁵⁴) = 54 ln 2 − 2⁻⁵⁴ + O(2⁻¹⁰⁸)`. The
correction `2⁻⁵⁴ ≈ 5.6·10⁻¹⁷` is 64 times smaller than half an ulp at
`37.43` (`2⁻⁴⁸ ≈ 3.6·10⁻¹⁵`), so both expressions round to the same double:
`4042b708872320e2`.

### What it costs you

For a two-logit softmax with difference `Δ`, the top weight is `σ(Δ)`. At
`Δ ≥ 37.43` the representation is **provably** one-hot: the top weight is
exactly `1.0`, the other exactly `0.0`, and the gradient of the softmax with
respect to either logit is exactly zero. The model cannot be told which
direction to move, because the number that would have told it has been rounded
away. No amount of learning-rate tuning recovers information that is not in the
bits.

**Rule.** Keep `|logit| < 37.43`. In practice keep `|logit| ≤ 20`, which leaves
about 17 of headroom for whatever the next layer does to the scale — and see
§3, because if you compute the gate the obvious way your real budget is smaller
than 37.43 and you have not been told.

### The conservation law (useful intuition)

The Boltzmann channel has its own horizon, `x_res = −ln(1 − 2⁻⁵⁴)`, derived in
§5. The two are not independent:

```
x_sat + x_res = 54 · ln 2          exact in float64
```

The sum of the two horizons is a constant set by the significand budget. Every
bit of precision that widens the dead zone of the decaying channel is a bit the
rising channel no longer needs. There is one budget, spent in two directions.

### Verified

```
[  ok  ] x_sat = ln(2^54 - 1)  [closed form]   37.42994775023705   4042b708872320e2
[  ok  ] measured onset, complement branch     37.42994775023705   bit-identical
[  ok  ] duality  x_sat + x_res == 54*ln2      37.42994775023705   exact in float64
```

The second line is the measured result of bisecting a real implementation on a
real machine, not a restatement of the first. They agree to the bit.

---

## §3. The trap: your sigmoid dies earlier than the theorem says

> **Symptom.** You respected the `37.43` bound and still lost the gradient.
> Or: two algebraically identical forms of the same gate disagree about where
> saturation begins, and the one written the obvious way is the pessimistic one.

### The mechanism

Compute the gate the way everyone writes it:

```python
sigma = 1.0 / (1.0 + math.exp(-x))
```

The intermediate `1.0 + e^(−x)` is itself a rounded addition — and from §1, the
basin **above** `1.0` has width `2⁻⁵³`, twice the basin below. So

```
fl(1 + v) == 1.0   as soon as   v ≤ 2⁻⁵³
```

which happens at `e^(−x) ≤ 2⁻⁵³`, that is `x ≥ 53 ln 2`. Once the denominator
rounds to exactly `1.0`, the division returns exactly `1.0`, and the gate is
saturated — one whole binary place before the value itself would have been
absorbed.

### The threshold, and its exact size

```
naive pipeline saturates at   53 · ln 2 = 36.7368005696771
theorem says                  54 · ln 2 − 2⁻⁵⁴ ≈ 37.42994775023705
shortfall                     exactly ln 2 ≈ 0.6931471805599453
```

This is the important part: the error is **not** a vague "implementations are
worse than theory". It is an additive `ln 2`, derivable in advance, because the
doubling of the basin width becomes a factor of 2 inside a logarithm.

Measured by bisection on a real machine:

```
[ note ] naive 1/(1+exp(-x)) saturates instead at   36.73680056967711   early by 0.6931471805599401
[  ok  ]    ...and that shift is exactly ln 2       36.7368005696771    so the pitfall is predictable
```

Agreement with the prediction to 1 ulp.

So the usable logit range you actually have, if you compute the gate the obvious
way, is `36.74`, not `37.43`. You lost `0.69` to the shape of an expression.

### The same law in other channels

This is not a quirk of the sigmoid. For the power family `φ_q(x) = 1/(1 + x^q)`
the theoretical horizon is `≈ 2^(−54/q)`, while the naive pipeline
`1.0/(1.0 + x**q)` breaks when `x^q ≤ 2⁻⁵³`, that is at `2^(−53/q)`. The ratio is
therefore exactly `2^(1/q)` — a *multiplicative* factor where the logit channel
had an *additive* shift, because the complement grows like `x^q` rather than
exponentially:

```
q=1: measured/theory = 2.000000   2^(1/q) = 2.000000   ok
q=2: measured/theory = 1.414214   2^(1/q) = 1.414214   ok
q=3: measured/theory = 1.259921   2^(1/q) = 1.259921   ok
q=6: measured/theory = 1.122462   2^(1/q) = 1.122462   ok
```

The `ln 2` of the logit channel and the `√2` of the Cauchy channel are one law,
seen twice. Once you know it, you can predict the instrument error for a kernel
you have never measured.

### What to take from this section

Two expressions that are equal over the reals are not interchangeable in
float64, and the difference is not noise — it has a closed form. When you read
a bound like "keep logits under 37.43", the number is a property of the
*format*. What your code actually gets is a property of **how you wrote the
expression**, and that is the number you need.

---

## §4. The way out: compute the complement

> One line. It returns the `0.69` from §3 and, more importantly, returns 53 bits
> of resolution in the region where the direct form has none.

### The fix

```python
# instead of
sigma = 1.0 / (1.0 + math.exp(-x))          # saturates at 36.74

# write
sigma = 1.0 - 1.0 / (1.0 + math.exp(x))     # saturates at 37.43, bit-exact
```

Measured onset of the second form: `37.42994775023705` — bit-identical to the
closed form of §2. The instrument now reads the theorem exactly.

### Why it works, and why it matters more than the 0.69

As `σ(x) → 1`, the informative quantity is not `σ` but `1 − σ`. Near `1.0` the
float grid is coarse in absolute terms — spacing `2⁻⁵²` — so `σ` has almost no
room left to express a difference. But `1 − σ(x) = 1/(1 + eˣ)` is a small normal
number, around `10⁻¹⁷`, and small normal numbers have their **full** 53-bit
significand, with their own exponent. The same information that cannot fit next
to `1.0` fits comfortably next to `10⁻¹⁷`.

So this is not a trick to win a fraction of range. It is a change of
representation that moves your quantity from a region of the float grid with
no resolution into a region with all of it.

**The general rule, which recurs in every later section:** where a value
saturates toward `1.0`, carry its complement. Store it, compare it, propagate it.
Convert to the direct form only at the last moment, for display.

Concretely, elsewhere in the same pattern:

- carry `P_fail`, not `P_success`, when `P_success → 1`;
- carry `log` weights, not weights, when the Boltzmann factor saturates (§5);
- carry `sin²`, not `cos²`, when the cosine of a small angle rounds to `1.0`;
- carry the *gap* between the top two logits, not the top softmax weight.

### When the complement does not save you

The complement works when the two branches of your implementation really are
complements of each other near `1.0`. That is a property of the math library,
not of the mathematics, and it is not always true. Measured on this machine:

```
[  ok  ] erf: true root (independent, MPFR)       5.921587195794507
[ note ]    measured onset of math.erf here       5.84   erf/erfc are not consistent complements on this platform
```

The true saturation root for `erf` is `5.921587195794507`. But `math.erf`
returns exactly `1.0` already at `5.84`, where `erfc(5.84) = 1.47·10⁻¹⁶
= 2.65 · 2⁻⁵⁴` is still comfortably **above** the basin edge — so on this C
runtime the `erf` and `erfc` branches do not agree about where `1.0` begins.
The theorem is exact; the pair of library functions is not a consistent pair.

**Therefore:** derive the horizon, then measure your platform, then compare. Do
not assume your standard library implements the complement you reasoned about.
That is what the companion script's bisection is for, and why the measured
column exists next to the closed-form column on every line.

### Your own kernel, in four steps

1. Write your kernel as `φ` with `φ(0) = 1`, decreasing (use the complement if
   it rises).
2. Solve `φ(x) = 1 − 2⁻⁵⁴` for `x`. That is `x_res`, the closed form.
3. Bisect the real implementation for the input at which it first returns
   exactly `1.0`. That is the measured onset.
4. Compare. If they differ, the *size* of the difference identifies which
   pipeline form you are in — an additive `ln 2` for an exponential complement,
   a multiplicative `2^(1/q)` for a polynomial one. Then fix the expression,
   not the tolerance.

Step 4 is the whole discipline of this guide: a disagreement between theory and
instrument is not a reason to loosen a tolerance. It is a measurement of your
own pipeline, and it has an exact value.

---

*§5 Annealing and Gibbs · §6 The partition function · §7 "Division sees what the
sum lost" · §8 Fixing the sum · §9 Attention and the dead context length ·
§10 tanh gates · §11 The Gaussian kernel dies 6.3× earlier · §12 Heavy tails ·
§13 The instrument law · §14 The zero mirror · §15 What does not go blind ·
§16 Nine checks for your pipeline — continue in the full guide.*
