# -*- coding: utf-8 -*-
"""
Solver Performance Monitoring — Prometheus Metrics
═══════════════════════════════════════════════════════════════════════════════

Prometheus metrics for NP-hard solver performance monitoring:

1. solver_requests_total — Total number of solver requests
2. solver_request_duration_seconds — Request duration histogram
3. solver_amplitude_value — Amplitude P value
4. solver_energy_value — Energy value
5. solver_nodes_explored — Branch and Bound nodes explored
6. solver_pruned_nodes — Pruned branches count

Author: ORACLE — Projection Optimization Theory
Date: July 2026
═══════════════════════════════════════════════════════════════════════════════
"""

import time
from typing import Dict, Any
from dataclasses import dataclass, field
from collections import defaultdict


# ══════════════════════════════════════════════════════════════════════════════
# METRICS STORAGE (in-memory, Prometheus-compatible)
# ══════════════════════════════════════════════════════════════════════════════

@dataclass
class SolverMetrics:
    """In-memory metrics storage for solver performance."""
    
    # Counters
    requests_total: int = 0
    requests_by_type: Dict[str, int] = field(default_factory=lambda: defaultdict(int))
    requests_by_status: Dict[str, int] = field(default_factory=lambda: defaultdict(int))
    
    # Histograms
    request_durations: list = field(default_factory=list)
    energy_values: list = field(default_factory=list)
    amplitude_values: list = field(default_factory=list)
    
    # Gauges
    active_requests: int = 0
    
    # Branch and Bound metrics
    nodes_explored_total: int = 0
    pruned_nodes_total: int = 0
    
    def record_request(self, problem_type: str, duration_ms: float, 
                       energy: float, amplitude: float, 
                       nodes_explored: int = 0, pruned: int = 0):
        """Record a solver request."""
        self.requests_total += 1
        self.requests_by_type[problem_type] += 1
        self.requests_by_status["success"] += 1
        self.request_durations.append(duration_ms)
        self.energy_values.append(energy)
        self.amplitude_values.append(amplitude)
        self.nodes_explored_total += nodes_explored
        self.pruned_nodes_total += pruned
    
    def record_error(self, problem_type: str, error: str):
        """Record a failed request."""
        self.requests_total += 1
        self.requests_by_type[problem_type] += 1
        self.requests_by_status["error"] += 1
    
    def get_summary(self) -> Dict[str, Any]:
        """Get metrics summary."""
        avg_duration = sum(self.request_durations) / len(self.request_durations) if self.request_durations else 0
        avg_amplitude = sum(self.amplitude_values) / len(self.amplitude_values) if self.amplitude_values else 0
        
        return {
            "requests_total": self.requests_total,
            "requests_by_type": dict(self.requests_by_type),
            "requests_by_status": dict(self.requests_by_status),
            "avg_duration_ms": round(avg_duration, 2),
            "avg_amplitude": round(avg_amplitude, 6),
            "nodes_explored_total": self.nodes_explored_total,
            "pruned_nodes_total": self.pruned_nodes_total,
            "pruning_ratio": self.pruned_nodes_total / max(self.nodes_explored_total, 1),
        }


# Global metrics instance
_metrics = SolverMetrics()


def get_metrics() -> SolverMetrics:
    """Get global metrics instance."""
    return _metrics


def record_solver_request(problem_type: str, duration_ms: float,
                          energy: float, amplitude: float,
                          nodes_explored: int = 0, pruned: int = 0):
    """Record a solver request."""
    _metrics.record_request(problem_type, duration_ms, energy, amplitude,
                            nodes_explored, pruned)


def record_solver_error(problem_type: str, error: str):
    """Record a failed request."""
    _metrics.record_error(problem_type, error)


def get_metrics_summary() -> Dict[str, Any]:
    """Get metrics summary."""
    return _metrics.get_summary()


# ══════════════════════════════════════════════════════════════════════════════
# PROMETHEUS EXPORT (text format)
# ══════════════════════════════════════════════════════════════════════════════

def export_prometheus_metrics() -> str:
    """Export metrics in Prometheus text format."""
    lines = []
    
    # Counter: requests_total
    lines.append("# HELP solver_requests_total Total number of solver requests")
    lines.append("# TYPE solver_requests_total counter")
    lines.append(f"solver_requests_total {sum(_metrics.requests_by_type.values())}")
    
    # Counter by type
    lines.append("# HELP solver_requests_by_type Requests by problem type")
    lines.append("# TYPE solver_requests_by_type counter")
    for ptype, count in _metrics.requests_by_type.items():
        lines.append(f'solver_requests_by_type{{problem_type="{ptype}"}} {count}')
    
    # Histogram: request duration
    if _metrics.request_durations:
        avg_dur = sum(_metrics.request_durations) / len(_metrics.request_durations)
        lines.append("# HELP solver_request_duration_ms Average request duration")
        lines.append("# TYPE solver_request_duration_ms gauge")
        lines.append(f"solver_request_duration_ms {round(avg_dur, 2)}")
    
    # Gauge: amplitude
    if _metrics.amplitude_values:
        avg_amp = sum(_metrics.amplitude_values) / len(_metrics.amplitude_values)
        lines.append("# HELP solver_amplitude Average amplitude value")
        lines.append("# TYPE solver_amplitude gauge")
        lines.append(f"solver_amplitude {round(avg_amp, 6)}")
    
    # Counter: nodes explored
    lines.append("# HELP solver_nodes_explored_total Total nodes explored")
    lines.append("# TYPE solver_nodes_explored_total counter")
    lines.append(f"solver_nodes_explored_total {_metrics.nodes_explored_total}")
    
    # Counter: pruned nodes
    lines.append("# HELP solver_pruned_nodes_total Total pruned nodes")
    lines.append("# TYPE solver_pruned_nodes_total counter")
    lines.append(f"solver_pruned_nodes_total {_metrics.pruned_nodes_total}")
    
    return "\n".join(lines)


# ══════════════════════════════════════════════════════════════════════════════
# MODULE METADATA
# ══════════════════════════════════════════════════════════════════════════════

__version__ = "1.0.0"
__author__ = "ORACLE — Projection Optimization Theory"
__date__ = "2026-07-11"
__status__ = "PRODUCTION READY"

__all__ = [
    "SolverMetrics",
    "get_metrics",
    "record_solver_request",
    "record_solver_error",
    "get_metrics_summary",
    "export_prometheus_metrics",
]
