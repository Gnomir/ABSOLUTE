"""
AQUA Long-Context Attention — Chunked + Hierarchical
====================================================
AQUA Doctrine §9, §11, §12 (A.B.S.O.L.U.T.E. / AQINN)

Three building blocks for unbounded-context AQUA:

1. aqua_attention            — flat reference (materializes (n, m) weights;
                               for tests and short sequences only).
2. aqua_attention_chunked    — O(chunk^2) memory, never materializes the
                               full attention matrix. Mathematically
                               identical to the flat reference.
3. hierarchical_aqua         — 2-level local/global scheme, O(n^1.5) time
                               at window = sqrt(n).

Plus phi_fractal_bias_chunk — positional decay psi^|i-j| computed on the
fly per chunk pair (NEVER materialize the (n, n) bias matrix).

Convention: direct temperature (doctrine / Patent Claim 16):
    A = cos^2(2 * eps * tau * theta_N),  eps = 0.5 * (1 - <q_hat, k_hat>)
    theta_N = pi / (4 * max(1, floor(sqrt(N))))           (canonical form)

Author: Inventor Mironov Mykhailo Viktorovych
Date: June 2026
Classification: ULTRA-SECRET
"""

import math
from typing import Optional, Tuple

import torch
import torch.nn.functional as F

from core.paged_grover_cache import canonical_theta

PHI = (1.0 + math.sqrt(5.0)) / 2.0  # golden ratio ~ 1.618
PSI = 1.0 / PHI                      # ~ 0.618


def phi_fractal_bias_chunk(
    i_start: int,
    i_end: int,
    j_start: int,
    j_end: int,
    dtype: torch.dtype = torch.float32,
    device: Optional[torch.device] = None,
) -> torch.Tensor:
    """
    Positional bias psi^|i-j| for one chunk pair, computed on the fly.

    Row sums are bounded by 1 + 2*psi/(1-psi) ~ 4.24 (NOT normalized to 1).
    Never materialize the full (n, n) matrix — at n=1M that is the very
    640 GB problem AQUA eliminates.
    """
    rows = torch.arange(i_start, i_end, dtype=dtype, device=device)
    cols = torch.arange(j_start, j_end, dtype=dtype, device=device)
    diff = (rows.unsqueeze(1) - cols.unsqueeze(0)).abs()
    return torch.pow(torch.tensor(PSI, dtype=dtype, device=device), diff)


def _aqua_weights(
    q_chunk: torch.Tensor,
    k_chunk: torch.Tensor,
    theta_n: float,
    tau: float,
) -> torch.Tensor:
    """A = cos^2(2 * eps * tau * theta_N) for one (chunk_q, chunk_k) block."""
    q_norm = F.normalize(q_chunk, dim=-1, eps=1e-12)
    k_norm = F.normalize(k_chunk, dim=-1, eps=1e-12)
    cos_sim = q_norm @ k_norm.T                      # (cq, ck)
    eps = 0.5 * (1.0 - cos_sim)                      # [0, 1]
    phase = 2.0 * eps * tau * theta_n
    return torch.cos(phase).pow(2)


def aqua_attention(
    Q: torch.Tensor,
    K: torch.Tensor,
    V: torch.Tensor,
    N: float,
    tau: float,
    use_phi_bias: bool = False,
    normalize: bool = False,
) -> torch.Tensor:
    """
    Flat AQUA attention (reference implementation, materializes (n, m)).

    Args:
        Q: (n, d), K: (m, d), V: (m, d).
        N, tau: doctrine parameters (direct temperature).
        use_phi_bias: multiply weights by psi^|i-j| positional decay.
        normalize: divide each output row by the sum of its weights
                   (sum-to-one); AQUA is naturally bounded so the default
                   is False.

    Returns:
        O: (n, d).
    """
    theta_n = canonical_theta(N)
    A = _aqua_weights(Q, K, theta_n, tau)            # (n, m)
    if use_phi_bias:
        A = A * phi_fractal_bias_chunk(
            0, Q.shape[0], 0, K.shape[0], dtype=A.dtype, device=A.device
        )
    O = A @ V
    if normalize:
        O = O / A.sum(dim=-1, keepdim=True).clamp(min=1e-8)
    return O


