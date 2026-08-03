"""
INNO-001: Adaptive 4D Lattice Thresholds
=========================================

Replaces the static 5×10⁻⁹ determinant-change threshold with per-node
dynamic thresholds learned by an Isolation Forest model.

Architecture:
  LatticeNodeProfile   — per-node history + per-node IF model
  AdaptiveLatticeThreshold — registry of all node profiles
  ThreatAwareRouter    — maps W-coordinate to engine selection
  collapse_on_anomaly  — exported helper for AllianceCollapseEngine

Primary backend: scikit-learn IsolationForest (requires numpy, already in
  holomisha/server/requirements.txt).
Fallback backend: pure-Python IsolationForest from adaptive_threshold.py
  (same module, imported via spec_from_file_location).

Expected outcomes (Phase 1B, Days 4-7):
  - False-positive rate  ↓ 60 %
  - Real-threat detection ↑ 40 %
  - Verdict certainty    = 1.0  (when W-routing forces rust_native)
"""
from __future__ import annotations

import hashlib
import importlib.util
import math
import time
from collections import deque
from decimal import Decimal, getcontext
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

getcontext().prec = 50

# ── Sacred constants ──────────────────────────────────────────────────────────
_PHI_D: Decimal = (Decimal("1") + Decimal("5").sqrt()) / Decimal("2")
_PHI_F: float = float(_PHI_D)

# Static baseline (replaces the previous hard-coded 5×10⁻⁹ everywhere)
_BASE_EPSILON: Decimal = Decimal("5E-9")

# Minimum samples before the IF model is active; below this we use std-dev guard
_MIN_HISTORY: int = 10

# W-axis routing thresholds
_W_HIGH_THREAT: float = 0.8   # → rust_native
_W_MED_THREAT:  float = 0.5   # → wasm_log (enhanced verification)

# ── scikit-learn backend (preferred) ──────────────────────────────────────────
try:
    from sklearn.ensemble import IsolationForest as _SKLearnIF  # type: ignore
    import numpy as _np                                         # type: ignore
    _SKLEARN_AVAILABLE = True
except ImportError:
    _SKLEARN_AVAILABLE = False
    _SKLearnIF = None  # type: ignore[assignment]
    _np = None        # type: ignore[assignment]

# ── Pure-Python fallback backend ──────────────────────────────────────────────
_PURE_IF_CLASS = None

def _load_pure_if() -> Optional[type]:
    """Lazy-load IsolationForest from adaptive_threshold.py (pure Python)."""
    global _PURE_IF_CLASS
    if _PURE_IF_CLASS is not None:
        return _PURE_IF_CLASS
    try:
        spec = importlib.util.spec_from_file_location(
            "_adaptive_threshold_module",
            Path(__file__).resolve().parent / "adaptive_threshold.py",
        )
        mod = importlib.util.module_from_spec(spec)   # type: ignore[arg-type]
        spec.loader.exec_module(mod)                  # type: ignore[union-attr]
        _PURE_IF_CLASS = mod.IsolationForest
        return _PURE_IF_CLASS
    except Exception:
        return None


# ── LatticeNodeProfile ────────────────────────────────────────────────────────

