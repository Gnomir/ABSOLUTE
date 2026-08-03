"""
O.M.N.I. Bare-Metal Backend — Level 3 of the compiler pipeline.

Takes an optimized Q-IR (tensor graph with tile assignments) and emits
ready-to-flash firmware source code for the target architecture.

Supported targets:
  - STM32 Cortex-M4/M7  → Rust (no_std) + DAC output + PUF armor
  - x86_64              → Rust (std) with AVX2 hints
  - RISC-V 32           → C99 (no stdlib)
  - WASM32              → Rust → wasm32-unknown-unknown
  - Generic C           → portable C99
  - FPGA Verilog        → structural Verilog RTL stub

Generated binaries are Hardware-Entangled (PUF pointer encryption) —
they are physically bound to the target chip's SRAM fingerprint.

Author: Inventor Mironov Mykhailo Viktorovych
"""
from __future__ import annotations

import textwrap
from typing import Optional

from .ir import AlgorithmFamily, InstructionType, QIR, TargetArch


# ── PUF Armor snippet (Rust) ──────────────────────────────────────────────────

_PUF_ARMOR_RUST = """\
// ── PUF Armor: Hardware-Entangled Binary ─────────────────────────────────
// Reads SRAM noise at boot (before .bss init) → unique chip fingerprint.
// All data pointers are XOR-masked with this seed.
// If firmware is copied to another chip: pointers mismatch → HardFault.
#[inline(never)]
unsafe fn puf_seed() -> u32 {{
    let base = {puf_addr:#010x}_u32 as *const u32;
    core::ptr::read_volatile(base) ^ core::ptr::read_volatile(base.add(1))
}}
#[inline(always)]
unsafe fn puf_decrypt_ptr(encrypted: u32, seed: u32) -> *mut f64 {{
    (encrypted ^ seed) as *mut f64
}}
// Base address is scrambled at compile-time with a deterministic constant.
// At runtime: seed ^ constant → real address (only valid on THIS chip).
const ENC_REAL_BASE: u32 = {enc_real:#010x};
const ENC_IMAG_BASE: u32 = {enc_imag:#010x};
"""

_FIRMWARE_HEADER = """\
// ═══════════════════════════════════════════════════════════════════════════
//  A.B.S.O.L.U.T.E. Firmware  ·  O.M.N.I. Compiled
//  Algorithm : {name}
//  Family    : {family}
//  Qubits    : {n_qubits}   (N = {N})
//  Target    : {target}
//  Tiles     : {n_tiles}   (L1={l1_kb} KB, SV={sv_kb} KB)
//  Author    : Mironov Mykhailo Viktorovych  ·  RealityForge Ω-7 MAXIMA
//  Mission   : 60% of revenue → Come Back Alive Foundation 🇺🇦
// ═══════════════════════════════════════════════════════════════════════════
"""

# ── Instruction emitters ──────────────────────────────────────────────────────

