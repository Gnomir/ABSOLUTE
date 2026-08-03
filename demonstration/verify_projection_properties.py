"""
VERIFICATION EXPERIMENT: Is Π non-expansive?
Test: Does Hamming(Π(x), Π(y)) ≤ Hamming(x, y) hold?
"""
import sys
sys.path.insert(0, 'e:/A.B.S.O.L.U.T.E')
from core.feasibility_projection import project_cvrp_feasible, analyze_cvrp_feasibility
from core.coupled_fixpoint import generate_random_feasible_start
import random

N = 5; MT = 3; R = 3
DEMANDS = [15.0, 20.0, 10.0, 25.0, 12.0]
CAP = 40.0
DIST = [
    [0.0,30.0,50.0,45.0,20.0,40.0],
    [30.0,0.0,25.0,35.0,40.0,30.0],
    [50.0,25.0,0.0,15.0,45.0,20.0],
    [45.0,35.0,15.0,0.0,50.0,25.0],
    [20.0,40.0,45.0,50.0,0.0,35.0],
    [40.0,30.0,20.0,25.0,35.0,0.0],
]


def hamming(a, b):
    return sum(1 for x, y in zip(a, b) if x != y)


def main():
    print("=" * 70)
    print("EXPERIMENT: Is Π non-expansive?")
    print("Test: Hamming(Π(x), Π(y)) ≤ Hamming(x, y) for many pairs")
    print("=" * 70)
    print()

    violations = 0
    total = 0
    max_ratio = 0.0

    for seed in range(100):
        rng = random.Random(seed)

        # Generate two random (possibly infeasible) binary vectors
        n_vars = N * MT * R
        x = [0] * n_vars
        y = [0] * n_vars

        # x: feasible
        x_feasible = generate_random_feasible_start(N, MT, R, DEMANDS, CAP, seed=seed)
        x = x_feasible[:]

        # y: flip 1-3 random bits from x
        n_flips = rng.randint(1, min(5, n_vars // 2))
        y = x[:]
        indices = rng.sample(range(n_vars), n_flips)
        for idx in indices:
            y[idx] = 1 - y[idx]

        h_xy = hamming(x, y)
        if h_xy == 0:
            continue

        # Project both
        px, _ = project_cvrp_feasible(x, N, MT, R, DEMANDS, CAP, DIST)
        py, _ = project_cvrp_feasible(y, N, MT, R, DEMANDS, CAP, DIST)

        h_pxpy = hamming(px, py)

        ratio = h_pxpy / h_xy if h_xy > 0 else 0
        max_ratio = max(max_ratio, ratio)

        if h_pxpy > h_xy:
            violations += 1
            if violations <= 5:
                print(f"  VIOLATION seed={seed}: Hamming(x,y)={h_xy}, "
                      f"Hamming(Π(x),Π(y))={h_pxpy}, ratio={ratio:.2f}")

        total += 1

    print()
    print(f"Total pairs tested: {total}")
    print(f"Non-expansive violations: {violations}/{total}")
    print(f"Max ratio Hamming(Π(x),Π(y))/Hamming(x,y): {max_ratio:.3f}")
    print()

    if violations > 0:
        print("CONCLUSION: Π is NOT non-expansive (counterexample found)")
    else:
        print("CONCLUSION: No counterexample found (but not a proof)")

    # Test idempotence
    print()
    print("=" * 70)
    print("EXPERIMENT: Is Π idempotent? Π(Π(x)) = Π(x)")
    print("=" * 70)
    print()

    idem_violations = 0
    for seed in range(50):
        n_vars = N * MT * R
        y = [0] * n_vars
        rng = random.Random(seed * 7 + 13)
        indices = rng.sample(range(n_vars), rng.randint(3, 10))
        for idx in indices:
            y[idx] = 1 - y[idx]

        py, _ = project_cvrp_feasible(y, N, MT, R, DEMANDS, CAP, DIST)
        ppy, _ = project_cvrp_feasible(py, N, MT, R, DEMANDS, CAP, DIST)

        if py != ppy:
            idem_violations += 1
            print(f"  VIOLATION seed={seed}: Π(Π(x)) != Π(x)")

    print(f"Idempotence violations: {idem_violations}/50")
    if idem_violations == 0:
        print("CONCLUSION: Π is idempotent (confirmed experimentally)")
    else:
        print("CONCLUSION: Π is NOT idempotent")


if __name__ == "__main__":
    main()