class LatticeNodeProfile:
    """
    Per-node adaptive threshold profile.

    Tracks the history of 4D lattice determinant values for one node and
    maintains a fitted Isolation Forest that separates normal operational
    noise from genuine lattice deformation (attack signal).

    Axes that feed det:
        X: Infrastructure   Y: Logic
        Z: Data             W: Threat (W = φ·X² + Y² + Z²)
        det = W − (φ·X² + Y² + Z²)  → nominally 0; attacker deforms this

    Parameters
    ----------
    node_id : str
        Unique identifier (file path, service name, API route, …)
    window : int
        Rolling history size.  Older samples are discarded automatically.
    contamination : float
        Expected fraction of anomalous samples in training data (0.0–0.5).
    n_estimators : int
        Number of isolation trees (sklearn) or pure-IF trees.
    """

    def __init__(
        self,
        node_id: str,
        window: int = 200,
        contamination: float = 0.05,
        n_estimators: int = 100,
    ) -> None:
        self.node_id        = node_id
        self._window        = window
        self._contamination = contamination
        self._n_estimators  = n_estimators

        self._history: deque = deque(maxlen=window)
        self._fitted   = False
        self._sk_model = None     # sklearn IF instance
        self._pure_if  = None     # pure-Python IF instance
        self._backend  = "none"   # "sklearn" | "pure_python" | "stddev" | "none"

        # Stddev fallback state (populated during fit)
        self._mean: float = 0.0
        self._std:  float = 1e-12

    # ── recording ──────────────────────────────────────────────────────────────

    def record(self, det_value: float) -> None:
        """Add a determinant observation and re-fit if sufficient history."""
        self._history.append(float(det_value))
        if len(self._history) >= _MIN_HISTORY:
            self._fit()

    # ── fitting ────────────────────────────────────────────────────────────────

    def _fit(self) -> None:
        vals = list(self._history)
        n = len(vals)
        if n < _MIN_HISTORY:
            return

        if _SKLEARN_AVAILABLE:
            X = _np.array(vals).reshape(-1, 1)
            self._sk_model = _SKLearnIF(
                n_estimators=self._n_estimators,
                contamination=self._contamination,
                random_state=42,
                n_jobs=1,
            )
            self._sk_model.fit(X)
            self._backend = "sklearn"
        else:
            PureIF = _load_pure_if()
            if PureIF is not None:
                # pure-Python IF expects List[List[float]]
                X_list = [[v] for v in vals]
                self._pure_if = PureIF(
                    n_estimators=self._n_estimators,
                    max_samples=min(256, n),
                    contamination=self._contamination,
                    seed=42,
                )
                self._pure_if.fit(X_list)
                self._backend = "pure_python"
            else:
                # Last resort: stddev-based anomaly scoring
                self._mean = sum(vals) / n
                variance = sum((v - self._mean) ** 2 for v in vals) / n
                self._std = math.sqrt(variance) if variance > 0 else 1e-12
                self._backend = "stddev"

        self._fitted = True

    # ── scoring ────────────────────────────────────────────────────────────────

    def _magnitude_score(self, det_value: float) -> float:
        """
        Secondary signal: how many orders-of-magnitude is det_value
        outside the observed training range?

        Catches extreme outliers that Isolation Forest misses when
        the training data has near-zero variance (e.g., all values identical).
        Returns [0.0, 1.0]: 0.0 = within range, → 1.0 as ratio grows.
        """
        if not self._history:
            return 0.0
        vals = [abs(v) for v in self._history]
        max_val = max(vals) or float(_BASE_EPSILON)
        ratio = abs(det_value) / max_val
        if ratio <= 10.0:
            return 0.0
        # log10(ratio) / 6 → score reaches 1.0 at ratio = 10^6 (6 OOM outside)
        return min(1.0, math.log10(ratio) / 6.0)

    def anomaly_score(self, det_value: float) -> float:
        """
        Confidence that det_value is an anomaly, ∈ [0.0, 1.0].
        0.0 = perfectly normal, 1.0 = certain attack deformation.

        Combines two signals:
          1. Isolation Forest score (structural patterns)
          2. Magnitude ratio score (extreme OOM deviation from training range)
        Returns max of both — either detector can trigger.
        """
        if not self._fitted:
            return 0.0

        if self._backend == "sklearn" and self._sk_model is not None:
            # predict: +1 = inlier (normal), -1 = outlier (anomaly)
            prediction = int(self._sk_model.predict([[det_value]])[0])
            raw = float(self._sk_model.decision_function([[det_value]])[0])
            if prediction == -1:
                # Anomaly: score ∈ [0.5, 1.0] — deeper negative = higher score
                if_score = min(1.0, 0.5 + abs(raw) * 2.0)
            else:
                # Normal per IF: score ∈ [0.0, 0.5)
                if_score = max(0.0, min(0.49, 0.5 - abs(raw) * 0.5))
            return max(if_score, self._magnitude_score(det_value))

        if self._backend == "pure_python" and self._pure_if is not None:
            score = self._pure_if.score([det_value])
            if_score = max(0.0, min(1.0, (score - 0.5) * 2.0))
            return max(if_score, self._magnitude_score(det_value))

        if self._backend == "stddev":
            z = abs(det_value - self._mean) / (self._std or 1e-12)
            return min(1.0, z / 3.0)   # 3σ → confidence = 1.0

        return 0.0

    def is_anomaly(self, det_value: float) -> bool:
        """True if det_value is anomalous given learned node history."""
        if not self._fitted:
            return abs(det_value) > float(_BASE_EPSILON)
        return self.anomaly_score(det_value) > 0.5

    def dynamic_epsilon(self) -> Decimal:
        """
        Adaptive detection threshold for this node.

        Nodes with stable history get tighter thresholds; volatile nodes
        get wider thresholds to reduce false positives.
        """
        if not self._fitted or len(self._history) < _MIN_HISTORY:
            return _BASE_EPSILON

        vals = list(self._history)
        n = len(vals)
        mean = sum(vals) / n
        std = math.sqrt(sum((v - mean) ** 2 for v in vals) / n) if n > 1 else 1e-12
        std = max(std, 1e-15)

        # factor: 1.0 when std == _BASE_EPSILON, <1 when node is quiet (tighter),
        # >1 when node is volatile (wider)
        ratio = std / float(_BASE_EPSILON)
        # Clamp: never tighter than 0.1× or wider than 100× baseline
        factor = max(0.1, min(100.0, ratio))
        return _BASE_EPSILON * Decimal(str(factor))

    def w_coordinate(self, det_value: float) -> float:
        """
        Map anomaly score to W-axis threat coordinate ∈ [0.0, 1.0].

        W-axis drives Threat-Aware Routing:
          W ≥ 0.8  →  Rust Native (max verification, Alliance Collapse)
          W ≥ 0.5  →  WASM Log (enhanced verification)
          W < 0.5  →  normal Poincaré routing
        """
        return self.anomaly_score(det_value)

    def history_size(self) -> int:
        return len(self._history)

    def proof_hash(self) -> str:
        """SHA-256 audit fingerprint of current model state."""
        state = (
            f"node={self.node_id}"
            f"|history={self.history_size()}"
            f"|fitted={self._fitted}"
            f"|backend={self._backend}"
            f"|epsilon={float(self.dynamic_epsilon()):.15e}"
        )
        return hashlib.sha256(state.encode()).hexdigest()

    def to_dict(self) -> Dict[str, Any]:
        return {
            "node_id":       self.node_id,
            "history_size":  self.history_size(),
            "fitted":        self._fitted,
            "backend":       self._backend,
            "dynamic_epsilon": float(self.dynamic_epsilon()),
            "base_epsilon":  float(_BASE_EPSILON),
            "proof_hash":    self.proof_hash(),
        }