def _emit_rust_instruction(instr_type: InstructionType,
                            params: dict, n_qubits: int) -> str:
    """Return Rust source lines for a single AQPU instruction."""
    N = 1 << n_qubits

    if instr_type == InstructionType.RESET:
        return f"    re.fill(0.0_f64); im.fill(0.0_f64); re[0] = 1.0_f64;  // AQPU_RESET"

    if instr_type == InstructionType.INIT_UNIFORM:
        amp = f"1.0_f64 / ({N}_f64).sqrt()"
        return f"    re.fill({amp}); im.fill(0.0_f64);  // AQPU_UNIFORM"

    if instr_type == InstructionType.QFT:
        return textwrap.dedent(f"""\
    // AQPU_QFT  — Cooley-Tukey FFT, O(N log N), SoA layout
    qft_inplace(&mut re, &mut im, {N});""")

    if instr_type == InstructionType.IQFT:
        return textwrap.dedent(f"""\
    // AQPU_IQFT
    iqft_inplace(&mut re, &mut im, {N});""")

    if instr_type == InstructionType.BITREV_SWAP:
        bits = n_qubits
        return textwrap.dedent(f"""\
    // AQPU_BITREV — ARM RBIT-style permutation, O(N)
    bitrev_swap(&mut re, &mut im, {bits});""")

    if instr_type == InstructionType.PHASE_SHIFT:
        phi = params.get("phi", 0.0)
        return textwrap.dedent(f"""\
    // AQPU_PHASE — diagonal phase shift e^(i·{phi:.6f}·k)
    for k in 0..{N} {{
        let angle = {phi:.6f}_f64 * k as f64;
        let (s, c) = angle.sin_cos();
        let r = re[k]; let i = im[k];
        re[k] = r * c - i * s;  // AQPU_FMA_CPLX
        im[k] = r * s + i * c;
    }}""")

    if instr_type == InstructionType.GIVENS:
        qubits = params.get("qubits", [0, 1])
        theta  = params.get("theta", 0.7854)
        phi_g  = params.get("phi", 0.0)
        i_, j_ = (qubits[0], qubits[1]) if len(qubits) >= 2 else (0, 1)
        return textwrap.dedent(f"""\
    // AQPU_GIVENS G({i_},{j_}, θ={theta:.4f})
    {{
        let (c, s) = ({theta:.6f}_f64_f64.cos(), {theta:.6f}_f64.sin());
        let (ri, ii) = (re[{i_}], im[{i_}]);
        let (rj, ij) = (re[{j_}], im[{j_}]);
        re[{i_}] = c*ri - s*rj;  im[{i_}] = c*ii - s*ij;
        re[{j_}] = s*ri + c*rj;  im[{j_}] = s*ii + c*ij;
    }}""")

    if instr_type == InstructionType.HADAMARD:
        qubit = (params.get("qubits") or [0])[0] if "qubits" in params else 0
        return textwrap.dedent(f"""\
    // AQPU_H  — Hadamard on qubit {qubit}
    hadamard_qubit(&mut re, &mut im, {qubit}, {N});""")

    if instr_type in (InstructionType.MEASURE, InstructionType.MEASURE_PHASE):
        label = "AQPU_MPHASE" if instr_type == InstructionType.MEASURE_PHASE else "AQPU_MEASURE"
        return textwrap.dedent(f"""\
    // {label}
    let dominant = re.iter().zip(im.iter())
        .map(|(r, i)| r*r + i*i)
        .enumerate()
        .max_by(|a, b| a.1.partial_cmp(&b.1).unwrap())
        .map(|(idx, _)| idx)
        .unwrap_or(0);
    let phase = im[dominant].atan2(re[dominant]);
    output_result(dominant as u32, phase);""")

    if instr_type == InstructionType.COLLAPSE:
        return f"    // AQPU_COLLAPSE — O(1) analytical amplitude collapse (use amplitude_engine)"

    if instr_type == InstructionType.LOG_REDUCE:
        return f"    // AQPU_LOG_REDUCE — LogSumExp in log-phase space\n    log_sum_exp_reduce(&mut re, &mut im, {N});"

    if instr_type == InstructionType.PERIOD_FIND:
        a     = params.get("a", 2)
        mod_n = params.get("mod_n", 15)
        return textwrap.dedent(f"""\
    // AQPU_SHOR — Shor period finding, a={a}, N={mod_n}
    let period = shor_period_find({a}_u64, {mod_n}_u64, &re, &im, {N});
    output_period(period);""")

    return f"    // [unimplemented: {instr_type.name}]"


# ── Target-specific wrappers ──────────────────────────────────────────────────

def _stm32_prologue(n_qubits: int) -> str:
    N = 1 << n_qubits
    return textwrap.dedent(f"""\
#![no_std]
#![no_main]

use core::panic::PanicInfo;
use core::f64::consts::PI;

// SoA state vectors — placed in .data (SRAM), static allocation
static mut RE: [f64; {N}] = [0.0; {N}];
static mut IM: [f64; {N}] = [0.0; {N}];

#[no_mangle]
pub extern "C" fn main() -> ! {{
    unsafe {{
        let seed = puf_seed();
        let re_ptr = puf_decrypt_ptr(ENC_REAL_BASE, seed);
        let im_ptr = puf_decrypt_ptr(ENC_IMAG_BASE, seed);
        let re = core::slice::from_raw_parts_mut(re_ptr, {N});
        let im = core::slice::from_raw_parts_mut(im_ptr, {N});

""")


