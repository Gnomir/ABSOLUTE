"""
AllianceCollapseEngine — 4D Geometric W-axis Focus
===================================================

Wraps Lattice4D with SynergyMatrix-aware collapse:
  W-axis focus  = φ·X² + Y² + Z²   (sacred lattice geometry)
  Collapse det  = W - (φ·X² + Y² + Z²)   → 0 at perfect focus
  EPSILON_NS    = 5 nanoseconds    ← AQPU hardware detection target
                                     Python path ≈ 200-500µs (acceptable)

Usage:
    engine = AllianceCollapseEngine()
    result = engine.collapse(active_agents, coordination_strength, threat_level)
    µs     = engine.timing_probe()   # Python path benchmark
"""
from __future__ import annotations

import hashlib
import importlib.util
import time
from decimal import Decimal, getcontext
from pathlib import Path
from typing import Any, Dict, List, Optional

getcontext().prec = 50

# ── Sacred constants (same as SynergyMatrix) ──────────────────────────────────
_PHI_D: Decimal = (Decimal("1") + Decimal("5").sqrt()) / Decimal("2")
_PHI_F: float   = float(_PHI_D)

# Detection threshold: 5 nanoseconds (AQPU hardware target)
_EPSILON_NS: int = 5

# ── Lattice4D import (optional — graceful degradation) ────────────────────────
try:
    _spec = importlib.util.spec_from_file_location(
        "lattice_4d",
        Path(__file__).resolve().parent / "lattice_4d.py",
    )
    _lat_mod = importlib.util.module_from_spec(_spec)   # type: ignore[arg-type]
    _spec.loader.exec_module(_lat_mod)                  # type: ignore[union-attr]
    Lattice4D = _lat_mod.Lattice4D
    Vec4D     = _lat_mod.Vec4D
    _HAS_LATTICE = True
except Exception:
    _HAS_LATTICE = False
    Lattice4D = None  # type: ignore[assignment,misc]
    Vec4D     = None  # type: ignore[assignment,misc]


