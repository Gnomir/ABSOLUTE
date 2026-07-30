"""
Math Bridge — A.B.S.O.L.U.T.E. ↔ holomisha

АРХІТЕКТУРНИЙ КОНТРАКТ (порушення = critical bug):
  A.B.S.O.L.U.T.E. domain:  float64 / Rust f32 / WASM f64 — НІЯКОГО Decimal
  holomisha domain:          Decimal(50) / linear_math_lib — НІЯКОГО numpy
  Межа між ними:             repr(float) рядок — stdlib тільки

Чому repr(float) а не просто str(float):
  str(0.1)  → "0.1"              (втрата бітів)
  repr(0.1) → "0.1"              (Python 3.1+ repr = shortest string that round-trips)
  struct.pack → hex string       (точна IEEE 754 бітова копія)

Ця бібліотека:
  1. НЕ ІМПОРТУЄ numpy, Decimal, чи будь-яку ML бібліотеку
  2. Використовує ТІЛЬКИ: math, struct, hashlib — stdlib
  3. НЕ ЗНАХОДИТЬСЯ на гарячому шляху обчислень A.B.S.O.L.U.T.E.
     (ніколи не імпортується в wasm_bridge.py, _engine_shared.py, amplitude_engine.py)
  4. Викликається ТІЛЬКИ з api/routes/synergy.py і тільки для /certified-* endpoints
"""
from __future__ import annotations

import hashlib
import math
from core.utils.grover_math import (
    compute_grover_theta,
    compute_k_raw,
    compute_optimal_iterations,
    compute_epsilon,
)
import struct
from typing import Any, Dict, List, Optional, Tuple

# Phase 10-D: xxHash for arch-independent fast hashing
# xxh3_64 is 60× faster than SHA-256 and fully deterministic across x86/ARM/WASM
# because we hash INTEGER parameters (N, k*, ε_Q31) — not float bits.
try:
    import xxhash as _xxhash
    _HAS_XXHASH = True
except ImportError:
    _HAS_XXHASH = False


# ── Precision boundaries ──────────────────────────────────────────────────────

# IEEE 754 float64 має ~15.9 десяткових знаків точності.
# Decimal(50) може представити 50 знаків.
# Реалістичний поріг для порівняння: 1e-9 (не 1e-12 — f64 не підтримує).
F64_DECIMAL_TOLERANCE = 1e-9

# Для невеликих qubits (≤100) амплітуда в x-компоненті: theta → float OK
# Для великих qubits (>100) амплітуда в y-компоненті: може бути ~1.0 з f64 rounding
# Порогові qubits де float64 починає rounding до 1.0:
FLOAT64_ROUNDING_THRESHOLD_QUBITS = 26  # 2^26 = 67M — тут theta < 1.2e-4


# ── Transport layer: float64 → canonical string ───────────────────────────────

def float_to_transport_str(value: float) -> str:
    """
    Конвертує float64 у canonical рядок для передачі до holomisha.

    Використовує repr() — в Python 3.1+ repr(float) дає найкоротший рядок
    який точно round-trips через float(repr(x)) == x.

    Для NaN/Inf — спеціальні рядки що holomisha може розпізнати і відхилити.

    НЕ ВИКОРИСТОВУЄ Decimal. Тільки stdlib.
    """
    if math.isnan(value):
        return "NaN"
    if math.isinf(value):
        return "Inf" if value > 0 else "-Inf"
    return repr(value)


def float_to_ieee754_hex(value: float) -> str:
    """
    Точна IEEE 754 бітова копія float64 у hex рядок.
    Використовується як proof of computation (не для арифметики holomisha).
    """
    return struct.pack(">d", value).hex()


def transport_str_to_float(s: str) -> Optional[float]:
    """
    Зворотня конвертація рядка → float64.
    Повертає None якщо рядок не валідний.
    """
    try:
        v = float(s)
        if math.isfinite(v):
            return v
        return None
    except (ValueError, TypeError):
        return None


# ── Proof of computation ──────────────────────────────────────────────────────

def compute_proof(
    amplitude: float,
    n_qubits: int,
    engine_label: str,
    job_id: str = "",
) -> str:
    """
    SHA-256 proof що A.B.S.O.L.U.T.E. видало конкретний результат.
    holomisha верифікує proof (не значення) — це усуває проблему float vs Decimal.

    Вхід: float64 + контекст
    Вихід: hex рядок (64 символи) — pure string, ніякого Decimal
    """
    canonical = float_to_transport_str(amplitude)
    payload = f"{canonical}|{n_qubits}|{engine_label}|{job_id}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


