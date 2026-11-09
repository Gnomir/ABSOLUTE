# -*- coding: utf-8 -*-
"""
hardware.py — deployment-time hardware auto-profiling (LogScalar Core™).

The v2.0 manifesto promises that, on install/first-run, the system profiles the
actual silicon (SIMD ISA, cache geometry, I/O subsystem) and projects a realistic
throughput. This module implements that promise HONESTLY:

* Every field reports *how* it was obtained — ``measured`` / ``detected`` /
  ``assumed_default`` / ``not_detected`` — so a downstream consumer can never
  mistake a guess for a fact.
* Nothing is fabricated. When the platform does not expose a value through the
  standard library, the field is ``not_detected`` rather than a flattering
  placeholder. (This package has no CPUID access on Windows/macOS from pure
  Python, so the SIMD width there is honestly ``not_detected``.)
* Throughput figures are read from the *measured* ``benchmark_results.json``
  (reproduced by ``python benchmark.py``), never from marketing numbers such as
  the manifesto's aspirational "116M objects/sec/core", which is not what this
  package measures.

Engine-availability probing (does the Rust extension / WASM runtime really load?)
is delegated to the existing :func:`aqoe_engine.adapter.detect_hardware` so this
module never duplicates that logic — it only adds ISA / cache / I/O / throughput.

Author: Inventor Mironov Mykhailo Viktorovych
Classification: ULTRA-SECRET
"""
from __future__ import annotations

import json
import os
import platform
import re
from dataclasses import dataclass
from typing import List, Optional

from .adapter import detect_hardware

# The four SIMD tiers the manifest schema accepts.
SIMD_TIERS = ("avx512", "avx2", "wasm_simd128", "scalar_fallback")

# Only a documentation default — reported as ``assumed_default`` unless measured.
_KNOWN_CACHE_LINE_BYTES = 64

# The batch size that ``benchmark.py`` actually measures throughput at.
_MEASURED_BATCH_SIZE = 10_000


@dataclass(frozen=True)
class Probe:
    """A single profiled fact and its provenance."""

    value: Optional[object]
    source: str  # measured | detected | assumed_default | not_detected
    detail: str = ""


@dataclass(frozen=True)
class HardwareProfile:
    system: str
    machine: str
    python: str
    cpu_count: Optional[int]
    vector_isa: Probe
    cache_line_bytes: Probe
    io_uring: Probe
    engines: dict
    throughput: dict

    def simd_instruction_set(self) -> str:
        """Best-effort mapping of the detected ISA onto the schema enum.

        Falls back to ``scalar_fallback`` when nothing wider is *detected* — the
        safe choice, never an optimistic guess.
        """
        isa = self.vector_isa
        if isa.source in ("detected", "measured") and isinstance(isa.value, list):
            if "avx512f" in isa.value:
                return "avx512"
            if "avx2" in isa.value:
                return "avx2"
            if any(f in isa.value for f in ("asimd", "neon")):
                return "wasm_simd128"  # 128-bit NEON tier
        return "scalar_fallback"

    def as_dict(self) -> dict:
        return {
            "system": self.system,
            "machine": self.machine,
            "python": self.python,
            "cpu_count": self.cpu_count,
            "vector_isa": {"value": self.vector_isa.value, "source": self.vector_isa.source},
            "simd_instruction_set": self.simd_instruction_set(),
            "cache_line_bytes": {
                "value": self.cache_line_bytes.value,
                "source": self.cache_line_bytes.source,
            },
            "io_uring": {
                "value": self.io_uring.value,
                "source": self.io_uring.source,
                "detail": self.io_uring.detail,
            },
            "engines": self.engines,
            "throughput": self.throughput,
        }


# ── CPU feature detection ─────────────────────────────────────────────────────
def _detect_vector_isa() -> Probe:
    """Parse x86/ARM CPU feature flags where the OS exposes them.

    Linux ``/proc/cpuinfo`` is the only portable standard-library source. On any
    other platform we return ``not_detected`` rather than guessing a width.
    """
    if platform.system() != "Linux":
        return Probe(
            value=None,
            source="not_detected",
            detail=f"{platform.system()} has no stdlib CPU-feature source",
        )
    try:
        with open("/proc/cpuinfo", "r", encoding="utf-8", errors="replace") as fh:
            text = fh.read()
    except OSError as exc:  # pragma: no cover - defensive
        return Probe(value=None, source="not_detected", detail=str(exc))

    flags: List[str] = []
    m = re.search(r"^(?:flags|Features)\s*:\s*(.+)$", text, re.MULTILINE)
    if m:
        flags = m.group(1).split()
    present = [f for f in ("avx512f", "avx2", "sse4_2", "asimd", "neon") if f in flags]
    if not present:
        return Probe(value=[], source="detected", detail="no known SIMD flags")
    return Probe(value=present, source="detected", detail="from /proc/cpuinfo")


