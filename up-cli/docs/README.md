# A.B.S.O.L.U.T.E. up-cli Documentation

## Overview

`up-cli` ("Universal Programmer") is the firmware development and deployment tool for A.B.S.O.L.U.T.E.'s AQPU (Analytical Quantum-inspired Processing Unit) microcontroller ecosystem. It compiles, verifies, profiles, and flashes AQPU firmware across 9 supported chip platforms (ESP32-S3 to STM32H743).

> **No quantum hardware, no quantum simulators.** AQPU is pure analytical mathematics — the closed-form identity `P = cos²(2εθ)` (Grover-equivalent amplitude amplification, computed in O(1) instead of simulated). `qubits`/`N` is a dimensionality parameter, not a physical qubit count.

### Key Features
- **O.M.N.I. Compiler**: Amplitude/Phase-branch compilation to bare-metal C/Rust (no malloc, no OS) per target chip
- **Hardware Profiling**: SWD/JTAG auto-detection + per-chip TOML profiles (9 chips, Tier A/B)
- **AQPU ISA Verification**: 7-check post-flash verification (`COLLAPSE`, `FMA_CPLX`, `BITREV_SWAP`, `LOG_REDUCE`, `DAC_OUT`, PUF binding, Morton Z-curve)
- **SPI Ring Topology**: Multi-node cluster reliability aggregation, `P_c = 1 - ∏(1-P_i)`
- **Reference Chip + Edge AI Simulation**: RISC-V/AQPU behavioral simulator, STM32H7 DMA+FHSS edge-inference profiler
- **ZSU Mission Builder**: Interactive multi-drone flash sequencing with `AQPU_SECURITY`-gated `ARM_PERMIT`

### P0+P1+P2 Mathematical Tools

- **P1: Geometric Optimization** — Poincaré disk metric (`up poincare`) for engine-tier selection, replacing hard-coded qubit thresholds with a hyperbolic-radius boundary
- **P2: Topological AI** — Ricci flow (`up ricci`) for energy-landscape smoothing; Riemann sphere atlas (`up riemann`) for VQE gradients stable across ε=0

## Installation

### Prerequisites
- Python 3.11+ (uses stdlib `tomllib`)
- numpy (only required by `up ricci` and the certified SPI ring HTTP path)
- Hardware tools for real (non-`--simulate`) flashing: ST-Link/OpenOCD (SWD), `esptool`/`nrfutil` (USB DFU)

### From Source

```bash
cd D:/A.B.S.O.L.U.T.E/up-cli
export PYTHONPATH=src
python src/up.py --help
```

There is no published PyPI package and no `up --version` flag today — invoke via `python src/up.py ...`, or `pip install -e .` if your environment wires up the `pyproject.toml` console-script entry point.

## Quick Start

```bash
# List supported chips
python src/up.py chips

# Compile + flash (simulation, no hardware)
python src/up.py flash --chip stm32h743 --qubits 100 --task search --simulate

# Post-flash AQPU ISA verification
python src/up.py verify --port SIM --chip stm32h743 --simulate

# Export compiled C firmware without flashing
python src/up.py export --chip stm32h743 --qubits 100 --out firmware.c
```

## Command Reference

All 16 real commands, taken directly from `up --help` (`up-cli/src/up.py::build_parser()`):

| Command | Description |
|---------|-------------|
| `up profile` | Auto-detect chip via SWD/JTAG |
| `up flash` | Compile and flash AQPU firmware |
| `up verify` | Post-flash AQPU ISA verification |
| `up update` | OTA firmware update (re-flash + verify) |
| `up chips` | List supported chip profiles |
| `up sim` | AQPU simulation: `P = cos²(2εθ)` for any N |
| `up collapse` | `AQPU_COLLAPSE` challenge-response verification |
| `up ring` | SPI ring cluster: `P_c = 1 - ∏(1-P_i)` |
| `up export` | Export compiled C firmware to file or stdout |
| `up refdesign` | AQPU Reference Chip behavioral simulation (RISC-V RV32IMFC + AQPU ext) |
| `up dma-sim` | STM32H7 DMA ping-pong + DTCM layout + FHSS MAC filter edge profile |
| `up drone-flash` | Standalone multi-step drone flash + `AQPU_COLLAPSE` verification |
| `up poincare` | P1: Geometric engine selection via Poincaré disk |
| `up ricci` | P2: Ricci flow energy landscape smoothing |
| `up riemann` | P2: Riemann sphere atlas for VQE gradients |
| `up mission` | ZSU Mission Profile Builder — interactive chat for drone firmware |

Full per-flag reference: `python src/up.py <command> --help`. See [USER_GUIDE.md](USER_GUIDE.md) for worked examples of every command.

### Chip Platforms

9 chips, defined in `chip_profiles/*.toml` — see [USER_GUIDE.md §2](USER_GUIDE.md#supported-chips) for the full spec table (SRAM/Flash/clock/qubit-tier/flash-protocol per chip): `stm32h743`, `stm32h7b0`, `stm32f767`, `stm32f429`, `stm32f407`, `nrf52840` (Tier A, DAC-equipped), `stm32f103`, `esp32s3`, `rp2040` (Tier B, no DAC; `stm32f103`/`rp2040` also have no FPU).

## Configuration

```bash
export ABSOLUTE_LICENSE_KEY=YOUR_LICENSE_KEY   # up flash chip-slot quota check
export ABSOLUTE_API_URL=https://...            # enables the chip-slot license call + up.py's HTTP fallback path
export HOLOMISHA_URL=http://holomisha:8001     # enables up ring's certified verification (holomisha O(√N))
export SIMULATION_MODE=true                    # global simulation override, same effect as --simulate on every command
```

Chip profiles (`chip_profiles/<chip_id>.toml`) follow the `[chip]` / `[memory_map]` / `[flash_protocol]` / `[aqpu]` schema documented in [USER_GUIDE.md §2](USER_GUIDE.md#supported-chips). Adding a chip is just dropping a new TOML file — no code change needed.

## Troubleshooting

See [USER_GUIDE.md §10](USER_GUIDE.md#troubleshooting) for the full, verified table of real error messages and fixes (missing `PYTHONPATH`, unknown `--chip`, `up poincare`/`up ricci`/`up riemann` needing the full repo checkout, etc).

## Security

- AQPU ISA verification uses SHA-256 certificate hashing (`up collapse`, `up refdesign`'s Mathematical Passport) and, where PQC hardware is modeled (`aqpu_refdesign`), CRYSTALS-Kyber-768 (FIPS 203).
- `P = cos²(2εθ)` is a closed-form analytical identity, verified to IEEE 754 double precision — not a statistical or simulated result.
- Classification: ULTRA-SECRET — do not distribute outside the authorized project team.

## License and Attribution

Part of the A.B.S.O.L.U.T.E. ecosystem, developed by Inventor Mironov Mykhailo Viktorovych.

© 2026 A.B.S.O.L.U.T.E. RealityForge Ω-7 MAXIMA
Mission: 60% of revenue → Come Back Alive Foundation (Ukrainian Armed Forces)

**CONFIDENTIAL**: This documentation contains ULTRA-SECRET information protected under Ukrainian law and international intellectual property treaties. Unauthorized use, distribution, or disclosure is strictly prohibited.