# ── Precision report ──────────────────────────────────────────────────────────

def precision_report(value: float, n_qubits: int) -> Dict[str, Any]:
    """
    Аналізує де може бути втрата точності для конкретного результату.

    Повертає: рекомендований tolerance для holomisha верифікатора,
              кількість безпечних десяткових знаків, чи є rounding риск.

    Без Decimal. Без numpy. Тільки math.
    """
    if not math.isfinite(value):
        return {
            "safe_decimal_digits": 0,
            "recommended_tolerance": 1.0,
            "has_rounding_risk": True,
            "reason": "non-finite value",
        }

    # Кількість безпечних знаків після коми у float64
    # float64 mantissa = 52 bits → ~15.9 decimal digits
    safe_digits = 15

    # Для великих N: theta ≈ 2^(-n/2) → k_opt великий → angle ≈ π/2
    # sin(π/2) = 1.0 в float64, втрата всіх знаків після коми
    rounding_risk = n_qubits >= FLOAT64_ROUNDING_THRESHOLD_QUBITS * 2

    if rounding_risk:
        # Результат, ймовірно, 0.9999... або точно 1.0 через f64 rounding
        # Tolerance повинен бути щедрим
        recommended = 1e-6
        safe_digits = 6
    elif abs(value) < 1e-10:
        # Дуже мала амплітуда — відносна похибка f64 більша
        recommended = 1e-6
    else:
        recommended = F64_DECIMAL_TOLERANCE  # 1e-9

    return {
        "safe_decimal_digits": safe_digits,
        "recommended_tolerance": recommended,
        "has_rounding_risk": rounding_risk,
        "n_qubits": n_qubits,
        "value_repr": float_to_transport_str(value),
        "ieee754_hex": float_to_ieee754_hex(value),
        "reason": (
            "large_n_f64_rounding" if rounding_risk
            else "near_zero" if abs(value) < 1e-10
            else "normal_range"
        ),
    }


# ── Verification request builder ──────────────────────────────────────────────

def build_verify_request(
    amplitude: float,
    n_qubits: int,
    engine_label: str,
    job_id: str,
    n_elements: int,
) -> Dict[str, Any]:
    """
    Будує payload для POST /holomisha/verify-amplitude.

    A.B.S.O.L.U.T.E. викликає це ПІСЛЯ обчислення.
    holomisha отримує рядок, не Python float — і конвертує в Decimal у своєму домені.

    INT-08: якщо grover_approx доступний — збагачуємо payload engine/method metadata.
    Nemає Decimal тут. Немає numpy. Тільки dict з рядками та числами.
    """
    report = precision_report(amplitude, n_qubits)
    proof = compute_proof(amplitude, n_qubits, engine_label, job_id)

    # INT-08: optionally enrich with grover_approx extended metadata
    # grover_approx is a sibling module — imported lazily to avoid circular deps
    try:
        from core.grover_approx import precision_report as _ext_report
        ext = _ext_report(amplitude, n_qubits)
        report["engine"] = ext.get("engine", "unknown")
        report["phase_method"] = ext.get("phase_method", "unknown")
        report["precision_tier"] = ext.get("precision_tier", "unknown")
    except Exception:
        pass  # grover_approx unavailable — use basic report

    # Phase 10-D: arch-independent canonical integer parameters
    k_star = _k_star_from_n(n_qubits)
    eps_q31 = _eps_q31_from_n(n_qubits)
    xxh3 = xxh3_canonical(n_qubits, k_star, eps_q31)

    return {
        # Рядкове представлення — holomisha конвертує в Decimal самостійно
        "amplitude_str":         float_to_transport_str(amplitude),
        "amplitude_ieee754":     float_to_ieee754_hex(amplitude),
        # Контекст обчислення
        "n_qubits":              n_qubits,
        "engine_label":          engine_label,
        "job_id":                job_id,
        "n_elements":            n_elements,
        # Рекомендований tolerance для верифікатора
        "recommended_tolerance": report["recommended_tolerance"],
        "has_rounding_risk":     report["has_rounding_risk"],
        # INT-08: engine + phase metadata (if grover_approx available)
        "engine":                report.get("engine", "unknown"),
        "phase_method":          report.get("phase_method", "unknown"),
        "precision_tier":        report.get("precision_tier", "unknown"),
        # Phase 10-D: integer canonical params — arch-independent, hashable
        "k_star":                k_star,
        "eps_q31":               eps_q31,
        "xxh3_canonical":        xxh3,
        # Proof що A.B.S.O.L.U.T.E. видало саме це значення
        "absolute_proof":        proof,
    }


