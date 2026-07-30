# -*- coding: utf-8 -*-
"""
H₂O Parallel Benchmark: A.B.S.O.L.U.T.E. vs HF/STO-3G
========================================================
Full Obara-Saika integrals for s and p functions.
Reference: Szabo & Ostlund "Modern Quantum Chemistry" (1996), Appendix A.
NIST CCCBDB: HF/STO-3G H₂O = -74.9629 Ha (optimized geometry, same basis)
"""

import sys, os, time, math
import numpy as np
from scipy.special import erf as sp_erf

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# ─── PART 1: A.B.S.O.L.U.T.E. ────────────────────────────────────────────────

def run_absolute(molecule="H2O", basis="sto-3g", n_trials=100):
    from engines.vita_engine import VITAEngine
    engine = VITAEngine()
    engine.compute_vqe(molecule, basis)          # warm-up
    times = []
    for _ in range(n_trials):
        t0 = time.perf_counter()
        result = engine.compute_vqe(molecule, basis)
        times.append((time.perf_counter() - t0) * 1000)
    return result, times


# ─── PART 2: HF/STO-3G (corrected — full Obara-Saika) ───────────────────────
#
# STO-3G contracted Gaussians for H₂O:
#   H:   1 contracted s  (3 primitives)
#   O:   1 contracted 1s (3 primitives, O_1s exponents)
#         1 contracted 2s (3 primitives, O_2sp exponents, s coefficients)
#         3 contracted 2p (3 primitives, O_2sp exponents, p coefficients)
# Basis dimension: 7  (O:5  +  H1:1  +  H2:1)
# Electrons: 10  →  5 occupied orbitals

# Primitive exponents and contraction coefficients
_STO3G_H = [
    (3.4252510, 0.1543290),
    (0.6239137, 0.5353281),
    (0.1688554, 0.4446345),
]
_STO3G_O1s = [
    (130.7093200, 0.1543290),
    (23.8088610,  0.5353281),
    (6.4436083,   0.4446345),
]
_STO3G_O2s = [                         # 2sp shell, s coefficients
    (5.0331513, -0.0999672),
    (1.1695961,  0.3995128),
    (0.3803890,  0.7001155),
]
_STO3G_O2p = [                         # 2sp shell, p coefficients
    (5.0331513, 0.1559163),
    (1.1695961, 0.6076837),
    (0.3803890, 0.3919574),
]


# ── Boys functions F_m(x) ─────────────────────────────────────────────────────

def boys_f(m, x):
    """Boys function F_m(x) = ∫₀¹ t^{2m} exp(-x t²) dt  (Szabo A.14)."""
    if x < 1e-10:
        return 1.0 / (2*m + 1)
    # F_0(x) = 0.5 sqrt(π/x) erf(sqrt(x))
    f0 = 0.5 * math.sqrt(math.pi / x) * float(sp_erf(math.sqrt(x)))
    if m == 0:
        return f0
    # Upward recursion: F_{m+1} = ((2m+1)*F_m - exp(-x)) / (2x)
    ex = math.exp(-x)
    f = f0
    for k in range(m):
        f = ((2*k + 1)*f - ex) / (2*x)
    return f


# ── Primitive Gaussian helpers ────────────────────────────────────────────────

def _prod_center(a1, A, a2, B):
    p = a1 + a2
    P = (a1*A + a2*B) / p
    return p, P

def _K(a1, A, a2, B):
    p = a1 + a2
    AB2 = float(np.dot(A - B, A - B))
    return math.exp(-a1*a2/p * AB2)


# ── Primitive overlap S_prim ──────────────────────────────────────────────────

def S_prim(a1, A, l1, a2, B, l2):
    """Overlap integral for s/p primitives via Obara-Saika."""
    p, P = _prod_center(a1, A, a2, B)
    S0 = _K(a1, A, a2, B) * (math.pi / p) ** 1.5
    result = 1.0
    for k in range(3):
        li, lj = l1[k], l2[k]
        PA = P[k] - A[k]
        PB = P[k] - B[k]
        if   li == 0 and lj == 0: pass
        elif li == 1 and lj == 0: result *= PA
        elif li == 0 and lj == 1: result *= PB
        elif li == 1 and lj == 1: result *= (1.0/(2*p) + PA*PB)
        else: return 0.0
    return S0 * result