# ── AdaptiveLatticeThreshold ──────────────────────────────────────────────────

class AdaptiveLatticeThreshold:
    """
    Registry of per-node LatticeNodeProfiles.

    Replaces the single global epsilon=5×10⁻⁹ with individual adaptive
    thresholds that each node self-calibrates via Isolation Forest.

    Usage
    -----
        alt = AdaptiveLatticeThreshold()
        alt.record("api/routes/pharma.py", det_value=1.2e-10)
        w = alt.w_coordinate("api/routes/pharma.py", det_value=3.5e-8)
        # w > 0.8 → Threat-Aware Routing will force Rust Native
    """

    def __init__(
        self,
        window: int = 200,
        contamination: float = 0.05,
        n_estimators: int = 100,
    ) -> None:
        self._nodes: Dict[str, LatticeNodeProfile] = {}
        self._window        = window
        self._contamination = contamination
        self._n_estimators  = n_estimators

    def get_node(self, node_id: str) -> LatticeNodeProfile:
        if node_id not in self._nodes:
            self._nodes[node_id] = LatticeNodeProfile(
                node_id,
                window=self._window,
                contamination=self._contamination,
                n_estimators=self._n_estimators,
            )
        return self._nodes[node_id]

    def record(self, node_id: str, det_value: float) -> None:
        self.get_node(node_id).record(det_value)

    def is_anomaly(self, node_id: str, det_value: float) -> bool:
        return self.get_node(node_id).is_anomaly(det_value)

    def anomaly_score(self, node_id: str, det_value: float) -> float:
        return self.get_node(node_id).anomaly_score(det_value)

    def w_coordinate(self, node_id: str, det_value: float) -> float:
        return self.get_node(node_id).w_coordinate(det_value)

    def dynamic_epsilon(self, node_id: str) -> Decimal:
        return self.get_node(node_id).dynamic_epsilon()

    def global_threat_w(self) -> float:
        """
        Aggregate W-axis threat across all registered nodes.
        Returns the maximum anomaly score (worst-case threat).
        """
        if not self._nodes:
            return 0.0
        return max(
            node.anomaly_score(0.0)   # 0.0 ≈ nominal det → safe baseline query
            for node in self._nodes.values()
        )

    def node_count(self) -> int:
        return len(self._nodes)

    def fitted_node_count(self) -> int:
        return sum(1 for n in self._nodes.values() if n._fitted)

    def proof_hash(self) -> str:
        """Aggregate SHA-256 over all node proofs."""
        combined = "|".join(
            sorted(n.proof_hash() for n in self._nodes.values())
        )
        return hashlib.sha256(combined.encode()).hexdigest()

    def to_dict(self) -> Dict[str, Any]:
        return {
            "nodes":              self.node_count(),
            "fitted_nodes":       self.fitted_node_count(),
            "sklearn_available":  _SKLEARN_AVAILABLE,
            "base_epsilon":       float(_BASE_EPSILON),
            "w_high_threat":      _W_HIGH_THREAT,
            "w_med_threat":       _W_MED_THREAT,
            "proof_hash":         self.proof_hash(),
            "algorithm":          "Isolation Forest (Liu, Ting & Zhou 2008)",
            "primary_backend":    "sklearn" if _SKLEARN_AVAILABLE else "pure_python",
        }