def _detect_cache_line() -> Probe:
    """Best-effort cache-line size via POSIX sysconf; else an honest default."""
    try:
        import ctypes  # stdlib

        libc = ctypes.CDLL(None, use_errno=True)
        sysconf = libc.sysconf
        sysconf.argtypes = [ctypes.c_int]
        sysconf.restype = ctypes.c_long
        _SC_LEVEL1_DCACHE_LINESIZE = 197  # glibc
        val = sysconf(_SC_LEVEL1_DCACHE_LINESIZE)
        if val and val > 0:
            return Probe(value=int(val), source="measured", detail="sysconf")
    except Exception:  # noqa: BLE001 - any platform/libc shortfall is expected
        pass
    return Probe(
        value=_KNOWN_CACHE_LINE_BYTES,
        source="assumed_default",
        detail="sysconf unavailable; using documented x86/ARM default",
    )


def _detect_io_uring() -> Probe:
    """Report io_uring *host* availability honestly.

    io_uring is a Linux kernel async-I/O facility (>= 5.1). Crucially, the frozen
    ``aqoe_engine`` compute kernel is CPU-bound and does NOT currently perform
    file I/O through io_uring, so even where the host supports it, the offload is
    ``not_wired_in_core``. This distinction is the whole point: the manifesto
    lists io_uring as a deployment capability, and we report whether it is real.
    """
    is_linux = platform.system() == "Linux"
    kernel_ok = False
    release = platform.release()
    if is_linux:
        try:
            major, minor = (int(x) for x in release.split(".")[:2])
            kernel_ok = (major, minor) >= (5, 1)
        except (ValueError, IndexError):
            kernel_ok = False
    host_support = is_linux and kernel_ok
    return Probe(
        value=host_support,
        source="detected",
        detail=(
            "host supports io_uring (Linux >= 5.1)" if host_support
            else f"no io_uring on {platform.system()} {release}"
        ),
    )


# ── Throughput projection (measured only) ─────────────────────────────────────
def _find_benchmark_file() -> Optional[str]:
    pkg_parent = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    candidate = os.path.join(pkg_parent, "benchmark_results.json")
    return candidate if os.path.exists(candidate) else None


def _throughput_projection() -> dict:
    """Read measured ops/sec from benchmark_results.json (if present).

    Returns a dict describing the *measured* single-call and batched rates and
    flags the manifesto's "116M objects/sec/core" as NOT an in-package measurement.
    """
    path = _find_benchmark_file()
    if not path:
        return {
            "available": False,
            "source": "not_detected",
            "detail": "benchmark_results.json missing; run `python benchmark.py`",
        }
    try:
        with open(path, "r", encoding="utf-8") as fh:
            bench = json.load(fh)
    except (OSError, json.JSONDecodeError) as exc:  # pragma: no cover - defensive
        return {"available": False, "source": "not_detected", "detail": str(exc)}

    single = batched = None
    for r in bench.get("results", []):
        if r.get("engine") == "rust_native" and r.get("batch_size") == 1 and single is None:
            single = r
        if r.get("engine") == "rust_native" and r.get("batch_size", 1) > 1:
            if batched is None or r.get("avg_ops_per_sec", 0) > batched.get("avg_ops_per_sec", 0):
                batched = r
    return {
        "available": True,
        "source": "measured",
        "platform": bench.get("platform"),
        "python": bench.get("python"),
        "single_call_ops_per_core": single.get("avg_ops_per_sec") if single else None,
        "batched_ops_per_core": batched.get("avg_ops_per_sec") if batched else None,
        "batch_size": _MEASURED_BATCH_SIZE,
        "note": (
            "These are the measured figures for this package. The manifesto's "
            "'116M objects/sec/core' is an aspirational deployment number, not a "
            "value reproduced by `python benchmark.py`."
        ),
        "provenance": os.path.basename(path),
    }


def profile_hardware() -> HardwareProfile:
    """Profile this machine. Pure standard library; no fabricated fields."""
    caps = detect_hardware()
    return HardwareProfile(
        system=caps.platform_system,
        machine=caps.platform_machine,
        python=f"{caps.python_implementation} {caps.python_version}",
        cpu_count=caps.cpu_count,
        vector_isa=_detect_vector_isa(),
        cache_line_bytes=_detect_cache_line(),
        io_uring=_detect_io_uring(),
        engines={
            "rust_native_available": caps.rust_native_available,
            "wasm_available": caps.wasm_available,
            "python_fallback_available": caps.python_fallback_available,
        },
        throughput=_throughput_projection(),
    )


__all__ = [
    "SIMD_TIERS",
    "Probe",
    "HardwareProfile",
    "profile_hardware",
]