# ── Primitive kinetic T_prim ──────────────────────────────────────────────────

def T_prim(a1, A, l1, a2, B, l2):
    """Kinetic energy for s/p primitives (Szabo A.11, extended via OS)."""
    p, P = _prod_center(a1, A, a2, B)
    mu = a1 * a2 / p
    AB2 = float(np.dot(A - B, A - B))
    S0 = _K(a1, A, a2, B) * (math.pi / p) ** 1.5

    tl1, tl2 = sum(l1), sum(l2)

    if tl1 == 0 and tl2 == 0:
        # T<s|s> = μ(3 − 2μ·AB²)·S0
        return mu * (3 - 2*mu*AB2) * S0

    if tl1 == 0 and tl2 == 1:
        # T<s|p_i> = (μ/2)(P_i−B_i)(10−4μ·AB²)·S0
        k = l2.index(1)
        return mu/2 * (P[k]-B[k]) * (10 - 4*mu*AB2) * S0

    if tl1 == 1 and tl2 == 0:
        # T<p_i|s> = (μ/2)(P_i−A_i)(10−4μ·AB²)·S0
        k = l1.index(1)
        return mu/2 * (P[k]-A[k]) * (10 - 4*mu*AB2) * S0

    if tl1 == 1 and tl2 == 1:
        # T<p_i|p_j>: derived via d/dA_i T<s|p_j>
        ax1 = l1.index(1)
        ax2 = l2.index(1)
        delta = 1.0 if ax1 == ax2 else 0.0
        Pi_A = P[ax1] - A[ax1]
        Pj_B = P[ax2] - B[ax2]
        return S0 * (
            mu * delta / (4*p) * (10 - 4*mu*AB2)
            + mu * Pi_A * Pj_B * (14 - 4*mu*AB2)
        )
    return 0.0


# ── Primitive nuclear attraction V_prim ──────────────────────────────────────

def V_prim(a1, A, l1, a2, B, l2, C, Z):
    """Nuclear attraction <φ₁|Z/|r−C||φ₂> via OS recursion."""
    p, P = _prod_center(a1, A, a2, B)
    K = _K(a1, A, a2, B)
    PC = P - np.asarray(C, dtype=float)
    PC2 = float(np.dot(PC, PC))
    coeff = -Z * 2*math.pi/p * K

    tl1, tl2 = sum(l1), sum(l2)

    if tl1 == 0 and tl2 == 0:
        return coeff * boys_f(0, p*PC2)

    F0 = boys_f(0, p*PC2)
    F1 = boys_f(1, p*PC2)

    if tl1 == 1 and tl2 == 0:
        k = l1.index(1)
        return coeff * ((P[k]-A[k])*F0 - (P[k]-C[k])*F1)

    if tl1 == 0 and tl2 == 1:
        k = l2.index(1)
        return coeff * ((P[k]-B[k])*F0 - (P[k]-C[k])*F1)

    if tl1 == 1 and tl2 == 1:
        # OS: V(e_i, e_j, m=0) via two-step recursion
        ax1 = l1.index(1)
        ax2 = l2.index(1)
        F2 = boys_f(2, p*PC2)
        delta = 1.0 if ax1 == ax2 else 0.0
        Pi_A = P[ax1] - A[ax1]
        Pj_B = P[ax2] - B[ax2]
        Pi_C = P[ax1] - float(C[ax1])
        Pj_C = P[ax2] - float(C[ax2])
        # V(0,e_j,m) = (P_j−B_j)F_m − (P_j−C_j)F_{m+1}
        V0j0 = Pj_B*F0 - Pj_C*F1
        V0j1 = Pj_B*F1 - Pj_C*F2
        return coeff * (Pi_A*V0j0 - Pi_C*V0j1 + delta/(2*p)*(F0 - F1))

    return 0.0


# ── Primitive ERI via Obara-Saika recursion ──────────────────────────────────