# ── ThreatAwareRouter ─────────────────────────────────────────────────────────

class ThreatAwareRouter:
    """
    Maps the W-axis threat coordinate to an engine selection override.

    This is the bridge between the 4D Lattice adaptive threshold and the
    A.B.S.O.L.U.T.E. engine routing pipeline.

    W-coordinate → Engine:
      W ≥ 0.8  →  "rust_native"            (max verification + Alliance Collapse)
      W ≥ 0.5  →  "wasm_log"               (enhanced verification path)
      W < 0.5  →  None                      (normal Poincaré routing, no override)

    The returned engine name is compatible with _engine_override_cv in
    api/routes/_engine_shared.py.
    """

    def route(self, w_threat: float) -> Optional[str]:
        """
        Returns engine override string or None (no override = Poincaré routing).
        """
        if w_threat >= _W_HIGH_THREAT:
            return "rust_native"
        if w_threat >= _W_MED_THREAT:
            return "wasm_log"
        return None

    def should_trigger_alliance_collapse(self, w_threat: float) -> bool:
        """True when W is high enough to trigger Alliance Collapse Engine."""
        return w_threat >= _W_HIGH_THREAT

    def severity_label(self, w_threat: float) -> str:
        """Human-readable severity for logging / audit trail."""
        if w_threat >= _W_HIGH_THREAT:
            return "CRITICAL"
        if w_threat >= _W_MED_THREAT:
            return "HIGH"
        if w_threat >= 0.3:
            return "MEDIUM"
        return "LOW"

    def to_dict(self, w_threat: float) -> Dict[str, Any]:
        return {
            "w_threat":         w_threat,
            "engine_override":  self.route(w_threat),
            "severity":         self.severity_label(w_threat),
            "alliance_collapse": self.should_trigger_alliance_collapse(w_threat),
            "w_high_threshold": _W_HIGH_THREAT,
            "w_med_threshold":  _W_MED_THREAT,
        }


# ── collapse_on_anomaly helper (used by AllianceCollapseEngine) ───────────────

def collapse_on_anomaly(
    anomaly_score: float,
    confidence: float,
    active_agents: List[str],
    node_id: str = "unknown",
) -> Dict[str, Any]:
    """
    Produce an Alliance Collapse result focused on the W-axis when the
    Isolation Forest signals an anomaly.

    When confidence ≥ 0.7:
      - All agent vectors focus on W-axis (threat dimension)
      - W-coordinate is boosted: W_boosted = min(1.0, W_base + confidence×0.3)
      - Alliance Collapse is triggered immediately (no waiting for threshold)

    Parameters
    ----------
    anomaly_score   Raw IF anomaly score ∈ [0, 1]
    confidence      Certainty of the anomaly signal ∈ [0, 1]
    active_agents   List of agent names currently deployed
    node_id         The lattice node being defended

    Returns
    -------
    Dict with event, w_boosted, collapsed, agents_focused, proof_hash
    """
    router = ThreatAwareRouter()

    # Base W from anomaly score
    w_base = float(anomaly_score)
    # Boost if confidence is high — certainty pulls W toward 1.0
    w_boosted = min(1.0, w_base + confidence * 0.3) if confidence >= 0.7 else w_base

    # All agents re-orient to W-axis (W-focus protocol)
    agents_focused = list(active_agents)

    # Collapse condition: W ≥ W_HIGH_THREAT triggers Alliance Collapse
    collapsed = w_boosted >= _W_HIGH_THREAT

    chain = (
        f"anomaly={anomaly_score:.8f}|confidence={confidence:.8f}"
        f"|w_boosted={w_boosted:.8f}|node={node_id}"
        f"|agents={','.join(sorted(active_agents))}"
    )
    proof_hash = hashlib.sha256(chain.encode()).hexdigest()

    return {
        "event":            "ML_TRIGGERED_COLLAPSE",
        "node_id":          node_id,
        "anomaly_score":    anomaly_score,
        "confidence":       confidence,
        "w_boosted":        w_boosted,
        "collapsed":        collapsed,
        "agents_focused":   agents_focused,
        "engine_override":  router.route(w_boosted),
        "severity":         router.severity_label(w_boosted),
        "alliance_collapse": router.should_trigger_alliance_collapse(w_boosted),
        "proof_hash":       proof_hash,
        "algorithm":        "Isolation Forest INNO-001",
    }


# ── Module-level singleton ────────────────────────────────────────────────────

_global_alt = AdaptiveLatticeThreshold()
_global_router = ThreatAwareRouter()


def get_adaptive_threshold() -> AdaptiveLatticeThreshold:
    """Process-wide singleton. Thread-safe for read-heavy workloads."""
    return _global_alt


def get_threat_router() -> ThreatAwareRouter:
    return _global_router
