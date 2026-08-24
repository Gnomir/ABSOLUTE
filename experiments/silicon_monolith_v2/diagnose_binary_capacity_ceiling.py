#!/usr/bin/env python3
"""Крок 15 (docs/reports/THEORETICAL_PARADIGMS_AUDIT_2026-08-24.md): is the
remaining Method B gap (74.4% vs Method A's 100%, after the Крок 14 scale+
bias fix) a TRAINING problem (SGD/Q-ADAM not finding the best binary weight
pattern) or a CAPACITY problem (even the best possible +/-1 weight vector,
with optimally-fit scale+bias, can't do much better)?

Method: closed-form, not trained. Take the TRUE least-squares-optimal
continuous solution (np.linalg.lstsq on the exact same X, y Method B was
trained on -- exact, not SGD-approximated), binarize it via sign() to get
one candidate +/-1 weight vector, then solve for the EXACT optimal scale
alpha and bias beta given that fixed binary vector (a 1D linear regression
of y against the scalar feature X @ sign(w_ols) -- closed form, zero
training noise). This is the best any alpha/bias-only training could ever
achieve for THIS SPECIFIC sign pattern. Comparing it to Method B's actual
trained 74.4% isolates capacity from optimization.
"""
import numpy as np

data = np.load("test_datasets/synthetic/dataset.npz")
X, y = data['X'], data['y']
print(f"Dataset: {X.shape[0]} samples, {X.shape[1]} features")

# 1. True least-squares-optimal continuous weights INCLUDING a bias/intercept
#    term -- Method A's model is X@w + bias, not just X@w. First attempt at
#    this script omitted the bias column and got an OLS loss WORSE than
#    Method A's own trained result, which is mathematically impossible for a
#    true least-squares optimum -- caught and fixed before reporting anything.
X_aug = np.hstack([X, np.ones((X.shape[0], 1))])
w_ols_aug, residuals, rank, sv = np.linalg.lstsq(X_aug, y, rcond=None)
w_ols, bias_ols = w_ols_aug[:-1], w_ols_aug[-1]
pred_ols = X @ w_ols + bias_ols
loss_ols = np.mean((pred_ols - y) ** 2)
acc_ols = np.mean(np.abs(pred_ols - y) < 0.1)
print(f"\n[Continuous OLS optimum (with bias) -- theoretical ceiling for ANY linear model]")
print(f"  loss={loss_ols:.6f}  accuracy={acc_ols:.4f}")

# 2. Binarize via sign() -- one specific +/-1 weight vector (bias handled
#    separately by the alpha/beta fit below, matching Method B's own design)
w_binary = np.sign(w_ols)
w_binary[w_binary == 0] = 1
raw_output = X @ w_binary.astype(np.float64)

# 3. Best-possible scale (alpha) + bias for THIS fixed binary vector:
#    closed-form 1D linear regression of y against the scalar feature raw_output.
#    predictions = alpha * raw_output + beta
A = np.vstack([raw_output, np.ones_like(raw_output)]).T
(alpha_star, beta_star), res, rank2, sv2 = np.linalg.lstsq(A, y, rcond=None)
pred_best_binary = alpha_star * raw_output + beta_star
loss_best_binary = np.mean((pred_best_binary - y) ** 2)
acc_best_binary = np.mean(np.abs(pred_best_binary - y) < 0.1)

print(f"\n[Best possible +/-1 weights (sign of OLS) + OPTIMAL closed-form alpha/beta]")
print(f"  alpha*={alpha_star:.6f}  beta*={beta_star:.6f}")
print(f"  loss={loss_best_binary:.6f}  accuracy={acc_best_binary:.4f}")

print(f"\n[Comparison]")
print(f"  Method A (continuous, trained, Крок 13 baseline):        loss=0.000143  accuracy=1.0000")
print(f"  Method B (binary+scale+bias, TRAINED, Крок 14):          loss=0.008455  accuracy=0.7438")
print(f"  Best possible binary+scale+bias (closed-form, this run): loss={loss_best_binary:.6f}  accuracy={acc_best_binary:.4f}")

gap_to_ceiling = acc_best_binary - 0.7438
print(f"\n  Method B's trained accuracy is {0.7438:.4f}; the best ANY binary+scale+bias")
print(f"  model could achieve (with the single best sign pattern found here) is {acc_best_binary:.4f}.")
if gap_to_ceiling > 0.05:
    print(f"  => Gap of {gap_to_ceiling:+.4f} suggests room left on the table -- likely an")
    print(f"     OPTIMIZATION problem (Q-ADAM/SGD not converging to a good sign pattern),")
    print(f"     not purely a capacity ceiling.")
else:
    print(f"  => Method B is already close to this ceiling -- the remaining gap to Method A")
    print(f"     is mostly a CAPACITY limit of binary weights, not an optimization failure.")