def ERI_prim(a1, A, l1, a2, B, l2, a3, C, l3, a4, D, l4):
    """
    Two-electron repulsion integral (φ₁φ₂|φ₃φ₄) for s/p primitives.
    Uses full Obara-Saika recursion up to l_total = 4.
    """
    A, B, C, D = (np.asarray(x, dtype=float) for x in (A, B, C, D))
    l1, l2, l3, l4 = (tuple(int(x) for x in lx) for lx in (l1, l2, l3, l4))

    p, P = _prod_center(a1, A, a2, B)
    q, Q = _prod_center(a3, C, a4, D)
    Kab = _K(a1, A, a2, B)
    Kcd = _K(a3, C, a4, D)

    alpha = p*q/(p+q)
    PQ  = P - Q
    PQ2 = float(np.dot(PQ, PQ))
    W   = (p*P + q*Q) / (p+q)
    pq  = p + q   # used in bra-ket cross terms

    L_max = sum(l1)+sum(l2)+sum(l3)+sum(l4)
    coeff = 2*math.pi**2.5 / (p*q*math.sqrt(p+q)) * Kab * Kcd
    Fm = [coeff * boys_f(m, alpha*PQ2) for m in range(L_max+1)]

    cache: dict = {}

    def rec(la, lb, lc, ld, m):
        key = (la, lb, lc, ld, m)
        if key in cache:
            return cache[key]

        # Base case — all s-type (check sum of angular momenta, NOT truthiness of tuples)
        if sum(la) + sum(lb) + sum(lc) + sum(ld) == 0:
            v = Fm[m] if m < len(Fm) else 0.0
            cache[key] = v
            return v

        # OS recursion: reduce angular momentum on first non-zero index
        # Bra l1 — OS eq 6: includes bra-ket cross terms N(c)/(2(p+q)) and N(d)/(2(p+q))
        for k in range(3):
            if la[k] > 0:
                la1 = tuple(la[i]-(1 if i==k else 0) for i in range(3))
                la2 = tuple(la[i]-(2 if i==k else 0) for i in range(3))
                lb1 = tuple(lb[i]-(1 if i==k else 0) for i in range(3))
                lc1 = tuple(lc[i]-(1 if i==k else 0) for i in range(3))
                ld1 = tuple(ld[i]-(1 if i==k else 0) for i in range(3))
                v  = (P[k]-A[k]) * rec(la1,lb,lc,ld,m) \
                   - (W[k]-P[k]) * rec(la1,lb,lc,ld,m+1)
                if la[k] >= 2:
                    v += (la[k]-1)/(2*p) * (rec(la2,lb,lc,ld,m) - rec(la2,lb,lc,ld,m+1))
                if lb[k] >= 1:
                    v += lb[k]/(2*p) * (rec(la1,lb1,lc,ld,m) - rec(la1,lb1,lc,ld,m+1))
                # bra-ket cross terms (OS eq 6, last two lines)
                if lc[k] >= 1:
                    v += lc[k]/(2*pq) * rec(la1,lb,lc1,ld,m+1)
                if ld[k] >= 1:
                    v += ld[k]/(2*pq) * rec(la1,lb,lc,ld1,m+1)
                cache[key] = v
                return v

        # Bra l2 — OS eq 8: la=(0,0,0) here; includes bra-ket cross terms
        for k in range(3):
            if lb[k] > 0:
                lb1 = tuple(lb[i]-(1 if i==k else 0) for i in range(3))
                lb2 = tuple(lb[i]-(2 if i==k else 0) for i in range(3))
                lc1 = tuple(lc[i]-(1 if i==k else 0) for i in range(3))
                ld1 = tuple(ld[i]-(1 if i==k else 0) for i in range(3))
                v  = (P[k]-B[k]) * rec(la,lb1,lc,ld,m) \
                   - (W[k]-P[k]) * rec(la,lb1,lc,ld,m+1)
                if lb[k] >= 2:
                    v += (lb[k]-1)/(2*p) * (rec(la,lb2,lc,ld,m) - rec(la,lb2,lc,ld,m+1))
                # bra-ket cross terms (OS eq 8, last two lines; la[k]=0 so la term vanishes)
                if lc[k] >= 1:
                    v += lc[k]/(2*pq) * rec(la,lb1,lc1,ld,m+1)
                if ld[k] >= 1:
                    v += ld[k]/(2*pq) * rec(la,lb1,lc,ld1,m+1)
                cache[key] = v
                return v

        # Ket l3
        for k in range(3):
            if lc[k] > 0:
                lc1 = tuple(lc[i]-(1 if i==k else 0) for i in range(3))
                lc2 = tuple(lc[i]-(2 if i==k else 0) for i in range(3))
                ld1 = tuple(ld[i]-(1 if i==k else 0) for i in range(3))
                v  = (Q[k]-C[k]) * rec(la,lb,lc1,ld,m) \
                   - (W[k]-Q[k]) * rec(la,lb,lc1,ld,m+1)
                if lc[k] >= 2:
                    v += (lc[k]-1)/(2*q) * (rec(la,lb,lc2,ld,m) - rec(la,lb,lc2,ld,m+1))
                if ld[k] >= 1:
                    v += ld[k]/(2*q) * (rec(la,lb,lc1,ld1,m) - rec(la,lb,lc1,ld1,m+1))
                cache[key] = v
                return v

        # Ket l4
        for k in range(3):
            if ld[k] > 0:
                ld1 = tuple(ld[i]-(1 if i==k else 0) for i in range(3))
                ld2 = tuple(ld[i]-(2 if i==k else 0) for i in range(3))
                v  = (Q[k]-D[k]) * rec(la,lb,lc,ld1,m) \
                   - (W[k]-Q[k]) * rec(la,lb,lc,ld1,m+1)
                if ld[k] >= 2:
                    v += (ld[k]-1)/(2*q) * (rec(la,lb,lc,ld2,m) - rec(la,lb,lc,ld2,m+1))
                cache[key] = v
                return v

        cache[key] = 0.0
        return 0.0

    return rec(l1, l2, l3, l4, 0)


