# -*- coding: utf-8 -*-
"""
Extended Metrics Module — Unified Rich Output for A.B.S.O.L.U.T.E. Solvers
═══════════════════════════════════════════════════════════════════════════════

Provides:
  - ExtendedResult dataclass with 11 metrics per solver run
  - measure_solver() wrapper: tracemalloc + perf_counter + energy estimation
  - format_extended_table(): pretty console table with champion markers
  - results_to_json(): JSON-serializable dict for all metrics

Metrics:
  1. Energy (float, 6 decimals)
  2. Time (ms, 2 decimals)
  3. Complexity (n_vars, n_constraints, problem_type)
  4. Champion indicator (★ CHAMPION)
  5. Iterations (if available)
  6. Amplitude P = cos²(2εθ) (6 decimals)
  7. AmplitudeBooster improvement % (if applicable)
  8. Validity (constraint satisfaction)
  9. Optimality gap vs known optimum
  10. Memory peak (tracemalloc, Python-only; Rust/native not included)
  11. Electricity consumed (TDP-based upper bound: 45W × time)

Author: ORACLE — Projection Optimization Theory
Date: 2026-07-26
═══════════════════════════════════════════════════════════════════════════════
"""

import tracemalloc
import time
from dataclasses import dataclass, field, asdict
from typing import Any, Callable, Dict, List, Optional, Tuple


# ══════════════════════════════════════════════════════════════════════════════
# CONSTANTS
# ══════════════════════════════════════════════════════════════════════════════

# Intel Core i5-13420H PBP (Processor Base Power) = 45W
# This is a conservative UPPER BOUND for energy estimation.
CPU_TDP_WATTS = 45.0


# ══════════════════════════════════════════════════════════════════════════════
# DATA STRUCTURES
# ══════════════════════════════════════════════════════════════════════════════

@dataclass
class ProblemMeta:
    """Metadata describing a benchmark problem."""
    problem_type: str           # e.g. "random_qubo", "maxcut", "MIS", "LABS"
    n_vars: int                 # number of binary variables
    n_constraints: int = 0     # number of constraints (0 for unconstrained QUBO)
    known_optimum: Optional[float] = None  # known global minimum (if available)
    description: str = ""      # human-readable problem description


@dataclass
class ExtendedResult:
    """Extended metrics for a single solver run."""
    # Core identification
    solver_name: str
    problem_name: str

    # Metric 1: Final result (energy / objective)
    energy: float = float('inf')

    # Metric 2: Execution time (ms)
    time_ms: float = 0.0

    # Metric 3: Complexity (from ProblemMeta)
    n_vars: int = 0
    n_constraints: int = 0
    problem_type: str = ""

    # Metric 4: Champion flag (set post-hoc)
    is_champion: bool = False

    # Metric 5: Iterations / steps
    iterations: Optional[int] = None

    # Metric 6: Amplitude P = cos²(2εθ)
    amplitude: float = 0.0

    # Metric 7: AmplitudeBooster improvement %
    booster_improvement_pct: Optional[float] = None

    # Metric 8: Validity (constraint satisfaction)
    is_valid: bool = True

    # Metric 9: Optimality gap (%) relative to known optimum
    optimality_gap_pct: Optional[float] = None

    # Metric 10: Memory peak (bytes, Python tracemalloc)
    memory_peak_bytes: int = 0

    # Metric 11: Electricity consumed (Joules, TDP-based)
    energy_consumed_joules: float = 0.0

    # Raw solution (not printed in table, but saved in JSON)
    solution: List[int] = field(default_factory=list)

    # Additional solver-specific data
    extra: Dict[str, Any] = field(default_factory=dict)

    # Error string (empty if OK)
    error: str = ""


# ══════════════════════════════════════════════════════════════════════════════
# MEASUREMENT
# ══════════════════════════════════════════════════════════════════════════════