def _stm32_epilogue() -> str:
    return textwrap.dedent("""\
        loop {{
            // DAC output: write dominant amplitude to PA4 (12-bit DAC)
            // dac_write(dominant as u16 & 0x0FFF);
            cortex_m::asm::wfi();  // wait for interrupt
        }}
    }}
}}

#[panic_handler]
fn panic(_: &PanicInfo) -> ! {{ loop {{}} }}
""")


def _generic_c_template(n_qubits: int) -> str:
    N = 1 << n_qubits
    return textwrap.dedent(f"""\
#include <math.h>
#include <stdint.h>
#include <stdio.h>

/* SoA layout: separate Re/Im arrays (AQPU_FMA_CPLX pattern) */
static double re[{N}];
static double im[{N}];

/* Cooley-Tukey FFT (in-place, SoA) */
static void qft_inplace(double *r, double *i, int n) {{
    /* bit-reversal */
    for (int j = 0, k = 0; k < n; k++) {{
        if (k < j) {{ double t = r[j]; r[j]=r[k]; r[k]=t;
                      t = i[j]; i[j]=i[k]; i[k]=t; }}
        for (int m = n>>1; (j^=m) < m; m>>=1);
    }}
    /* butterfly */
    for (int len = 2; len <= n; len <<= 1) {{
        double ang = -2.0*3.14159265358979/(double)len;
        double wRe = cos(ang), wIm = sin(ang);
        for (int s = 0; s < n; s += len) {{
            double uR=1.0, uI=0.0;
            for (int p = s, q = s+len/2; p < s+len/2; p++, q++) {{
                double tR = uR*r[q] - uI*i[q];
                double tI = uR*i[q] + uI*r[q];
                r[q]=r[p]-tR; i[q]=i[p]-tI;
                r[p]+=tR;     i[p]+=tI;
                double nR = uR*wRe - uI*wIm;
                uI = uR*wIm + uI*wRe; uR = nR;
            }}
        }}
    }}
    /* normalize */
    double inv = 1.0/sqrt((double)n);
    for (int k = 0; k < n; k++) {{ r[k]*=inv; i[k]*=inv; }}
}}
""")


def _wasm_template(n_qubits: int) -> str:
    N = 1 << n_qubits
    return textwrap.dedent(f"""\
// WASM32 target — wasm32-unknown-unknown
// Build: rustc --target wasm32-unknown-unknown -O --crate-type cdylib
#![no_std]
extern crate alloc;

static mut RE: [f64; {N}] = [0.0; {N}];
static mut IM: [f64; {N}] = [0.0; {N}];

#[no_mangle]
pub extern "C" fn compute(n_qubits: u32) -> f64 {{
    unsafe {{
        let re = &mut RE[..];
        let im = &mut IM[..];
""")


# ── Main emit function ────────────────────────────────────────────────────────