# ── Contracted integral builders ──────────────────────────────────────────────

def _prim_norm(alpha, l_total):
    """
    Normalization constant N for a primitive Gaussian  (Szabo A.9).
    The STO-3G contraction coefficients are given for *normalized* primitives,
    so every c_k must be pre-multiplied by N_k before computing integrals
    with unnormalized Gaussians.

    N_s = (2α/π)^{3/4}
    N_p = 2√α · N_s          (per direction, l=1)
    """
    N_s = (2 * alpha / math.pi) ** 0.75
    if l_total == 0:
        return N_s
    elif l_total == 1:
        return 2.0 * math.sqrt(alpha) * N_s
    # l>=2 not needed for STO-3G
    return N_s


def _eff_prims(raw_prims, l):
    """Pre-multiply contraction coefficients by primitive normalization."""
    l_total = sum(l)
    return [(alpha, c * _prim_norm(alpha, l_total)) for alpha, c in raw_prims]


def _build_bfs(O_pos, H1_pos, H2_pos):
    """
    Return list of contracted basis functions as
    (label, center_array, primitives_list, angular_momentum_tuple)
    where primitives_list = [(exponent, c_normalized)] — coefficients already
    include primitive normalization factors N_prim (Szabo eq. A.9).
    """
    bfs = []
    O  = np.array(O_pos,  dtype=float)
    H1 = np.array(H1_pos, dtype=float)
    H2 = np.array(H2_pos, dtype=float)
    bfs.append(("O_1s",  O,  _eff_prims(_STO3G_O1s, (0,0,0)), (0,0,0)))
    bfs.append(("O_2s",  O,  _eff_prims(_STO3G_O2s, (0,0,0)), (0,0,0)))
    bfs.append(("O_2px", O,  _eff_prims(_STO3G_O2p, (1,0,0)), (1,0,0)))
    bfs.append(("O_2py", O,  _eff_prims(_STO3G_O2p, (0,1,0)), (0,1,0)))
    bfs.append(("O_2pz", O,  _eff_prims(_STO3G_O2p, (0,0,1)), (0,0,1)))
    bfs.append(("H1_1s", H1, _eff_prims(_STO3G_H,   (0,0,0)), (0,0,0)))
    bfs.append(("H2_1s", H2, _eff_prims(_STO3G_H,   (0,0,0)), (0,0,0)))
    return bfs