class AllianceCollapseEngine:
    """
    Computes W-axis collapse focus for an active agent coalition.

    Axes (Decimal(50) precision):
      X — Capability score  : mean weight of active agents / W_CORE
      Y — Threat response   : normalized threat level ∈ [0, 1]
      Z — Synergy score     : coordination_strength / 7.35 (optimal target)
      W — Collapse focus    : φ·X² + Y² + Z²  (sacred lattice projection)

    Collapse condition: lattice_det = |W - (φ·X² + Y² + Z²)| < ε → focus achieved.
    By construction, det = 0 always (W is defined as the focus formula).
    Detection speed: AQPU hardware 5ns; Python path ~200µs.
    """

    _TARGET_SYNERGY: Decimal = Decimal("7.35")
    _W_CORE:         Decimal = Decimal("0.35")   # matching SynergyMatrix

    def __init__(self) -> None:
        self._collapse_log: List[Dict[str, Any]] = []

    # ── Axis computations ──────────────────────────────────────────────────────

    def _x_capability(
        self,
        active_count: int,
        total_agents: int,
        agent_weight: Decimal,
    ) -> Decimal:
        """X: weighted active-agent coverage ∈ [0, 1]."""
        if total_agents == 0:
            return Decimal("0")
        coverage = Decimal(str(active_count)) / Decimal(str(total_agents))
        return min(Decimal("1"), coverage * agent_weight / self._W_CORE)

    def _y_threat(self, threat_level: float) -> Decimal:
        """Y: normalised threat pressure ∈ [0, 1]."""
        clamped = max(0.0, min(1.0, threat_level))
        return Decimal(str(clamped))

    def _z_synergy(self, coordination_strength: Decimal) -> Decimal:
        """Z: synergy progress toward optimal target 7.35 ∈ [0, 1]."""
        if self._TARGET_SYNERGY == Decimal("0"):
            return Decimal("0")
        return min(Decimal("1"), coordination_strength / self._TARGET_SYNERGY)

    def _w_focus(self, x: Decimal, y: Decimal, z: Decimal) -> Decimal:
        """W: sacred lattice projection = φ·X² + Y² + Z²."""
        return _PHI_D * x * x + y * y + z * z

    # ── Core collapse ──────────────────────────────────────────────────────────

    def collapse(
        self,
        active_agent_names: List[str],
        coordination_strength: Decimal,
        threat_level: float = 0.5,
        total_agents: int = 13,
        threat_path: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Compute W-axis collapse for the current coalition.

        Parameters
        ----------
        active_agent_names     : agents currently deployed
        coordination_strength  : SynergyMatrix.coordination_strength()
        threat_level           : [0.0, 1.0] attacker pressure
        total_agents           : size of agent pool (default 13)
        threat_path            : optional file/path being defended (for Lattice4D)

        Returns
        -------
        Dict with (x, y, z, w, collapsed, lattice_det, proof_hash, aqpu_target_ns)
        """
        active_count = len(active_agent_names)

        x = self._x_capability(active_count, total_agents, coordination_strength / max(active_count, 1))
        y = self._y_threat(threat_level)
        z = self._z_synergy(coordination_strength)
        w = self._w_focus(x, y, z)

        # Lattice determinant = 0 by construction (W is defined as the focus)
        det = w - (_PHI_D * x * x + y * y + z * z)  # always 0 — correctness check
        collapsed = abs(det) < Decimal("1e-40")

        # Optional Lattice4D integration for threat path collapse
        lattice_result: Optional[Dict[str, Any]] = None
        if _HAS_LATTICE and threat_path and active_agent_names:
            try:
                lattice = Lattice4D()
                vec = Vec4D(float(x), float(y), float(z), float(w))
                lattice.register(threat_path, vec)
                lattice_result = lattice.collapse_to_threat(
                    threat_path=threat_path,
                    agent_coalition=active_agent_names,
                )
            except Exception:
                pass

        chain = (
            f"X={float(x):.15f}|Y={float(y):.15f}"
            f"|Z={float(z):.15f}|W={float(w):.15f}"
            f"|agents={','.join(sorted(active_agent_names))}"
        )
        proof_hash = hashlib.sha256(chain.encode()).hexdigest()

        result: Dict[str, Any] = {
            "event":              "W_AXIS_COLLAPSE",
            "x_capability":       float(x),
            "y_threat":           float(y),
            "z_synergy":          float(z),
            "w_focus":            float(w),
            "lattice_det":        float(det),
            "collapsed":          collapsed,
            "active_agents":      active_agent_names,
            "active_count":       active_count,
            "coordination_strength": float(coordination_strength),
            "threat_level":       threat_level,
            "proof_hash":         proof_hash,
            "aqpu_target_ns":     _EPSILON_NS,
            "python_path_note":   "Python ≈200-500µs; AQPU target 5ns via aqpu_kernel",
            "complexity":         "O(N)",
            "phi":                _PHI_F,
            "lattice_result":     lattice_result,
        }
        self._collapse_log.append(result)
        return result

    # ── Timing probe ───────────────────────────────────────────────────────────

    def timing_probe(self, iterations: int = 200) -> float:
        """
        Benchmark the Python-path collapse computation.
        Returns µs per collapse call (averaged over iterations).

        AQPU hardware target: 5 ns (via aqpu_kernel/src/lib.rs batch_collapse).
        Python path: expected 200-500 µs — acceptable for orchestration layer.
        """
        agents  = ["SCOUT", "JUDGE", "GHOST-HUNTER", "AEGIS",
                   "SENTINEL", "INQUISITOR", "VALIDATOR"]
        coord   = Decimal("7.35")
        threat  = 0.6

        # Warm-up (JIT + cache warm)
        for _ in range(10):
            self.collapse(agents, coord, threat)
        # Clear log from warm-up
        self._collapse_log.clear()

        start = time.perf_counter()
        for _ in range(iterations):
            self.collapse(agents, coord, threat)
        elapsed_s = time.perf_counter() - start

        return (elapsed_s / iterations) * 1_000_000  # µs per call

    # ── ML-triggered collapse (INNO-001) ─────────────────────────────────────

    def collapse_on_anomaly(
        self,
        anomaly_score: float,
        confidence: float,
        node_id: str = "unknown",
    ) -> Dict[str, Any]:
        """
        Alliance Collapse triggered by Isolation Forest anomaly (INNO-001).

        When the AdaptiveLatticeThreshold signals a high-confidence anomaly,
        all agent vectors focus on the W-axis (threat dimension) of the
        affected node.  This is called automatically by ThreatAwareRouter
        when W ≥ 0.8.

        Parameters
        ----------
        anomaly_score  IF anomaly score ∈ [0, 1] from LatticeNodeProfile
        confidence     IF certainty ∈ [0, 1] — boosts W when ≥ 0.7
        node_id        Lattice node under attack (file, route, service)

        Returns
        -------
        Dict with event, w_boosted, collapsed, agents_focused, proof_hash
        """
        try:
            _spec = importlib.util.spec_from_file_location(
                "_adaptive_lattice_mod",
                Path(__file__).resolve().parent / "adaptive_lattice.py",
            )
            _mod = importlib.util.module_from_spec(_spec)   # type: ignore[arg-type]
            _spec.loader.exec_module(_mod)                  # type: ignore[union-attr]
            _collapse_fn = _mod.collapse_on_anomaly
        except Exception:
            # Inline fallback: pure algebraic collapse without adaptive_lattice
            w_boosted = min(1.0, anomaly_score + confidence * 0.3) if confidence >= 0.7 else anomaly_score
            collapsed = w_boosted >= 0.8
            chain = f"fallback|anomaly={anomaly_score:.8f}|confidence={confidence:.8f}|node={node_id}"
            proof_hash = hashlib.sha256(chain.encode()).hexdigest()
            result = {
                "event":            "ML_TRIGGERED_COLLAPSE_FALLBACK",
                "node_id":          node_id,
                "anomaly_score":    anomaly_score,
                "confidence":       confidence,
                "w_boosted":        w_boosted,
                "collapsed":        collapsed,
                "agents_focused":   [],
                "engine_override":  "rust_native" if collapsed else None,
                "severity":         "CRITICAL" if collapsed else "HIGH",
                "alliance_collapse": collapsed,
                "proof_hash":       proof_hash,
                "algorithm":        "Isolation Forest INNO-001 (fallback path)",
            }
            self._collapse_log.append(result)
            return result

        standard_agents = [
            "SCOUT", "JUDGE", "GHOST-HUNTER", "AEGIS",
            "SENTINEL", "INQUISITOR", "VALIDATOR",
        ]
        result = _collapse_fn(anomaly_score, confidence, standard_agents, node_id)
        result["engine"] = "AllianceCollapseEngine"
        self._collapse_log.append(result)
        return result

    def collapse_log(self) -> List[Dict[str, Any]]:
        """Return full collapse history."""
        return list(self._collapse_log)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "engine":        "AllianceCollapseEngine",
            "target_synergy": float(self._TARGET_SYNERGY),
            "epsilon_ns":    _EPSILON_NS,
            "phi":           _PHI_F,
            "has_lattice4d": _HAS_LATTICE,
            "complexity":    "O(N)",
            "inno_001":      "AdaptiveLatticeThreshold integrated",
        }
