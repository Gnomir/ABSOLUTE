"""
O.R.I.G.A.M.I. — Orthogonal Routing of Interference Graphs via
                  Asymptotic Matrix Isomorphisms

Level 2 of the O.M.N.I. compiler pipeline: tensor network optimizer.

Takes a Q-IR instruction graph and "folds" it so that each processing
tile fits inside the target's L1 cache.  This is the spatial step the
Geometrist described: turning a 3-D tensor graph into a flat memory map.

Author: Inventor Mironov Mykhailo Viktorovych
"""
from __future__ import annotations

import math
from typing import Dict, List, Optional, Tuple

from .ir import InstructionType, QIR, TensorNode


# ── Cache profiles for supported targets ─────────────────────────────────────

_CACHE_PROFILES: Dict[str, Dict[str, int]] = {
    "stm32_cortex_m4":  {"l1_bytes": 16 * 1024,   "sram_bytes": 512 * 1024},
    "stm32_cortex_m7":  {"l1_bytes": 32 * 1024,   "sram_bytes": 512 * 1024},
    "x86_64":           {"l1_bytes": 32 * 1024,   "sram_bytes": 8 * 1024 * 1024},
    "riscv32":          {"l1_bytes": 8 * 1024,    "sram_bytes": 256 * 1024},
    "wasm32":           {"l1_bytes": 16 * 1024,   "sram_bytes": 4 * 1024 * 1024},
    "fpga_verilog":     {"l1_bytes": 128 * 1024,  "sram_bytes": 16 * 1024 * 1024},
    "generic_c":        {"l1_bytes": 32 * 1024,   "sram_bytes": 8 * 1024 * 1024},
}
_DEFAULT_PROFILE = _CACHE_PROFILES["x86_64"]

# Bytes per complex amplitude (SoA: 8 bytes Re + 8 bytes Im)
_BYTES_PER_AMP = 16


def _state_vector_bytes(n_qubits: int) -> int:
    """Memory required for a full 2^n state vector (SoA layout)."""
    return (1 << n_qubits) * _BYTES_PER_AMP


def _tile_qubits(l1_bytes: int) -> int:
    """How many qubits fit in a single L1-cache tile."""
    return max(1, int(math.log2(l1_bytes // _BYTES_PER_AMP)))


# ── Tensor node construction ──────────────────────────────────────────────────

def _build_tensor_graph(ir: QIR) -> List[TensorNode]:
    """
    Convert linear instruction list to a dependency graph of TensorNodes.
    Each instruction becomes a node; sequential data-flow creates edges.
    """
    nodes: List[TensorNode] = []
    n_qubits = ir.n_qubits

    for idx, instr in enumerate(ir.instructions):
        # Estimate working-set size for this instruction
        if instr.opcode in (InstructionType.QFT, InstructionType.IQFT,
                            InstructionType.PHASE_SHIFT, InstructionType.BITREV_SWAP):
            mem = _state_vector_bytes(n_qubits)
        elif instr.opcode in (InstructionType.GIVENS, InstructionType.HADAMARD,
                              InstructionType.FMA_CPLX):
            mem = _BYTES_PER_AMP * 4        # 2 amplitudes in + 2 out
        elif instr.opcode in (InstructionType.COLLAPSE, InstructionType.MASK_SEARCH):
            mem = _state_vector_bytes(n_qubits)
        else:
            mem = _BYTES_PER_AMP * 2

        node = TensorNode(
            node_id=idx,
            instruction=instr,
            inputs=[idx - 1] if idx > 0 else [],
            outputs=[idx + 1] if idx < len(ir.instructions) - 1 else [],
            memory_bytes=mem,
        )
        nodes.append(node)

    return nodes


# ── Folding / Tiling ──────────────────────────────────────────────────────────

def _assign_tiles(nodes: List[TensorNode], l1_bytes: int) -> List[TensorNode]:
    """
    O.R.I.G.A.M.I. spatial folding:
    Group consecutive nodes into tiles that fit in L1 cache.
    Marks each node with tile_id so the backend emits cache-friendly loops.
    """
    tile_id = 0
    tile_bytes = 0

    for node in nodes:
        if tile_bytes + node.memory_bytes > l1_bytes and tile_bytes > 0:
            tile_id += 1
            tile_bytes = 0
        node.tile_id = tile_id
        tile_bytes += node.memory_bytes

    return nodes


def _reorder_for_locality(nodes: List[TensorNode], n_qubits: int,
                           tile_qubits: int) -> List[TensorNode]:
    """
    Reorder QFT-type nodes so that the bit-reversal permutation
    (BITREV_SWAP) is placed immediately before QFT, reducing cache misses.
    """
    result: List[TensorNode] = []
    bitrev_node: Optional[TensorNode] = None

    for node in nodes:
        if node.instruction.opcode == InstructionType.BITREV_SWAP:
            bitrev_node = node
        elif node.instruction.opcode == InstructionType.QFT and bitrev_node:
            result.append(bitrev_node)
            bitrev_node = None
            result.append(node)
        else:
            result.append(node)

    if bitrev_node:
        result.append(bitrev_node)

    # Re-index outputs/inputs after reorder
    for i, node in enumerate(result):
        node.node_id = i
        node.inputs  = [i - 1] if i > 0 else []
        node.outputs = [i + 1] if i < len(result) - 1 else []

    return result


# ── Public API ────────────────────────────────────────────────────────────────

def optimize(ir: QIR, arch: str = "x86_64") -> QIR:
    """
    Run O.R.I.G.A.M.I. optimization on a Q-IR.
    Modifies ir.tensor_graph in-place and returns ir.
    """
    profile = _CACHE_PROFILES.get(arch, _DEFAULT_PROFILE)
    l1_bytes   = profile["l1_bytes"]
    sram_bytes = profile["sram_bytes"]
    tq = _tile_qubits(l1_bytes)

    # Step 1: build tensor graph
    nodes = _build_tensor_graph(ir)

    # Step 2: reorder for cache locality
    nodes = _reorder_for_locality(nodes, ir.n_qubits, tq)

    # Step 3: assign L1 tiles
    nodes = _assign_tiles(nodes, l1_bytes)

    n_tiles = (nodes[-1].tile_id + 1) if nodes else 0
    total_mem = _state_vector_bytes(ir.n_qubits)

    ir.tensor_graph = nodes
    ir.metadata.update({
        "target_arch": arch,
        "l1_bytes": l1_bytes,
        "sram_bytes": sram_bytes,
        "tile_qubits": tq,
        "n_tiles": n_tiles,
        "state_vector_bytes": total_mem,
        "fits_in_l1": total_mem <= l1_bytes,
        "fits_in_sram": total_mem <= sram_bytes,
    })

    return ir


def tile_report(ir: QIR) -> str:
    """Human-readable tile assignment report."""
    if not ir.tensor_graph:
        return "No tensor graph (run optimize() first)"
    lines = [f"O.R.I.G.A.M.I. Tile Report — {ir.name} @ {ir.metadata.get('target_arch','?')}"]
    lines.append(f"  State vector: {ir.metadata.get('state_vector_bytes',0)//1024} KB")
    lines.append(f"  L1 cache:     {ir.metadata.get('l1_bytes',0)//1024} KB")
    lines.append(f"  Tiles:        {ir.metadata.get('n_tiles',0)}")
    lines.append(f"  Fits L1:      {ir.metadata.get('fits_in_l1')}")
    for node in ir.tensor_graph:
        lines.append(
            f"  [{node.tile_id:2d}] {node.instruction.opcode.name:<16} "
            f"{node.memory_bytes//1024:4d} KB"
        )
    return "\n".join(lines)