def parse_verify_response(response: Dict[str, Any]) -> Tuple[bool, str, float]:
    """
    Розбирає відповідь від holomisha.
    Повертає: (verified: bool, cert_hash: str, certainty: float)
    """
    verified = bool(response.get("verified", False))
    cert_hash = str(response.get("verification_proof", ""))
    certainty = float(response.get("certainty", 0.0))
    return verified, cert_hash, certainty


# ── Phase 10-D: xxHash + arch-independent canonical parameters ─────────────────

def _k_star_from_n(n_qubits: int) -> int:
    """
    Compute k* = round(π/(4θ) − 0.5) — optimal Grover iteration count.
    Returns integer. Deterministic across all architectures (pure int math at end).
    """
    if n_qubits <= 0:
        return 0

    # Use centralized theta computation
    theta = compute_grover_theta(n_qubits)
    if theta is None or theta <= 0.0 or not math.isfinite(theta):
        return 0

    # Use centralized k_raw computation
    k_raw = compute_k_raw(theta)
    if not math.isfinite(k_raw) or k_raw < 0.0:
        return 0
    return int(round(k_raw))


def _eps_q31_from_n(n_qubits: int) -> int:
    """
    Compute ε_Q31 = round(ε · 2³¹) — rounding overshoot in Q31 fixed-point.
    Architecture-independent: we hash this integer, not the float.
    ε ∈ [-0.5, 0.5] → ε_Q31 ∈ [-2³⁰, 2³⁰]
    """
    k_star = _k_star_from_n(n_qubits)
    if n_qubits <= 0:
        return 0

    # Use centralized theta computation
    theta = compute_grover_theta(n_qubits)
    if theta is None or theta <= 0.0 or not math.isfinite(theta):
        return 0

    # Use centralized epsilon computation
    epsilon = compute_epsilon(k_star, theta)
    return int(round(epsilon * (2 ** 31)))


def xxh3_canonical(n_qubits: int, k_star: int, eps_q31: int) -> str:
    """
    Phase 10-D: Arch-independent xxh3_64 hash of integer canonical parameters.

    Hashes the string "{n_qubits}:{k_star}:{eps_q31}" — all integers,
    no float bits → identical result on x86/ARM/WASM regardless of FPU rounding.

    Falls back to SHA-256 prefix if xxhash not installed.
    """
    canonical = f"{n_qubits}:{k_star}:{eps_q31}"
    if _HAS_XXHASH:
        return _xxhash.xxh3_64(canonical.encode("utf-8")).hexdigest()
    # Fallback: first 16 hex chars of SHA-256 (same length as xxh3_64)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:16]


def batch_merkle_root(results: List[Dict[str, Any]]) -> str:
    """
    Phase 10-D: Merkle tree root over a batch of compute results.

    Leaf hashing: xxh3_64 of "{n}:{k_star}:{eps_q31}" per item (fast, arch-independent).
    Root: SHA-256 of concatenated leaves (cryptographic audit proof).

    Allows O(log n) verification of any single result against the root.

    Args:
        results: list of dicts, each must have keys:
                 "n_qubits" (int), "k_star" (int), "eps_q31" (int)

    Returns:
        hex string (64 chars) — SHA-256 Merkle root

    Example:
        root = batch_merkle_root([
            {"n_qubits": 100, "k_star": 45, "eps_q31": 134217728},
            {"n_qubits": 500, "k_star": 230, "eps_q31": -67108864},
        ])
    """
    if not results:
        return hashlib.sha256(b"empty").hexdigest()

    # Compute leaves: xxh3_64 of integer canonical params
    leaves = []
    for r in results:
        n = int(r.get("n_qubits", 0))
        k = int(r.get("k_star",   0))
        e_q31 = int(r.get("eps_q31",  0))
        leaf = xxh3_canonical(n, k, e_q31)
        leaves.append(leaf)

    # Build tree bottom-up: concatenate pairs, SHA-256 until one root
    level = leaves
    while len(level) > 1:
        next_level = []
        for i in range(0, len(level), 2):
            left = level[i]
            right = level[i + 1] if i + \
                1 < len(level) else left  # duplicate last
            combined = (left + right).encode("utf-8")
            next_level.append(hashlib.sha256(combined).hexdigest())
        level = next_level

    # Root is always SHA-256 (64 chars) for cryptographic audit trail
    return hashlib.sha256(level[0].encode("utf-8")).hexdigest()