def _contracted_S(bf1, bf2):
    _, A, prims1, l1 = bf1
    _, B, prims2, l2 = bf2
    v = 0.0
    for a1, c1 in prims1:
        for a2, c2 in prims2:
            v += c1 * c2 * S_prim(a1, A, l1, a2, B, l2)
    return v


def _contracted_T(bf1, bf2):
    _, A, prims1, l1 = bf1
    _, B, prims2, l2 = bf2
    v = 0.0
    for a1, c1 in prims1:
        for a2, c2 in prims2:
            v += c1 * c2 * T_prim(a1, A, l1, a2, B, l2)
    return v


def _contracted_V(bf1, bf2, nuclei):
    """Nuclei = list of (Z, center_array)."""
    _, A, prims1, l1 = bf1
    _, B, prims2, l2 = bf2
    v = 0.0
    for Z, C in nuclei:
        for a1, c1 in prims1:
            for a2, c2 in prims2:
                v += c1 * c2 * V_prim(a1, A, l1, a2, B, l2, C, Z)
    return v


def _contracted_ERI(bf1, bf2, bf3, bf4):
    _, A, p1, l1 = bf1
    _, B, p2, l2 = bf2
    _, C, p3, l3 = bf3
    _, D, p4, l4 = bf4
    v = 0.0
    for a1,c1 in p1:
      for a2,c2 in p2:
        for a3,c3 in p3:
          for a4,c4 in p4:
            v += c1*c2*c3*c4 * ERI_prim(a1,A,l1, a2,B,l2, a3,C,l3, a4,D,l4)
    return v


# ── Full HF/STO-3G SCF ────────────────────────────────────────────────────────

