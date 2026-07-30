"""
O.M.N.I. Compiler
Orthogonal Matrix Node Interface & AQPU Toolchain

Three-tier pipeline:
  Level 1 — Quantum Frontend:   route to Amplitude (60%) or Phase (40%) branch
  Level 2 — O.R.I.G.A.M.I.:    fold tensor graph under target chip L1-cache
  Level 3 — Bare-Metal Backend: emit C/Rust without malloc for target chip
"""
from __future__ import annotations

import tomllib
import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Optional

from .amplitude_branch import collapse, classify_task, AmplitudeResult, generate_c_collapse
from .phase_branch import PhaseResult, generate_c_qft
from .origami_optimizer import TensorNode, ChipTopology, fold, TileConfig, generate_tile_loop


_PROFILES_DIR = Path(__file__).parent.parent.parent / "chip_profiles"


@dataclass
class ChipProfile:
    name: str
    vendor: str
    core: str
    flash_kb: int
    sram_kb: int
    has_fpu: bool
    has_dac: bool
    dac_bits: int
    max_freq_mhz: int
    tier: str
    sram_start: int
    flash_start: int
    puf_seed_addr: int
    max_qubits_native: int
    max_qubits_log_tensor: int
    simd_width: int
    l1_cache_kb: int = 16  # conservative default

    @property
    def l1_cache_bytes(self) -> int:
        return self.l1_cache_kb * 1024

    @property
    def sram_bytes(self) -> int:
        return self.sram_kb * 1024

    def to_topology(self) -> ChipTopology:
        return ChipTopology(
            name=self.name,
            l1_cache_bytes=self.l1_cache_bytes,
            sram_bytes=self.sram_bytes,
            has_fpu=self.has_fpu,
            has_simd=self.has_fpu,
            simd_width=self.simd_width,
        )


@dataclass
class CompileResult:
    chip: str
    branch: str         # "amplitude" | "phase"
    engine: str         # "rust_native" | "log_tensor" | "sovereign"
    c_code: str
    tile_config: Optional[TileConfig]
    amplitude: Optional[AmplitudeResult]
    certainty: float = 1.0


def load_profile(chip_id: str) -> ChipProfile:
    path = _PROFILES_DIR / f"{chip_id}.toml"
    if not path.exists():
        raise FileNotFoundError(f"Chip profile not found: {path}")
    with open(path, "rb") as f:
        data = tomllib.load(f)
    c = data["chip"]
    m = data["memory_map"]
    a = data["aqpu"]
    return ChipProfile(
        name=c["name"],
        vendor=c["vendor"],
        core=c["core"],
        flash_kb=c["flash_kb"],
        sram_kb=c["sram_kb"],
        has_fpu=c["has_fpu"],
        has_dac=c.get("has_dac", False),
        dac_bits=c.get("dac_bits", 0),
        max_freq_mhz=c["max_freq_mhz"],
        tier=c["tier"],
        sram_start=m["sram_start"],
        flash_start=m["flash_start"],
        puf_seed_addr=m["puf_seed_addr"],
        max_qubits_native=a["max_qubits_native"],
        max_qubits_log_tensor=a["max_qubits_log_tensor"],
        simd_width=a.get("simd_width", 1),
        l1_cache_kb=a.get("l1_cache_kb", 16),
    )


def compile_for_chip(
    chip_id: str,
    qubits: int,
    task_description: str = "search",
    target: float = 1.0,
) -> CompileResult:
    """
    Main O.M.N.I. compile entry point.

    Level 1 — Frontend: classify task → route branch
    Level 2 — O.R.I.G.A.M.I.: fold tensor graph under chip L1
    Level 3 — Backend: generate bare-metal C code
    """
    profile = load_profile(chip_id)
    branch = classify_task(task_description)

    if branch == "amplitude":
        result = collapse(qubits, target)
        c_code = generate_c_collapse(result, profile.name)

        nodes = [TensorNode(node_id="amplitude_vector", size=min(qubits, 1024))]
        tile_cfg = fold(nodes, profile.to_topology())
        tile_loop = generate_tile_loop(tile_cfg, profile.to_topology())

        full_code = _wrap_c(c_code + "\n" + tile_loop, profile, qubits, branch)

        return CompileResult(
            chip=profile.name,
            branch="amplitude",
            engine=result.engine_hint,
            c_code=full_code,
            tile_config=tile_cfg,
            amplitude=result,
            certainty=1.0,
        )

    else:  # phase branch — QFT/Shor/QPE
        n_qubits = min(qubits, 20)  # practical limit for software QFT
        c_code = generate_c_qft(n_qubits, profile.name, profile.sram_kb)

        size = 2 ** n_qubits
        nodes = [
            TensorNode(node_id="qft_re", size=size),
            TensorNode(node_id="qft_im", size=size, entanglement=1.5),
        ]
        tile_cfg = fold(nodes, profile.to_topology())
        tile_loop = generate_tile_loop(tile_cfg, profile.to_topology())

        full_code = _wrap_c(c_code + "\n" + tile_loop, profile, qubits, branch)

        return CompileResult(
            chip=profile.name,
            branch="phase",
            engine="log_tensor",
            c_code=full_code,
            tile_config=tile_cfg,
            amplitude=None,
            certainty=1.0,
        )


def _wrap_c(body: str, profile: ChipProfile, qubits: int, branch: str) -> str:
    return f"""\
/*
 * Generated by O.M.N.I. Compiler (RealityForge Ω-7 MAXIMA)
 * Chip:   {profile.name} ({profile.vendor}) — Tier {profile.tier}
 * Core:   {profile.core} @ {profile.max_freq_mhz}MHz
 * SRAM:   {profile.sram_kb}KB | Flash: {profile.flash_kb}KB
 * Branch: {branch.upper()} | Qubits: {qubits}
 * ULTRA-SECRET — do not distribute
 */
#ifndef AQPU_KERNEL_H
#define AQPU_KERNEL_H

{body}

#endif /* AQPU_KERNEL_H */
"""
