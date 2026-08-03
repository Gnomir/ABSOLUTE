"""
AdaptiveThresholdManager — Dynamic threat threshold via Isolation Forest
=========================================================================

Pure Python (stdlib only). No numpy. No sklearn.

Algorithm:
  - Ring buffer stores last N threat score records
  - IsolationForest: ensemble of random-split trees
  - Anomaly score: s = 2^(-mean_path / c(N))  [Liu, Ting & Zhou 2008]
  - Dynamic threshold: contamination percentile of scores on training data

Usage:
    mgr = AdaptiveThresholdManager(window=100, n_trees=50, contamination=0.05)
    mgr.record({"deviation": 0.12, "added": 1, "removed": 0})
    threshold = mgr.current_threshold()   # float [0.0, 1.0]
    is_anom   = mgr.is_anomaly(record)    # bool
"""
from __future__ import annotations

import hashlib
import math
import random
from collections import deque
from decimal import Decimal, getcontext
from typing import Any, Deque, Dict, List, Optional

getcontext().prec = 50


# ── Harmonic number ───────────────────────────────────────────────────────────

def _harmonic(n: int) -> float:
    """H(n) = 1 + 1/2 + ... + 1/n."""
    if n <= 0:
        return 0.0
    if n <= 20:
        return sum(1.0 / k for k in range(1, n + 1))
    # Euler-Mascheroni asymptotic for large n
    return math.log(n) + 0.5772156649015328 + 1.0 / (2 * n)


def _expected_path_length(n: int) -> float:
    """
    c(N) = 2·H(N-1) - 2·(N-1)/N
    Average BST unsuccessful search path length — normalisation constant.
    """
    if n <= 1:
        return 1.0
    return 2.0 * _harmonic(n - 1) - 2.0 * (n - 1) / n


# ── Isolation Tree ────────────────────────────────────────────────────────────

class _IsolationNode:
    __slots__ = ("left", "right", "feature", "split", "size")

    def __init__(self) -> None:
        self.left:    Optional["_IsolationNode"] = None
        self.right:   Optional["_IsolationNode"] = None
        self.feature: int   = 0
        self.split:   float = 0.0
        self.size:    int   = 0   # leaf: number of samples isolated here


class _IsolationTree:
    """Single random-split isolation tree."""

    def __init__(self, max_depth: int, rng: random.Random) -> None:
        self._max_depth = max_depth
        self._rng = rng
        self._root: Optional[_IsolationNode] = None

    def fit(self, data: List[List[float]]) -> "_IsolationTree":
        self._root = self._build(data, depth=0)
        return self

    def _build(self, data: List[List[float]], depth: int) -> _IsolationNode:
        node = _IsolationNode()
        node.size = len(data)

        if depth >= self._max_depth or len(data) <= 1:
            return node  # leaf

        n_features = len(data[0])
        feature = self._rng.randrange(n_features)
        values = [row[feature] for row in data]
        lo, hi = min(values), max(values)

        if lo >= hi:
            return node  # degenerate split — treat as leaf

        split = self._rng.uniform(lo, hi)
        node.feature = feature
        node.split   = split

        left_data  = [row for row in data if row[feature] <  split]
        right_data = [row for row in data if row[feature] >= split]

        node.left  = self._build(left_data,  depth + 1)
        node.right = self._build(right_data, depth + 1)
        return node

    def path_length(self, sample: List[float]) -> float:
        return self._traverse(self._root, sample, 0)

    def _traverse(self, node: Optional[_IsolationNode], sample: List[float], depth: int) -> float:
        if node is None or node.left is None:
            sz = node.size if node else 1
            return depth + _expected_path_length(sz)
        if sample[node.feature] < node.split:
            return self._traverse(node.left,  sample, depth + 1)
        return self._traverse(node.right, sample, depth + 1)


# ── Isolation Forest ──────────────────────────────────────────────────────────

class IsolationForest:
    """
    Ensemble of IsolationTrees for anomaly detection.
    Pure Python — no numpy, no sklearn.

    Anomaly score s ∈ (0, 1]:
      s → 1.0 means highly anomalous (isolated early)
      s → 0.5 means normal (deep in the tree)
    """

    def __init__(
        self,
        n_estimators: int   = 50,
        max_samples:  int   = 256,
        contamination: float = 0.05,
        seed:         int   = 42,
    ) -> None:
        self.n_estimators  = n_estimators
        self.max_samples   = max_samples
        self.contamination = contamination
        self._rng          = random.Random(seed)
        self._trees:       List[_IsolationTree] = []
        self._c_n:         float = 1.0
        self._threshold:   float = 0.5
        self._fitted:      bool  = False

    def fit(self, data: List[List[float]]) -> "IsolationForest":
        if not data:
            return self

        n = len(data)
        subsample = min(self.max_samples, n)
        max_depth = math.ceil(math.log2(max(subsample, 2)))
        self._c_n = _expected_path_length(subsample)

        self._trees = []
        for _ in range(self.n_estimators):
            if n >= subsample:
                sample = self._rng.sample(data, subsample)
            else:
                sample = data[:]
            tree_rng = random.Random(self._rng.randint(0, 2**31))
            tree = _IsolationTree(max_depth, tree_rng).fit(sample)
            self._trees.append(tree)

        # Set threshold at (1 - contamination) percentile of training scores
        scores = sorted(self._score(row) for row in data)
        idx = max(0, int(len(scores) * (1.0 - self.contamination)) - 1)
        self._threshold = scores[idx] if scores else 0.5
        self._fitted = True
        return self

    def _mean_path(self, sample: List[float]) -> float:
        if not self._trees:
            return 1.0
        return sum(t.path_length(sample) for t in self._trees) / len(self._trees)

    def _score(self, sample: List[float]) -> float:
        if self._c_n <= 0:
            return 0.5
        return 2.0 ** (-self._mean_path(sample) / self._c_n)

    def score(self, sample: List[float]) -> float:
        """Anomaly score ∈ (0, 1]. Higher = more anomalous."""
        return self._score(sample)

    def predict(self, sample: List[float]) -> bool:
        """True if sample is an anomaly (score > threshold)."""
        return self._score(sample) > self._threshold

    @property
    def threshold(self) -> float:
        return self._threshold

    @property
    def fitted(self) -> bool:
        return self._fitted