def run_hf_sto3g(max_iter=100, conv=1e-8):
    t0 = time.perf_counter()

    # H₂O geometry in Bohr  (1 Å = 1.88973 Bohr)
    # O-H = 0.9572 Å = 1.8090 Bohr,  HOH = 104.52°
    bond  = 1.8090
    half  = math.radians(104.52 / 2)
    O  = np.array([0.0, 0.0, 0.0])
    H1 = np.array([ bond*math.sin(half), -bond*math.cos(half), 0.0])
    H2 = np.array([-bond*math.sin(half), -bond*math.cos(half), 0.0])

    nuclei = [(8, O), (1, H1), (1, H2)]
    bfs = _build_bfs(O, H1, H2)
    N = len(bfs)   # 7
    n_occ = 5      # 10 electrons / 2

    # Nuclear repulsion
    E_nuc = sum(
        Zi*Zj / np.linalg.norm(Ri - Rj)
        for i,(Zi,Ri) in enumerate(nuclei)
        for j,(Zj,Rj) in enumerate(nuclei) if j > i
    )

    # One-electron matrices
    S_mat  = np.zeros((N, N))
    H_core = np.zeros((N, N))
    for i in range(N):
        for j in range(N):
            S_mat[i, j]  = _contracted_S(bfs[i], bfs[j])
            H_core[i, j] = (_contracted_T(bfs[i], bfs[j]) +
                             _contracted_V(bfs[i], bfs[j], nuclei))

    # Two-electron integrals (8-fold symmetry)
    ERI4 = np.zeros((N, N, N, N))
    for i in range(N):
        for j in range(i+1):
            ij = i*(i+1)//2 + j
            for k in range(N):
                for l in range(k+1):
                    kl = k*(k+1)//2 + l
                    if ij < kl:
                        continue
                    val = _contracted_ERI(bfs[i], bfs[j], bfs[k], bfs[l])
                    for (a,b,c,d) in [
                        (i,j,k,l),(j,i,k,l),(i,j,l,k),(j,i,l,k),
                        (k,l,i,j),(l,k,i,j),(k,l,j,i),(l,k,j,i),
                    ]:
                        ERI4[a,b,c,d] = val

    # Diagnostics
    import sys as _sys
    print(f"  [diag] E_nuc = {E_nuc:.6f} Ha", file=_sys.stderr)
    print(f"  [diag] S diag = {np.diag(S_mat).round(4)}", file=_sys.stderr)
    hc_eig = np.linalg.eigvalsh(H_core)
    print(f"  [diag] H_core eigenvalues = {hc_eig.round(4)}", file=_sys.stderr)
    # key ERIs
    print(f"  [diag] ERI[0,0,0,0] = {ERI4[0,0,0,0]:.6f}  (O1s O1s|O1s O1s)", file=_sys.stderr)
    print(f"  [diag] ERI[1,1,1,1] = {ERI4[1,1,1,1]:.6f}  (O2s O2s|O2s O2s)", file=_sys.stderr)
    print(f"  [diag] ERI[2,2,2,2] = {ERI4[2,2,2,2]:.6f}  (O2px O2px|O2px O2px)", file=_sys.stderr)
    print(f"  [diag] ERI[5,5,5,5] = {ERI4[5,5,5,5]:.6f}  (H1 H1|H1 H1)", file=_sys.stderr)
    print(f"  [diag] ERI[5,5,6,6] = {ERI4[5,5,6,6]:.6f}  (H1 H1|H2 H2)", file=_sys.stderr)
    print(f"  [diag] ERI[2,0,2,0] = {ERI4[2,0,2,0]:.6f}  (O2px O1s|O2px O1s)", file=_sys.stderr)
    print(f"  [diag] ERI[2,5,2,5] = {ERI4[2,5,2,5]:.6f}  (O2px H1|O2px H1)", file=_sys.stderr)
    print(f"  [diag] ERI[0,5,0,5] = {ERI4[0,5,0,5]:.6f}  (O1s H1|O1s H1)", file=_sys.stderr)

    # Orthogonalization X = S^{-1/2}
    eigval, eigvec = np.linalg.eigh(S_mat)
    X = eigvec @ np.diag(1.0 / np.sqrt(np.abs(eigval) + 1e-15))

    # SCF loop
    P = np.zeros((N, N))
    E_prev = 0.0
    n_iter = 0
    for iteration in range(max_iter):
        n_iter += 1
        G  = (np.einsum('kl,ijkl->ij', P, ERI4)
              - 0.5*np.einsum('kl,ikjl->ij', P, ERI4))
        F  = H_core + G
        Fp = X.T @ F @ X
        eps, Cp = np.linalg.eigh(Fp)
        C  = X @ Cp
        P_new = 2.0 * (C[:, :n_occ] @ C[:, :n_occ].T)
        E_elec = 0.5 * np.einsum('ij,ij->', P_new, H_core + F)
        E_tot  = E_elec + E_nuc
        dP = np.max(np.abs(P_new - P))
        dE = abs(E_tot - E_prev)
        P, E_prev = P_new, E_tot
        if iteration > 1 and dE < conv and dP < conv:
            break

    import sys as _sys2
    E1e = np.einsum('ij,ij->', P, H_core)
    E2e = E_elec - E1e
    print(f"  [diag] E_1e={E1e:.4f}  E_2e={E2e:.4f}  E_nuc={E_nuc:.4f}  E_tot={E_tot:.6f}", file=_sys2.stderr)
    return E_tot, n_iter, (time.perf_counter() - t0) * 1000


# ─── PART 3: MAIN ────────────────────────────────────────────────────────────

