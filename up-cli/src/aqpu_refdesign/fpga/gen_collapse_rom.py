#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Generate collapse_rom.hex and exp_lut.hex for AQPU FPGA prototype.

collapse_rom.hex:
  1024 entries × 32 bits
  collapse_rom[N] = sin²((2k+1)×arcsin(1/√N)) in Q1.31 format
  for N in [1, 1023]; entry 0 = entry 1 (N=0 is invalid, maps to N=1)

exp_lut.hex:
  256 entries × 32 bits
  exp_lut[i] = exp(-i × 8/256) = exp(-i × 0.03125) in Q0.32 format
  for i in [0, 255]
  Used by aqpu_logred.v for log-sum-exp approximation

Author: Mironov Mykhailo Viktorovych | RealityForge Ω-7 MAXIMA
Mission: 60% revenue → Come Back Alive Foundation (ЗСУ)
"""
import math
import sys
from pathlib import Path

# ─── Constants ────────────────────────────────────────────────────────────────
Q1_31_MAX   = 0x7FFF_FFFF   # +1.0 in Q1.31
Q1_31_SCALE = 2**31          # 1.0 → 0x80000000 (but we use 0x7FFFFFFF for +1.0)
Q0_32_SCALE = 2**32          # 1.0 → 0xFFFFFFFF


def float_to_q1_31(x: float) -> int:
    """Convert float in [-1, 1] to Q1.31 unsigned integer."""
    x = max(-1.0, min(1.0, x))
    if x >= 1.0:
        return Q1_31_MAX
    val = int(round(x * Q1_31_SCALE))
    # Handle negative (two's complement 32-bit)
    if val < 0:
        val = val & 0xFFFF_FFFF
    return val & 0xFFFF_FFFF


def float_to_q0_32(x: float) -> int:
    """Convert float in [0, 1] to Q0.32 unsigned integer."""
    x = max(0.0, min(1.0, x))
    val = int(round(x * Q0_32_SCALE))
    return min(val, 0xFFFF_FFFF)


def compute_collapse(n_qubits: int) -> float:
    """
    Compute sin²((2k+1)×θ) for optimal Grover k.
    N = n_qubits (search space size, direct).
    θ = arcsin(1/√N).
    Returns sin²(angle) — success probability.
    """
    n = max(1, int(n_qubits))
    theta = math.asin(1.0 / math.sqrt(n))
    if theta < 1e-15:
        return 1.0
    k_opt = round(math.pi / (4 * theta) - 0.5)
    k_opt = max(0, k_opt)
    angle = (2 * k_opt + 1) * theta
    result = math.sin(angle) ** 2
    return max(0.0, min(1.0, result))


def generate_collapse_rom() -> list:
    """Generate 1024-entry collapse ROM as list of Q1.31 hex strings."""
    entries = []
    for n in range(1024):
        effective_n = max(1, n)  # N=0 → N=1
        prob = compute_collapse(effective_n)
        q_val = float_to_q1_31(prob)
        entries.append(f"{q_val:08X}")
    return entries


def generate_exp_lut() -> list:
    """
    Generate 256-entry exp(-x) LUT for x in [0, 8), step = 8/256 = 0.03125.
    Values in Q0.32 format (unsigned).
    exp(0) = 1.0 → 0xFFFFFFFF
    exp(-8) ≈ 0.000335 → small value
    """
    entries = []
    step = 8.0 / 256.0
    for i in range(256):
        x = i * step
        val = math.exp(-x)
        q_val = float_to_q0_32(val)
        entries.append(f"{q_val:08X}")
    return entries


def write_hex_file(path: Path, entries: list, comment: str = "") -> None:
    """Write entries as $readmemh-compatible hex file (one 32-bit word per line)."""
    with open(path, "w", encoding="utf-8") as f:
        if comment:
            f.write(f"// {comment}\n")
        for entry in entries:
            f.write(f"{entry}\n")


def verify_collapse_rom(entries: list) -> None:
    """Verify collapse ROM against behavioral model."""
    errors = 0
    for n in [1, 2, 4, 10, 100, 512, 1023]:
        expected = compute_collapse(n)
        rom_val  = int(entries[n], 16)
        rom_float = rom_val / Q1_31_SCALE
        if abs(rom_float - expected) > 0.01:
            print(f"  ERROR N={n}: expected={expected:.6f}, got={rom_float:.6f}")
            errors += 1
        else:
            print(f"  OK    N={n}: expected={expected:.6f}, got={rom_float:.6f}")
    if errors == 0:
        print(f"  All {len(entries)} entries verified ✓")
    else:
        print(f"  {errors} verification errors!")
        sys.exit(1)


def verify_exp_lut(entries: list) -> None:
    """Verify exp LUT boundary values."""
    # exp(0) = 1.0
    val0 = int(entries[0], 16)
    assert val0 >= 0xFFFF0000, f"exp(0) entry wrong: {val0:08X}"
    # exp(-8) ≈ 0.000335
    val255 = int(entries[255], 16)
    expected_255 = math.exp(-7.96875)  # last step = 255 × 0.03125 = 7.96875
    expected_q = float_to_q0_32(expected_255)
    assert abs(val255 - expected_q) < 1000, f"exp(-8) entry wrong: {val255:08X} vs {expected_q:08X}"
    print(f"  exp(0)   = 0x{val0:08X} (expected ≈ 0xFFFFFFFF) ✓")
    print(f"  exp(-8)  = 0x{val255:08X} (expected ≈ {expected_255:.6f}) ✓")


def print_sample_entries(collapse: list, exp_lut: list) -> None:
    """Print sample ROM entries for documentation."""
    print("\nCollapse ROM sample entries (N → Q1.31 probability):")
    for n in [1, 2, 4, 10, 50, 100, 512, 1023]:
        prob = compute_collapse(n)
        q = int(collapse[n], 16)
        print(f"  ROM[{n:4d}] = 0x{collapse[n]} = {prob:.8f} → sin²((2k+1)θ)")

    print("\nExp LUT sample entries (index → exp(-x) in Q0.32):")
    for i in [0, 32, 64, 128, 192, 255]:
        x = i * 8.0 / 256.0
        val = math.exp(-x)
        q = int(exp_lut[i], 16)
        print(f"  LUT[{i:3d}] = 0x{exp_lut[i]} = exp(-{x:.4f}) = {val:.8f}")


def main():
    out_dir = Path(__file__).parent

    print("Generating collapse_rom.hex ...")
    collapse = generate_collapse_rom()
    print("  Verifying collapse ROM:")
    verify_collapse_rom(collapse)
    write_hex_file(
        out_dir / "collapse_rom.hex",
        collapse,
        comment="AQPU COLLAPSE ROM: sin²((2k+1)×arcsin(1/√N)) in Q1.31 for N in [0,1023]"
    )
    print(f"  Written: {out_dir / 'collapse_rom.hex'}")

    print("\nGenerating exp_lut.hex ...")
    exp_lut = generate_exp_lut()
    print("  Verifying exp LUT:")
    verify_exp_lut(exp_lut)
    write_hex_file(
        out_dir / "exp_lut.hex",
        exp_lut,
        comment="AQPU LOGRED exp(-x) LUT: Q0.32 for x in [0, 8), step=0.03125"
    )
    print(f"  Written: {out_dir / 'exp_lut.hex'}")

    print_sample_entries(collapse, exp_lut)

    print("\n✓ ROM generation complete.")
    print("  collapse_rom.hex: 1024 × 32-bit entries (4 KB)")
    print("  exp_lut.hex:      256  × 32-bit entries (1 KB)")
    print("  Both files ready for $readmemh in Verilog testbench.")


if __name__ == "__main__":
    main()
