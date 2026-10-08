"""
A.B.S.O.L.U.T.E. — Math Tools API Routes

Exposes internal mathematical engines to the web UI:
  - Poincaré Disk: geometric engine selection (P1 integration)
  - Ricci Flow: energy landscape smoothing
  - Riemann Sphere: amplitude gradient via cos²(2εθ)
"""

import math
import random
from typing import List

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

router = APIRouter()

# Poincaré radius uses the logarithmic formula (May 19 2026):
#   R(N) = tanh(log₂(N+1) / log₂(1024))
# Delegate to the singleton PoincareDiskMetric so all code shares one formula.
from core.poincare_disk_metric import PoincareDiskMetric as _PDM
from core.poincare_disk_metric import MANTISSA_HORIZON_N as _MANTISSA_HORIZON_N_MT

_poincare_metric_mt = _PDM()
# K-472 (09.10.2026, audit/findings/K.md): was hardcoded hyperbolic_radius(106)
# -- a second, independently-typed copy of the Mantissa Horizon boundary that
# drifted by one qubit from api/routes/_engine_shared.py's own SSOT-sourced
# _R_RUST_ACCURACY (= R(107), core.poincare_disk_metric.MANTISSA_HORIZON_N).
# Live-confirmed divergence: for qubits=106, this endpoint reported
# "Rust -> WASM crossover" while the real _amplitude(106) call actually used
# rust_native -- a public diagnostic endpoint contradicting the real routing
# at exactly the one boundary this project documents most carefully. Now
# imports the same SSOT constant instead of re-deriving it.
_R_RUST_ACCURACY = _poincare_metric_mt.hyperbolic_radius(_MANTISSA_HORIZON_N_MT)  # = R(107) = 0.588579
_R_RUST_CEILING  = _poincare_metric_mt.hyperbolic_radius(1023)  # ≈ 0.762
_R_EVENT_HORIZON = 0.9999


def _poincare_radius(qubits: int) -> float:
    return _poincare_metric_mt.hyperbolic_radius(qubits)


def _engine_from_radius(R: float) -> str:
    if R < _R_RUST_ACCURACY:
        return "rust_native"
    elif R < _R_RUST_CEILING:
        return "asymptotic_crossover"
    elif R < _R_EVENT_HORIZON:
        return "wasm_log_tensor"
    return "wasm_unlimited_sovereign"


# ── Poincaré Disk ─────────────────────────────────────────────────────────────

@router.get("/math/poincare/{qubits}", tags=["math_tools"])
async def poincare_engine_selection(qubits: int):
    """
    Compute Poincaré disk hyperbolic radius and select engine for given qubit count.
    R(N) = tanh(log₂(N+1) / log₂(1024)) — logarithmic compactification, no discontinuities.
    """
    if qubits < 1 or qubits > 5_000_000_000:
        raise HTTPException(status_code=422, detail="qubits має бути в діапазоні [1, 5_000_000_000]")

    R = _poincare_radius(qubits)
    engine = _engine_from_radius(R)

    regime_map = {
        "rust_native": "euclidean",
        "asymptotic_crossover": "transition",
        "wasm_log_tensor": "hyperbolic",
        "wasm_unlimited_sovereign": "event_horizon",
    }
    engine_display = {
        "rust_native": "Rust Native (≤1,023 qubits)",
        "asymptotic_crossover": "Rust → WASM crossover",
        "wasm_log_tensor": "WASM Log-Scalar (≤5B qubits)",
        "wasm_unlimited_sovereign": "WASM Unlimited Sovereign",
    }
    regime = regime_map.get(engine, "unknown")

    return {
        "hyperbolic_radius": round(R, 8),
        "regime": regime,
        "selected_engine": engine_display.get(engine, engine),
        "qubits": qubits,
        "formula": f"R({qubits:,}) = tanh(log₂({qubits}+1) / 10) = {R:.6f}",
    }


# ── Ricci Flow ────────────────────────────────────────────────────────────────

class RicciRequest(BaseModel):
    grid_size: List[int] = Field(..., min_length=2, max_length=2)
    iterations: int = Field(100, ge=1, le=1000)


@router.post("/math/ricci/smooth", tags=["math_tools"])
async def ricci_smooth(body: RicciRequest):
    """
    Simulate Hamilton's Ricci Flow on a 2D grid: ∂g/∂t = -2·Ric(g).
    Smooths the energy landscape toward uniform curvature (convergence).
    """
    rows, cols = body.grid_size[0], body.grid_size[1]
    if rows < 2 or rows > 512 or cols < 2 or cols > 512:
        raise HTTPException(status_code=422, detail="розміри сітки мають бути в діапазоні [2, 512]")

    rng = random.Random(42)
    g = [[rng.gauss(0.5, 0.3) for _ in range(cols)] for _ in range(rows)]

    def variance(grid: List[List[float]]) -> float:
        flat = [v for row in grid for v in row]
        mean = sum(flat) / len(flat)
        return sum((v - mean) ** 2 for v in flat) / len(flat)

    initial_var = variance(g)

    dt = 0.01
    for _ in range(body.iterations):
        new_g = [[0.0] * cols for _ in range(rows)]
        for i in range(rows):
            for j in range(cols):
                ricci = 0.0
                count = 0
                for di, dj in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
                    ni, nj = i + di, j + dj
                    if 0 <= ni < rows and 0 <= nj < cols:
                        ricci += g[ni][nj] - g[i][j]
                        count += 1
                ricci_scalar = ricci / count if count else 0.0
                new_g[i][j] = g[i][j] + dt * ricci_scalar
        g = new_g

    final_var = variance(g)
    reduction = (initial_var - final_var) / initial_var * 100 if initial_var > 0 else 0.0
    converged = final_var < initial_var * 0.1

    return {
        "convergence": converged,
        "initial_variance": round(initial_var, 8),
        "final_variance": round(final_var, 8),
        "variance_reduction": round(reduction, 4),
    }


# ── Riemann Sphere ────────────────────────────────────────────────────────────

class RiemannRequest(BaseModel):
    epsilon: float = Field(0.0, ge=-0.5, le=0.5)
    theta: float = Field(0.5, gt=0.0, le=math.pi / 2)


@router.post("/math/riemann/gradient", tags=["math_tools"])
async def riemann_gradient(body: RiemannRequest):
    """
    Compute amplitude gradient on the Riemann sphere using P = cos²(2εθ).
    dP/dε = -2θ·sin(4εθ) — gradient of the Grover amplitude overshoot.
    """
    eps = body.epsilon
    theta = body.theta
    angle = 2 * eps * theta

    # P = cos²(2εθ)  →  dP/dε = -2θ·sin(4εθ)
    gradient = -2 * theta * math.sin(4 * eps * theta)

    # Stereographic chart selection based on amplitude regime
    if abs(eps) < 0.05:
        chart = "north_pole"          # ε≈0 — maximum amplitude (target found)
        continuity = "C∞ (smooth, optimal regime)"
    elif abs(angle) < math.pi / 6:
        chart = "upper_half_plane"    # moderate overshoot
        continuity = "C∞ (smooth, stable convergence)"
    else:
        chart = "riemann_sphere"      # large overshoot
        continuity = "C¹ (requires more Grover iterations)"

    return {
        "gradient": round(gradient, 10),
        "chart": chart,
        "continuity": continuity,
        "epsilon": eps,
        "amplitude": round(math.cos(angle) ** 2, 10),
        "formula": f"dP/dε = -2θ·sin(4εθ) = {gradient:.8f}",
    }