def measure_solver(
    solver_fn: Callable[..., Dict[str, Any]],
    Q: Any,
    n: int,
    edges: Any,
    solver_name: str,
    problem_name: str,
    problem_meta: ProblemMeta,
) -> ExtendedResult:
    """
    Execute a solver with full instrumentation.

    Wraps solver_fn(Q, n, edges) with:
      - tracemalloc for memory peak
      - perf_counter for timing
      - TDP-based electricity estimation

    Returns ExtendedResult with all metrics filled.
    """
    result = ExtendedResult(
        solver_name=solver_name,
        problem_name=problem_name,
        n_vars=problem_meta.n_vars,
        n_constraints=problem_meta.n_constraints,
        problem_type=problem_meta.problem_type,
    )

    # Start memory tracking
    tracemalloc.start()
    t0 = time.perf_counter()
    try:
        raw = solver_fn(Q, n, edges)
        elapsed_s = time.perf_counter() - t0
    except Exception as e:
        elapsed_s = time.perf_counter() - t0
        result.error = f"{type(e).__name__}: {e}"
        _, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        result.memory_peak_bytes = peak
        result.time_ms = elapsed_s * 1000
        result.energy_consumed_joules = CPU_TDP_WATTS * elapsed_s
        return result
    else:
        _, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()

    # Fill metrics from raw solver output
    result.time_ms = elapsed_s * 1000
    result.memory_peak_bytes = peak
    result.energy_consumed_joules = CPU_TDP_WATTS * elapsed_s

    # Energy
    result.energy = float(raw.get("energy", float('inf')))

    # Amplitude
    result.amplitude = float(raw.get("amplitude", 0.0))

    # Iterations (if reported)
    if "iterations" in raw:
        result.iterations = int(raw["iterations"])
    elif "n_iterations" in raw:
        result.iterations = int(raw["n_iterations"])

    # Solution
    if "solution" in raw:
        result.solution = list(raw["solution"])

    # Optimality gap
    if problem_meta.known_optimum is not None and abs(problem_meta.known_optimum) > 1e-12:
        gap = (result.energy - problem_meta.known_optimum) / abs(problem_meta.known_optimum) * 100
        result.optimality_gap_pct = round(gap, 4)

    # Extra data (anything else from the solver)
    skip_keys = {"solver", "energy", "amplitude", "elapsed_ms", "solution",
                 "iterations", "n_iterations"}
    result.extra = {k: v for k, v in raw.items() if k not in skip_keys}

    return result


def mark_champions(results: List[ExtendedResult]) -> None:
    """Mark the solver(s) with the lowest energy as champion(s)."""
    valid = [r for r in results if not r.error and r.energy != float('inf')]
    if not valid:
        return
    best_energy = min(r.energy for r in valid)
    for r in valid:
        if abs(r.energy - best_energy) < 1e-9:
            r.is_champion = True


def set_validity(results: List[ExtendedResult], validity_fn: Optional[Callable[[ExtendedResult], bool]] = None) -> None:
    """Set is_valid for each result using a custom validation function.

    validity_fn(result) -> bool. If None, all non-error results are VALID.
    """
    for r in results:
        if r.error:
            r.is_valid = False
        elif validity_fn:
            r.is_valid = validity_fn(r)
        else:
            r.is_valid = True


# ══════════════════════════════════════════════════════════════════════════════
# FORMATTING — CONSOLE TABLE
# ══════════════════════════════════════════════════════════════════════════════

def _format_memory(bytes_val: int) -> str:
    """Format bytes as human-readable KB/MB."""
    if bytes_val >= 1_048_576:
        return f"{bytes_val / 1_048_576:.1f} MB"
    elif bytes_val >= 1024:
        return f"{bytes_val / 1024:.1f} KB"
    return f"{bytes_val} B"


def _format_energy_consumed(joules: float) -> str:
    """Format energy as μJ, mJ, or J."""
    if joules < 0.001:
        return f"{joules * 1_000_000:.1f} μJ"
    elif joules < 1.0:
        return f"{joules * 1000:.2f} mJ"
    return f"{joules:.3f} J"


def _format_gap(gap_pct: Optional[float]) -> str:
    """Format optimality gap."""
    if gap_pct is None:
        return "—"
    if abs(gap_pct) < 0.001:
        return "0%"
    return f"{gap_pct:+.2f}%"


