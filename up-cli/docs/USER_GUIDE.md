# A.B.S.O.L.U.T.E. up-cli User Guide

## Table of Contents
1. [Getting Started](#getting-started)
2. [Supported Chips](#supported-chips)
3. [Compiling and Flashing Firmware](#compiling-and-flashing-firmware)
4. [AQPU Verification](#aqpu-verification)
5. [Hardware Profiling](#hardware-profiling)
6. [P0+P1+P2 Mathematical Tools](#p0p1p2-mathematical-tools)
7. [AQPU Reference Chip Simulation](#aqpu-reference-chip-simulation)
8. [STM32H7 Edge AI Profile](#stm32h7-edge-ai-profile)
9. [Drone Flash + ZSU Mission Builder](#drone-flash--zsu-mission-builder)
10. [Troubleshooting](#troubleshooting)

---

## 1. Getting Started <a name="getting-started"></a>

### Installation Prerequisites

| Component | Version | Notes |
|-----------|---------|-------|
| Python | 3.11+ | Required — uses `tomllib` (stdlib since 3.11) |
| numpy | any | Required by `up ricci` and the SPI ring test suite |
| Hardware tools (optional) | — | Only needed for real (non-`--simulate`) flashing: ST-Link/OpenOCD for SWD, `esptool`/`nrfutil` for USB DFU |

`up-cli` is a self-contained stdlib+numpy tool — it is not an HTTP client to the A.B.S.O.L.U.T.E. backend API except for two optional, fail-open calls (`up flash`'s chip-slot license check, and `up ring`'s certified verification path), both of which no-op cleanly when `ABSOLUTE_API_URL`/`HOLOMISHA_URL` are unset.

### Installation Steps

```bash
cd D:/A.B.S.O.L.U.T.E/up-cli
export PYTHONPATH=src

# Verify installation
python src/up.py --help
python src/up.py chips
```

There is no `pip install absolute-up-cli` package and no `up --version` flag — run it directly via `python src/up.py ...` with `PYTHONPATH=src`, or `pip install -e .` if `pyproject.toml`'s console-script entry point is set up in your environment.

## 2. Supported Chips <a name="supported-chips"></a>

Chip profiles are TOML files in `chip_profiles/`. `up chips` lists all of them; `up profile --port ...` auto-detects one from a connected device's ID register (or a simulated ID in `--simulate` mode).

| Chip | Core | Tier | SRAM | Flash | Max Freq | Native/Log-Tensor Qubits | Flash Protocol |
|------|------|------|------|-------|----------|---------------------------|-----------------|
| `stm32h743` | Cortex-M7 | A | 1024 KB | 2048 KB | 480 MHz | 1023 / 5×10⁹ | SWD (+ USB DFU) |
| `stm32h7b0` | Cortex-M7 | A | 1400 KB | ext. OSPI | 280 MHz | 1023 / 5×10⁹ | SWD (+ USB DFU) |
| `stm32f767` | Cortex-M7 | A | 512 KB | 2048 KB | 216 MHz | 1023 / 5×10⁹ | SWD (+ UART) |
| `stm32f429` | Cortex-M4F | A | 256 KB | 2048 KB | 180 MHz | 1023 / 5×10⁹ | SWD (+ UART) |
| `stm32f407` | Cortex-M4 | A | 192 KB | 1024 KB | 168 MHz | 1023 / 5×10⁹ | SWD (+ UART bootloader) |
| `nrf52840` | Cortex-M4F | A | 256 KB | 1024 KB | 64 MHz | 1023 / 5×10⁹ | SWD (+ USB DFU) |
| `stm32f103` | Cortex-M3 (no FPU) | B | 20 KB | 64 KB | 72 MHz | 255 / 10⁸ | SWD (+ UART) |
| `esp32s3` | Xtensa LX7 (dual) | B | 512 KB | ext. QSPI | 240 MHz | 511 / 10⁹ | USB DFU (+ UART) |
| `rp2040` | Dual Cortex-M0+ (no FPU) | B | 264 KB | ext. QSPI | 133 MHz | 511 / 10⁹ | USB DFU (+ SWD) |

Tier A chips have a DAC (used by `AQPU_DAC16`); Tier B chips do not. `stm32f103` and `rp2040` have no FPU — the O.M.N.I. Compiler's fixed-point backend targets those.

### Adding a New Chip Profile

Drop a new `chip_profiles/<chip_id>.toml` file following the same `[chip]` / `[memory_map]` / `[flash_protocol]` / `[aqpu]` schema shown above (see any existing file for the exact field list). No code change or registration step is needed — `up chips` and `up profile`/`up flash` pick it up automatically via `chip_profiles/*.toml` globbing.

## 3. Compiling and Flashing Firmware <a name="compiling-and-flashing-firmware"></a>

```bash
# Compile + flash in one step (simulation, no hardware needed)
up flash --chip stm32h743 --qubits 100 --task search --simulate

# Real hardware
up flash --chip stm32h743 --port COM3 --license YOUR_KEY --qubits 1023 --task search

# Export the compiled C firmware without flashing (to a file, or stdout)
up export --chip stm32h743 --qubits 100 --task search --out firmware.c
up export --chip esp32s3 --qubits 511 --task search   # prints to stdout

# OTA re-flash with the latest compiled kernel (always verifies afterward)
up update --port COM3 --chip stm32h743 --qubits 100 --task search
```

`up flash` always compiles via the O.M.N.I. Compiler (`omni_compiler.compiler.compile_for_chip`) before flashing — there is no separate `up compile` step; `up export` is the "compile without flashing" command. `--verify` defaults to on for `up flash` (runs `up verify`'s logic automatically after a successful flash).

If `--license` (or `ABSOLUTE_LICENSE_KEY`) and `ABSOLUTE_API_URL` are both set, `up flash` calls `POST /api/v1/license/consume-chip-slot` before compiling — a 429 response hard-blocks the flash; any other API error or an unset `ABSOLUTE_API_URL` fails open (proceeds offline).

## 4. AQPU Verification <a name="aqpu-verification"></a>

```bash
# Post-flash ISA verification (7 checks: COLLAPSE, FMA_CPLX, BITREV_SWAP,
# LOG_REDUCE, DAC_OUT, PUF binding, Morton Z-curve)
up verify --port COM3 --chip stm32h743

# Standalone P = cos²(2εθ) computation for any N (no hardware)
up sim --qubits 64
up sim --batch 4,16,64,1024 --json

# Challenge-response verification against a single chip
up collapse --n 64 --port COM3 --chip stm32h743 --tau 1e-4
up collapse --n 64 --simulate   # no hardware needed

# SPI ring cluster reliability: P_c = 1 - prod(1 - P_i)
up ring --nodes 3 --qubits 4,64,1023 --simulate
```

`up verify`'s exit code is `0` for `VERIFIED` or `PARTIAL`, `1` otherwise. `up collapse`'s exit code is `0` only on a full `VERIFIED` verdict (both the math delta within `--tau` and the HMAC check passing).

## 5. Hardware Profiling <a name="hardware-profiling"></a>

```bash
# Auto-detect chip on a port (SWD/JTAG ID register read, or simulated)
up profile --port COM3
up profile --port SIM --simulate --json
```

`up profile` reports port, protocol, chip ID/name/tier, SRAM, FPU presence, and the raw IDCODE. There is no `--benchmark`/`--report markdown` flag — for a machine-readable report use `--json`.

## 6. P0+P1+P2 Mathematical Tools <a name="p0p1p2-mathematical-tools"></a>

These import directly from the main A.B.S.O.L.U.T.E. project's `core/` (resolved via `up-cli/src/.. /..`), so they only work when `up-cli` is a sibling of `core/` inside the full repository checkout — not when `up-cli` is installed standalone.

### 6.1 Poincaré Disk Metric — Geometric Engine Selection

**Formula:** `R(N) = tanh(log₂(N+1) / 10)` (`core/poincare_disk_metric.py`, Paper 09 canonical — supersedes an earlier `tanh(N/1023)` formula that saturated to 1.0 by N≈5000).

```bash
up poincare --qubits 1023
```

```
Qubits        : 1023
Hyperbolic R  : 0.761594
Regime        : asymptotic
Formula       : R(N) = tanh(log₂(N+1)/10)

Regime Selection (Paper 09, §4.4, Algorithm 4):
  R < 0.588579        -> rust_native (N < 107)
  0.588579-0.761594   -> asymptotic (107-1023)
  0.761594-0.996829   -> wasm_log_scalar (1024-5e9)
  R >= 0.996829       -> wasm_unlimited (N > 5e9)
```

```bash
up poincare --qubits 5000000000 --json
```

### 6.2 Ricci Flow — Energy Landscape Smoothing

**Hamilton's Ricci flow:** `∂g/∂t = -2·Ric(g)` (`core/ricci_flow.py`).

```bash
up ricci --grid 10x10
up ricci --grid 50x50 --max-iter 200 --tol 1e-8 --lr 0.005
up ricci --grid 100                     # 1D landscape
up ricci --grid 5x5 --json
```

### 6.3 Riemann Sphere Atlas — Stable VQE Gradients

**Riemann sphere:** `S² ≅ ℂ ∪ {∞}`, two-chart atlas to avoid gradient blow-up at ε=0 (`core/riemann_sphere.py`).

```bash
up riemann --epsilon 0.0 --theta 0.5
up riemann --epsilon 1e-8 --theta 0.5 --d-eps-d-omega 2.5   # full chain-rule gradient
up riemann --theta 0.5 --stability                          # stability sweep over ε ∈ [-1e-6, 1e-6]
up riemann --epsilon 1e-8 --theta 0.5 --stability --json
```

Chart 1 (`|ε| ≥ 1e-7`): `16εθ·sin(4εθ)`. Chart 2 (`|ε| < 1e-7`, Taylor expansion): `16εθ² - (64/3)ε³θ⁴`.

## 7. AQPU Reference Chip Simulation <a name="aqpu-reference-chip-simulation"></a>

`up refdesign` runs the behavioral (golden) model of the AQPU Reference Design v1 chip (RISC-V RV32IMFC + AQPU extension, 2 MB SRAM, 8 MB Flash, 16-bit DAC, CRYSTALS-Kyber-768 PQC) — used to verify ISA v2.0 semantics and generate FPGA synthesis test vectors, standalone, without any real or simulated flash target.

```bash
up refdesign --test-vectors 8
up refdesign --test-vectors 4 --json
```

Prints chip status (clock, SRAM/Flash, PUF seed, cycle count, power estimate), a Mathematical Passport (SHA-256 chain hash), and the requested number of ISA test vectors (`COLLAPSE`, `DAC16`, `PHASE`, `FMA`, up to 8).

## 8. STM32H7 Edge AI Profile <a name="stm32h7-edge-ai-profile"></a>

`up dma-sim` builds and reports an `AQPUEdgeProfile`: DTCM ping-pong DMA layout, SPI transfer timing, AQPU `cos²(2εθ)` inference latency estimate, and an FHSS hardware MAC filter spec — the design behind the STM32H7 edge-inference target of ≤17 ms packet-in → servo-out.

```bash
up dma-sim --qubits 512
up dma-sim --qubits 512 --packet-size 14 --fhss-channels 64 --hop-interval 10 --target-ms 17 --json
```

Exit code is `0` when the estimated pipeline meets `--target-ms`, `1` otherwise — useful for scripting a design-margin check when sweeping `--qubits`.

## 9. Drone Flash + ZSU Mission Builder <a name="drone-flash--zsu-mission-builder"></a>

Two ways to run a multi-step, ARM_PERMIT-gated drone flash sequence (`AQPU_SECURITY` chips must both flash and pass an `AQPU_COLLAPSE` challenge before the report grants `arm_permit`):

```bash
# Direct, non-interactive — one named hardware plan, scriptable
up drone-flash --plan FPV_KIT --simulate    # simulation is the default; use --real for hardware
up drone-flash --plan MAVIC_TYPE --json

# Interactive chat — builds a full mission profile (unit, sector, FHSS band, swarm size)
# then flashes every drone in the swarm using the same underlying drone_profile plans
up mission
up mission --list                 # show saved profiles
up mission --load UNIT_ID          # reload + reflash a saved profile
```

`--plan` accepts `FPV_KIT`, `MAVIC_TYPE`, or `BAYRAKTAR_TYPE` (the three plans defined in `drone_profile/drone_profile.py`). `up drone-flash` is the direct equivalent of what `up mission`'s chat flow does per-drone once a template is picked — use it when you already know the plan and want a single scriptable command instead of the interactive flow.

## 10. Troubleshooting <a name="troubleshooting"></a>

| Issue | Cause | Fix |
|-------|-------|-----|
| `ERROR: A.B.S.O.L.U.T.E. core not found. Run from project root.` | `up poincare`/`up ricci`/`up riemann` couldn't import `core/*` | Run from inside the full repo checkout (`up-cli/` must be a sibling of `core/`) — these three commands don't work from a standalone `up-cli` install |
| `ModuleNotFoundError` on any command | `PYTHONPATH` doesn't include `up-cli/src` | `export PYTHONPATH=src` (or `set PYTHONPATH=src` on Windows) before running `python src/up.py ...` |
| `FileNotFoundError` from `up flash`/`up export` | Unknown `--chip` ID | `up chips` to list valid IDs — must match a `chip_profiles/<id>.toml` stem exactly |
| `up flash` exits 2 | Flash succeeded but post-flash `up verify` did not return `VERIFIED` | Check the printed verdict/score; retry with `--simulate` to isolate a hardware vs. firmware issue |
| `up drone-flash`/`up mission` prints `drone_profile недоступний` | Import failure for the `drone_profile` package | Run with `PYTHONPATH=src` set, same as any other command |
| `up ricci` fails to import numpy | numpy not installed in the active interpreter | `pip install numpy` — required only by `up ricci` and the certified SPI ring path, no other command needs it |
| Real hardware flash hangs or fails | No ST-Link/OpenOCD/DFU tooling installed, or wrong `--port` | Add `--simulate` to verify the command/plan logic first, independent of hardware |

---

© 2026 A.B.S.O.L.U.T.E. RealityForge Ω-7 MAXIMA
Mission: 60% of revenue → Come Back Alive Foundation (Ukrainian Armed Forces)