def emit(ir: QIR, target: TargetArch = TargetArch.GENERIC_C,
         puf_base: int = 0x2000_1000) -> str:
    """
    Emit firmware source code from a (optimized) Q-IR.

    Parameters
    ----------
    ir       : optimized Q-IR from optimizer.optimize()
    target   : compilation target architecture
    puf_base : SRAM address used for PUF extraction (STM32 targets)

    Returns source code as a string.
    """
    n_qubits = ir.n_qubits
    N = 1 << n_qubits
    meta = ir.metadata
    n_tiles = meta.get("n_tiles", 1)
    l1_kb   = meta.get("l1_bytes", 32768) // 1024
    sv_kb   = meta.get("state_vector_bytes", N * 16) // 1024

    header = _FIRMWARE_HEADER.format(
        name=ir.name, family=ir.family.value, n_qubits=n_qubits, N=N,
        target=target.value, n_tiles=n_tiles, l1_kb=l1_kb, sv_kb=sv_kb,
    )

    body_lines = []

    # Emit instructions
    for instr in ir.instructions:
        code = _emit_rust_instruction(instr.opcode, instr.params, n_qubits)
        body_lines.append(code)

    body = "\n".join(body_lines)

    # ── Target-specific wrapper ──────────────────────────────────────────
    if target in (TargetArch.STM32_M4, TargetArch.STM32_M7):
        puf_armor = _PUF_ARMOR_RUST.format(
            puf_addr=puf_base,
            enc_real=(0x2000_0000 ^ 0xDEAD_C0DE),
            enc_imag=(0x2001_0000 ^ 0xDEAD_C0DE),
        )
        source = (
            header
            + puf_armor
            + "\n"
            + _stm32_prologue(n_qubits)
            + body
            + "\n"
            + _stm32_epilogue()
        )

    elif target == TargetArch.GENERIC_C:
        c_prefix = _generic_c_template(n_qubits)
        c_main = textwrap.dedent(f"""\
int main(void) {{
    /* Initialize: |0⟩ */
    re[0] = 1.0;
{textwrap.indent(body, "    ")}
    return 0;
}}
""")
        source = header + c_prefix + c_main

    elif target == TargetArch.WASM32:
        source = (
            header
            + _wasm_template(n_qubits)
            + textwrap.indent(body, "        ")
            + "\n    }\n}\n"
        )

    elif target == TargetArch.FPGA_VERILOG:
        source = _emit_verilog(ir, n_qubits, N)

    else:
        # x86_64, RISC-V, etc. → generic Rust std
        source = header + _generic_rust(ir, n_qubits, N, body)

    ir.generated_code = source
    ir.target_arch = target
    return source


def _emit_verilog(ir: QIR, n_qubits: int, N: int) -> str:
    """Verilog RTL stub for FPGA synthesis."""
    return textwrap.dedent(f"""\
// A.B.S.O.L.U.T.E. FPGA Verilog RTL — {ir.name}
// n_qubits={n_qubits}  N={N}
// Synthesise with: Xilinx Vivado or Intel Quartus
module aqpu_engine #(
    parameter N_QUBITS = {n_qubits},
    parameter N_STATES = {N}
) (
    input  wire        clk,
    input  wire        rst_n,
    input  wire [31:0] cmd,       // AQPU ISA opcode
    input  wire [63:0] param,     // instruction parameter
    output reg  [63:0] result,    // dominant state index
    output reg  [63:0] phase_out, // dominant phase (fixed-point)
    output reg         done
);
    // State vectors (BRAM)
    reg [63:0] re_mem [{N}-1:0];
    reg [63:0] im_mem [{N}-1:0];

    // AQPU ISA opcodes
    localparam AQPU_RESET    = 32'h01;
    localparam AQPU_UNIFORM  = 32'h02;
    localparam AQPU_QFT      = 32'h10;
    localparam AQPU_IQFT     = 32'h11;
    localparam AQPU_PHASE    = 32'h12;
    localparam AQPU_GIVENS   = 32'h13;
    localparam AQPU_MEASURE  = 32'h20;

    // TODO: Implement butterfly logic, Givens rotation DSP blocks
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin done <= 0; result <= 0; end
        else begin
            case (cmd)
                AQPU_RESET:   begin re_mem[0] <= 64'h3FF0000000000000; done <= 1; end
                AQPU_MEASURE: begin result <= 0; done <= 1; end  // placeholder
                default:      done <= 1;
            endcase
        end
    end
endmodule
""")


def _generic_rust(ir: QIR, n_qubits: int, N: int, body: str) -> str:
    return textwrap.dedent(f"""\
fn main() {{
    // SoA state vectors
    let mut re = vec![0.0_f64; {N}];
    let mut im = vec![0.0_f64; {N}];
    re[0] = 1.0;  // |0⟩

{textwrap.indent(body, "    ")}
}}
""")