def format_extended_table(
    results: List[ExtendedResult],
    problem_meta: ProblemMeta,
    title: Optional[str] = None,
) -> str:
    """
    Format a rich table of extended results for console output.

    Returns multi-line string ready for print().
    """
    lines: List[str] = []

    # Header
    hdr = f"  PROBLEM: {title or results[0].problem_name if results else 'N/A'}"
    hdr += f"  │  Type: {problem_meta.problem_type}"
    hdr += f"  │  Vars: {problem_meta.n_vars}"
    hdr += f"  │  Constraints: {problem_meta.n_constraints}"
    opt_str = f"{problem_meta.known_optimum:.6f}" if problem_meta.known_optimum is not None else "N/A"
    hdr += f"  │  Known Opt: {opt_str}"

    lines.append("╔" + "═" * 146 + "╗")
    lines.append(f"║{hdr:<146s}║")
    lines.append("╠" + "═" * 146 + "╣")

    # Column header
    col = (f"║ {'':2s}{'Solver':<24s}│ {'Energy':>13s} │ {'Time(ms)':>9s} │ "
           f"{'P':>8s} │ {'Iter':>5s} │ {'Memory':>8s} │ "
           f"{'Valid':>7s} │ {'Gap':>8s} │ {'Boost':>6s} │ {'Electr.':>8s} ║")
    lines.append(col)
    lines.append("╠" + "─" * 146 + "╣")

    # Rows
    for r in results:
        if r.error:
            mark = "✗ "
            row = (f"║ {mark}{r.solver_name:<24s}│ {'ERROR':>13s} │ "
                   f"{r.time_ms:>9.2f} │ {'—':>8s} │ {'—':>5s} │ "
                   f"{_format_memory(r.memory_peak_bytes):>8s} │ "
                   f"{'—':>7s} │ {'—':>8s} │ {'—':>6s} │ "
                   f"{_format_energy_consumed(r.energy_consumed_joules):>8s} ║")
        else:
            mark = "★ " if r.is_champion else "  "
            iter_str = f"{r.iterations}" if r.iterations is not None else "—"
            boost_str = f"{r.booster_improvement_pct:+.0f}%" if r.booster_improvement_pct is not None else "—"
            valid_str = "VALID" if r.is_valid else "INVALID"
            row = (f"║ {mark}{r.solver_name:<24s}│ {r.energy:>13.6f} │ "
                   f"{r.time_ms:>9.2f} │ {r.amplitude:>8.6f} │ "
                   f"{iter_str:>5s} │ {_format_memory(r.memory_peak_bytes):>8s} │ "
                   f"{valid_str:>7s} │ {_format_gap(r.optimality_gap_pct):>8s} │ "
                   f"{boost_str:>6s} │ "
                   f"{_format_energy_consumed(r.energy_consumed_joules):>8s} ║")
        lines.append(row)

    lines.append("╚" + "═" * 146 + "╝")
    return "\n".join(lines)


# ══════════════════════════════════════════════════════════════════════════════
# FORMATTING — JSON
# ══════════════════════════════════════════════════════════════════════════════

def results_to_json(
    results: List[ExtendedResult],
    problem_meta: ProblemMeta,
) -> Dict[str, Any]:
    """Convert ExtendedResult list to JSON-serializable dict."""
    return {
        "problem": {
            "type": problem_meta.problem_type,
            "n_vars": problem_meta.n_vars,
            "n_constraints": problem_meta.n_constraints,
            "known_optimum": problem_meta.known_optimum,
            "description": problem_meta.description,
        },
        "solvers": [
            {
                "solver_name": r.solver_name,
                "energy": r.energy if r.energy != float('inf') else None,
                "time_ms": round(r.time_ms, 2),
                "amplitude": round(r.amplitude, 6),
                "iterations": r.iterations,
                "memory_peak_bytes": r.memory_peak_bytes,
                "memory_human": _format_memory(r.memory_peak_bytes),
                "is_valid": r.is_valid,
                "is_champion": r.is_champion,
                "optimality_gap_pct": r.optimality_gap_pct,
                "booster_improvement_pct": r.booster_improvement_pct,
                "energy_consumed_joules": round(r.energy_consumed_joules, 9),
                "energy_consumed_human": _format_energy_consumed(r.energy_consumed_joules),
                "error": r.error or None,
                "extra": r.extra if r.extra else None,
            }
            for r in results
        ],
    }