# ── Feature vector ────────────────────────────────────────────────────────────

def _vectorize(record: Dict[str, Any]) -> List[float]:
    """
    Convert a threat record to a 5-dimensional feature vector:
    [deviation, added_routes, removed_routes, risk_total, findings_count]
    """
    return [
        float(record.get("deviation",   0.0)),
        float(record.get("added",       0.0)),
        float(record.get("removed",     0.0)),
        float(record.get("risk_total",  0.0)),
        float(record.get("findings",    0.0)),
    ]


# ── Adaptive Threshold Manager ────────────────────────────────────────────────

class AdaptiveThresholdManager:
    """
    Manages dynamic threat detection thresholds using Isolation Forest.

    Replaces static severity thresholds (0.5 / 0.2 / 0.05) in SentinelAdapter
    with an ML-learned threshold that adapts to the node's threat history.

    Falls back to static percentile threshold when history < MIN_HISTORY.

    Thread-safety: single-threaded (deque + re-fit on each record call).
    """

    MIN_HISTORY: int = 10  # records needed before Isolation Forest activates

    def __init__(
        self,
        window:       int   = 100,
        n_trees:      int   = 50,
        contamination: float = 0.05,
        seed:         int   = 42,
    ) -> None:
        self._window       = window
        self._contamination = contamination
        self._history: Deque[Dict[str, Any]] = deque(maxlen=window)
        self._forest = IsolationForest(
            n_estimators=n_trees,
            max_samples=min(256, window),
            contamination=contamination,
            seed=seed,
        )

    # ── Public API ─────────────────────────────────────────────────────────

    def _refit(self) -> None:
        """Re-fit Isolation Forest on current history window."""
        vectors = [_vectorize(r) for r in self._history]
        self._forest.fit(vectors)

    def record(self, threat_record: Dict[str, Any]) -> None:
        """Add a threat observation. Refits the forest if enough history."""
        self._history.append(threat_record)
        if len(self._history) >= self.MIN_HISTORY:
            self._refit()

    def current_threshold(self) -> float:
        """
        Dynamic anomaly threshold.
        Returns Isolation Forest percentile threshold if fitted,
        else fallback static percentile over recorded deviations.
        """
        if self._forest.fitted:
            return self._forest.threshold
        if self._history:
            devs = sorted(float(r.get("deviation", 0.0)) for r in self._history)
            idx = max(0, int(len(devs) * (1.0 - self._contamination)) - 1)
            return devs[idx]
        return 0.5

    def is_anomaly(self, threat_record: Dict[str, Any]) -> bool:
        """True if the record is anomalous given learned history."""
        if self._forest.fitted:
            return self._forest.predict(_vectorize(threat_record))
        return float(threat_record.get("deviation", 0.0)) > self.current_threshold()

    def anomaly_score(self, threat_record: Dict[str, Any]) -> float:
        """Raw anomaly score ∈ (0, 1]. Higher = more anomalous."""
        if self._forest.fitted:
            return self._forest.score(_vectorize(threat_record))
        return float(threat_record.get("deviation", 0.0))

    def dynamic_severity(self, threat_record: Dict[str, Any]) -> str:
        """
        Compute severity using dynamic threshold instead of static brackets.
        Returns: CRITICAL | HIGH | MEDIUM | LOW
        """
        score = self.anomaly_score(threat_record)
        threshold = self.current_threshold()
        # Scale score relative to threshold
        if score > threshold * 1.8:
            return "CRITICAL"
        if score > threshold * 1.3:
            return "HIGH"
        if score > threshold:
            return "MEDIUM"
        return "LOW"

    def history_size(self) -> int:
        return len(self._history)

    def is_fitted(self) -> bool:
        return self._forest.fitted

    def proof_hash(self) -> str:
        """SHA-256 fingerprint of current threshold state (for audit trail)."""
        state = (
            f"threshold={self.current_threshold():.12f}"
            f"|history={self.history_size()}"
            f"|fitted={self._forest.fitted}"
            f"|contamination={self._contamination}"
        )
        return hashlib.sha256(state.encode()).hexdigest()

    def to_dict(self) -> Dict[str, Any]:
        return {
            "dynamic_threshold":   self.current_threshold(),
            "history_size":        self.history_size(),
            "forest_fitted":       self._forest.fitted,
            "contamination":       self._contamination,
            "window":              self._window,
            "min_history":         self.MIN_HISTORY,
            "proof_hash":          self.proof_hash(),
            "complexity":          "O(N·log N) fit, O(log N) predict",
            "algorithm":           "Isolation Forest (Liu, Ting & Zhou 2008)",
        }
