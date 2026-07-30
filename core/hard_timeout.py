# -*- coding: utf-8 -*-
"""
Hard Timeout — Process-Based Deadline Enforcement for Solver Calls

Found during penalty-gap stress testing (session 221): every benchmark
harness in experiments/ (qoblib_2026_benchmark.py, ultimate_solver_arena.py,
exotic_problem_arena.py) enforces its declared per-problem time limit with
    concurrent.futures.ThreadPoolExecutor + future.result(timeout=...)
and, on TimeoutError, calls executor.shutdown(wait=False, cancel_futures=True).

That call does NOT stop a thread that has already started running — CPython
threads cannot be killed from the outside, and cancel_futures only cancels
futures that have not yet begun executing. A solver stuck past its declared
deadline keeps consuming a full CPU core for its ENTIRE (now uncapped)
runtime, in the background, for the rest of the process's life.

Empirical evidence (experiments/alo_calibration/results/
qoblib_2026_20260727_164820.json, mis_1000_sparse / maxcut_500_sparse):
POT Engine timed out against a declared 60s cap but the harness reported
elapsed times of 188029ms and 241975ms respectively — 3-4x the declared
budget — because earlier zombie POT threads were still running in the
background, stealing CPU from every later measurement in the same process.

For any deadline-bound solve() exposed to real callers (a hosted API, a
batch pipeline with an SLA), this is a genuine availability risk: a single
pathological input can pin a CPU core indefinitely with no way to reclaim
it short of killing the whole process. A real OS process, unlike a thread,
CAN be terminated unconditionally — this module makes that the default.

Usage:
    from core.hard_timeout import run_with_hard_timeout
    result, elapsed_s, status = run_with_hard_timeout(solver_fn, args=(Q, n, edges), timeout_s=60.0)
    # status is one of: "OK", "TIMEOUT", "ERROR: <message>"

Requirement: solver_fn and every value in args must be picklable (true for
all module-level solver wrappers in experiments/alo_calibration/run_all_solvers.py).

Author: ORACLE — Projection Optimization Theory
Date: 2026-07-30
"""

import multiprocessing as mp
import time
from typing import Any, Callable, Sequence, Tuple


def _worker(fn: Callable[..., Any], args: Sequence[Any], out_q: "mp.Queue") -> None:
    try:
        out_q.put(("OK", fn(*args)))
    except Exception as exc:  # noqa: BLE001 — must report, never crash silently
        out_q.put(("ERROR", str(exc)))


def run_with_hard_timeout(
    fn: Callable[..., Any], args: Sequence[Any], timeout_s: float,
) -> Tuple[Any, float, str]:
    """
    Run fn(*args) in a dedicated OS process with a real, enforceable deadline.

    Returns (result_or_None, elapsed_seconds, status) where status is
    "OK", "TIMEOUT", or "ERROR: <message>". On TIMEOUT the child process is
    unconditionally terminated (terminate() then kill() if still alive
    after a 2s grace period) — it cannot continue consuming CPU.
    """
    ctx = mp.get_context("spawn")
    out_q: "mp.Queue" = ctx.Queue()
    proc = ctx.Process(target=_worker, args=(fn, tuple(args), out_q))

    t0 = time.perf_counter()
    proc.start()
    proc.join(timeout_s)
    elapsed = time.perf_counter() - t0

    if proc.is_alive():
        proc.terminate()
        proc.join(2.0)
        if proc.is_alive():
            proc.kill()
            proc.join()
        return None, elapsed, "TIMEOUT"

    if not out_q.empty():
        status, payload = out_q.get()
        if status == "OK":
            return payload, elapsed, "OK"
        return None, elapsed, f"ERROR: {payload}"

    return None, elapsed, f"ERROR: process exited (code={proc.exitcode}) with no result"


__all__ = ["run_with_hard_timeout"]