def aqua_attention_chunked(
    Q: torch.Tensor,
    K: torch.Tensor,
    V: torch.Tensor,
    N: float,
    tau: float,
    chunk_size: int = 4096,
    use_phi_bias: bool = False,
    normalize: bool = False,
) -> torch.Tensor:
    """
    Chunked AQUA attention — O(chunk^2) memory, no (n, m) materialization.

    Mathematically identical to aqua_attention(); only the iteration
    order differs. Memory reduction vs flat: (n/chunk)^2
    (15,625x at chunk=4096, n=512K).

    Args:
        Q: (n, d), K: (m, d), V: (m, d).
        chunk_size: block edge; peak temp memory is chunk_size^2 floats.

    Returns:
        O: (n, d).
    """
    if K.shape[0] != V.shape[0]:
        raise ValueError("K and V must have the same number of rows")
    n, d = Q.shape
    m = K.shape[0]
    theta_n = canonical_theta(N)

    O = torch.zeros(n, d, dtype=Q.dtype, device=Q.device)
    W = torch.zeros(n, dtype=Q.dtype, device=Q.device)

    for i in range(0, n, chunk_size):
        i_end = min(i + chunk_size, n)
        q_chunk = Q[i:i_end]

        for j in range(0, m, chunk_size):
            j_end = min(j + chunk_size, m)
            A = _aqua_weights(q_chunk, K[j:j_end], theta_n, tau)  # (cq, ck)
            if use_phi_bias:
                A = A * phi_fractal_bias_chunk(
                    i, i_end, j, j_end, dtype=A.dtype, device=A.device
                )
            O[i:i_end] += A @ V[j:j_end]
            W[i:i_end] += A.sum(dim=-1)

    if normalize:
        O = O / W.unsqueeze(-1).clamp(min=1e-8)
    return O


def hierarchical_aqua(
    Q: torch.Tensor,
    K: torch.Tensor,
    V: torch.Tensor,
    N: float,
    tau: float,
    window: int = 4096,
    local_weight: float = 0.7,
    chunk_size: int = 4096,
) -> torch.Tensor:
    """
    2-level hierarchical AQUA for ultra-long context (doctrine §12).

    Level 1 (local):  AQUA attention inside windows of `window` tokens.
    Level 2 (global): each token attends to window "superpositions"
                      (mean K per window as super-keys, mean local output
                      per window as super-values) with N*2, tau*0.5.
    Blend: local_weight * local + (1 - local_weight) * global.

    Complexity: O(n * (window + n/window)) — optimal window = sqrt(n)
    gives O(n^1.5) vs O(n^2) flat.

    Args:
        Q, K, V: (n, d) — self-attention layout (same sequence length).
        window: window length; the last window may be shorter.

    Returns:
        O: (n, d).
    """
    n, d = Q.shape
    if K.shape[0] != n or V.shape[0] != n:
        raise ValueError("hierarchical_aqua expects self-attention: |Q|=|K|=|V|")
    if window < 1:
        raise ValueError("window must be >= 1")

    bounds = [(w, min(w + window, n)) for w in range(0, n, window)]
    n_windows = len(bounds)

    # --- Level 1: local attention inside each window ---
    local_outputs = []
    for (lo, hi) in bounds:
        local_out = aqua_attention_chunked(
            Q[lo:hi], K[lo:hi], V[lo:hi], N, tau, chunk_size=chunk_size
        )
        local_outputs.append(local_out)

    # --- Window superpositions (global representatives) ---
    super_K = torch.stack([K[lo:hi].mean(dim=0) for (lo, hi) in bounds])      # (W, d)
    super_V = torch.stack([out.mean(dim=0) for out in local_outputs])         # (W, d)

    # --- Level 2: every token attends to all superpositions ---
    O = torch.zeros(n, d, dtype=Q.dtype, device=Q.device)
    g_weight = 1.0 - local_weight
    for idx, (lo, hi) in enumerate(bounds):
        global_out = aqua_attention_chunked(
            Q[lo:hi], super_K, super_V, N * 2.0, tau * 0.5,
            chunk_size=max(chunk_size, n_windows),
        )
        O[lo:hi] = local_weight * local_outputs[idx] + g_weight * global_out

    return O