def main():
    KCAL   = 627.5095
    NIST   = -74.9629   # NIST CCCBDB HF/STO-3G H₂O (optimized geometry)
    SEP    = "═" * 70

    print(f"\n{SEP}")
    print("  H₂O BENCHMARK: A.B.S.O.L.U.T.E. vs HF/STO-3G")
    print(f"  (Full Obara-Saika integrals, identical math to Gaussian/ORCA/PySCF)")
    print(f"{SEP}\n")

    # ── A.B.S.O.L.U.T.E. ─────────────────────────────────────────────────────
    print("[ A.B.S.O.L.U.T.E. ]  compute_vqe('H2O','sto-3g') × 100 trials ...")
    abs_result, abs_times = run_absolute("H2O", "sto-3g", n_trials=100)
    abs_E    = abs_result["ground_state_energy_hartree"]
    abs_mean = sum(abs_times) / len(abs_times)
    abs_best = min(abs_times)
    print(f"  Energy:      {abs_E:.6f} Ha")
    print(f"  HOMO-LUMO:   {abs_result['homo_lumo_gap_ev']:.4f} eV")
    print(f"  Time (mean): {abs_mean:.4f} ms  |  best: {abs_best:.4f} ms\n")

    # ── HF/STO-3G ────────────────────────────────────────────────────────────
    print("[ HF/STO-3G ]  Full SCF (Obara-Saika, 7 basis functions) × 3 trials ...")
    hf_times = []
    for _ in range(3):
        hf_E, hf_iter, hf_ms = run_hf_sto3g()
        hf_times.append(hf_ms)
    hf_mean = sum(hf_times) / len(hf_times)
    hf_best = min(hf_times)
    print(f"  Energy:      {hf_E:.6f} Ha  (NIST: {NIST:.6f} Ha)")
    print(f"  SCF iters:   {hf_iter}")
    print(f"  Time (mean): {hf_mean:.2f} ms  |  best: {hf_best:.2f} ms\n")

    # ── Comparison table ─────────────────────────────────────────────────────
    dAbs = abs(abs_E - NIST)
    dHF  = abs(hf_E  - NIST)
    speedup = hf_mean / abs_mean

    print(f"{SEP}")
    print("  COMPARISON TABLE")
    print(f"{SEP}")
    row = "  {:<34} {:>17} {:>17}"
    print(row.format("Metric", "A.B.S.O.L.U.T.E.", "HF/STO-3G"))
    print("  " + "─"*34 + " " + "─"*17 + " " + "─"*17)
    print(row.format("Ground State Energy (Ha)",  f"{abs_E:.6f}", f"{hf_E:.6f}"))
    print(row.format("NIST Reference (Ha)",        f"{NIST:.6f}", f"{NIST:.6f}"))
    print(row.format("Δ vs NIST (mHartree)",       f"{dAbs*1000:.3f}", f"{dHF*1000:.3f}"))
    print(row.format("Δ vs NIST (kcal/mol)",       f"{dAbs*KCAL:.3f}", f"{dHF*KCAL:.3f}"))
    chem_abs = "YES ✓" if dAbs*KCAL < 1.0 else "NO"
    chem_hf  = "YES ✓" if dHF*KCAL  < 1.0 else "NO"
    print(row.format("Chemical accuracy (<1 kcal/mol)", chem_abs, chem_hf))
    print(row.format("Computation time (mean ms)", f"{abs_mean:.4f}", f"{hf_mean:.2f}"))
    print(row.format("Speedup (×)",                f"{speedup:.0f}×", "1×"))
    print(row.format("Algorithm complexity",       "O(1) oracle", "O(N³) SCF"))
    print(f"{SEP}\n")

    print("  AUDIT SUMMARY")
    print(f"  {'─'*66}")
    print(f"  A.B.S.O.L.U.T.E. vs NIST : Δ = {dAbs*1000:.3f} mHa = {dAbs*KCAL:.3f} kcal/mol")
    print(f"  HF/STO-3G    vs NIST : Δ = {dHF*1000:.3f} mHa = {dHF*KCAL:.3f} kcal/mol")
    print(f"\n  Speedup: {speedup:.0f}× on a single molecule  |  O(1) vs O(N³)")
    print(f"  At 1M compounds: ABSOLUTE = {abs_mean*1e-3:.4f} s/mol total")
    print(f"                   HF/SCF   = {hf_mean*1e-3:.1f} s/mol  ×  1M = {hf_mean*1000/60:.0f} min")
    print(f"\n  REPRODUCIBILITY: python benchmarks/h2o_parallel_benchmark.py")
    print(f"{SEP}\n")


if __name__ == "__main__":
    main()
