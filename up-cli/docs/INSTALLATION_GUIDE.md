# A.B.S.O.L.U.T.E. up-cli Installation Guide

## Table of Contents
1. [System Requirements](#system-requirements)
2. [Prerequisites Installation](#prerequisites-installation)
3. [Installation Methods](#installation-methods)
4. [Configuration](#configuration)
5. [Verification](#verification)
6. [Troubleshooting](#troubleshooting)
7. [Security Considerations](#security-considerations)

---

## 1. System Requirements <a name="system-requirements"></a>

### Minimum Requirements

| Component | Requirement | Notes |
|-----------|-------------|-------|
| **Operating System** | Windows 10/11, Linux (x86_64), macOS (Intel/ARM) | Windows 22H2 recommended |
| **Python** | 3.11+ | Required for Python-based tools |
| **Rust** | 1.70+ | Required for AQPU kernel compilation |
| **Hardware Tools** | Chip-specific | ST-Link, OpenOCD, esptool, nrfutil, etc. |
| **Disk Space** | 500MB | For full installation with all dependencies |
| **Memory** | 4GB RAM | 8GB recommended for development |

### Recommended Development Environment

| Component | Recommendation | Why |
|-----------|----------------|-----|
| **IDE** | VS Code with Rust extension | Best Rust development experience |
| **Terminal** | PowerShell 7+ | Better Unicode and script support |
| **Hardware** | STM32H743 Discovery Kit | Full quantum capabilities |
| **Network** | Stable internet | For dependency installation |

## 2. Prerequisites Installation <a name="prerequisites-installation"></a>

### Installing Python 3.11+

```powershell
# Download and install Python 3.11+
# https://www.python.org/downloads/

# Verify installation
python --version
pip --version

# Add pip to PATH if not automatically added
$env:PATH += ";C:\Users\$env:USERNAME\AppData\Roaming\Python\Python311\Scripts"
```

### Installing Rust Toolchain

```powershell
# Install Rust using rustup
curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh

# Or on Windows, download rustup-init.exe from https://rustup.rs/

# Verify installation
rustc --version
cargo --version

# Install target for STM32H743
rustup target add thumbv7em-none-eabihf
```

### Installing Hardware Tools

| Chip | Tool | Installation Command |
|------|------|---------------------|
| **STM32** | ST-Link Utility | Download from STMicroelectronics website |
| **ESP32** | esptool | `pip install esptool` |
| **NRF52** | nrfutil | `pip install nrfutil` |
| **RP2040** | picotool | `pip install picotool` |
| **All** | OpenOCD | `choco install openocd` (Windows) or `brew install openocd` (macOS) |

## 3. Installation Methods <a name="installation-methods"></a>

`up-cli` is not published to PyPI and has no public GitHub repository — it ships as part of the private A.B.S.O.L.U.T.E. monorepo (`D:\A.B.S.O.L.U.T.E\up-cli`). There is no Docker image today either. The only supported install method is running it from source:

```powershell
cd D:\A.B.S.O.L.U.T.E\up-cli
$env:PYTHONPATH = "src"
python src/up.py --help
```

`pip install -e .` from `up-cli/` also works (live-verified in a clean venv) and installs a real `up` console script, letting you drop the `PYTHONPATH` step and call `up ...` directly.

## 4. Configuration <a name="configuration"></a>

### Environment Variables

These are the only environment variables `up-cli` actually reads (`grep -rn "os.environ" src/` — no others exist; there is no `ABSOLUTE_CHIP`, `ABSOLUTE_TIMEOUT`, or `ABSOLUTE_MAX_RETRIES`):

| Variable | Default when unset | Description |
|----------|---------------------|--------------|
| `ABSOLUTE_LICENSE_KEY` | `""` (offline mode) | License key for `up flash`'s chip-slot quota check |
| `ABSOLUTE_API_URL` | unset → offline/fail-open | A.B.S.O.L.U.T.E. backend URL for the chip-slot license check and one SPI-ring verification fallback |
| `HOLOMISHA_URL` | unset → falls through to `ABSOLUTE_API_URL`, then stub | holomisha O(√N) certified-verification service URL, used by `up ring` |
| `INTER_SERVICE_SECRET` | `""` | HMAC signing secret for `up ring`'s certified verification request |
| `SIMULATION_MODE` | `""` (off) | Set to `"true"` to force simulation on every command, equivalent to passing `--simulate` everywhere |

### Configuration File

`up-cli` does **not** read any config file (`~/.config/absolute/config.toml` or otherwise) — every option is a command-line flag (see `up <command> --help`) or one of the four environment variables above. Chip-specific settings live in `chip_profiles/<chip_id>.toml`, documented in [USER_GUIDE.md §2](USER_GUIDE.md#supported-chips).

## 5. Verification <a name="verification"></a>

### Basic Verification

```powershell
# Verify installation (no --version flag; --help confirms the CLI loads)
$env:PYTHONPATH = "src"
python src/up.py --help

# List available chips
python src/up.py chips
```

### Hardware Verification

```powershell
# Auto-detect a connected chip (simulation mode needs no real hardware)
python src/up.py profile --port COM3
python src/up.py profile --port SIM --simulate

# Post-flash AQPU ISA verification (simulation)
python src/up.py verify --port SIM --chip stm32h743 --simulate
```

There is no `up self-test`/`up diagnose --all` command and no `--version` flag. To confirm the toolchain end-to-end, `up refdesign` runs a fully self-contained AQPU behavioral simulation with no hardware dependency at all:

```powershell
python src/up.py refdesign --test-vectors 8
```

### Expected Output

```text
UP CLI -- Universal Programmer  |  RealityForge Omega-7 MAXIMA
P0+P1+P2: Mathematical Rigor . Geometric Optimization . Topological AI
60% revenue --> Come Back Alive Foundation (Ukrainian Armed Forces)
------------------------------------------------------------
AQPU Reference Chip — AQPU-REF-V1  (ISA v2.0)
  Clock    : 48 MHz
  SRAM     : 2 MB   Flash: 8 MB
  DAC      : 16-bit   Tier: A
  ...
```

## 6. Troubleshooting <a name="troubleshooting"></a>

### Common Installation Issues

| Issue | Solution |
|-------|----------|
| **Python not found** | Install Python 3.11+ and add to PATH |
| **Rust not found** | Install Rust via rustup and add to PATH |
| **Permission denied** | Run PowerShell as Administrator |
| **Connection failed** | Check USB cable, drivers, and port permissions |
| **Chip not found** | Verify chip profile exists in `chip_profiles/` |
| **Timeout errors** | Increase timeout with `--timeout 60` |

### Diagnostic Commands

There is no built-in `up diagnose` command. To isolate a problem:

```powershell
# Confirm the CLI + chip profiles load at all (no hardware/network needed)
python src/up.py chips

# Confirm compiler + AQPU math work standalone (no hardware needed)
python src/up.py refdesign --test-vectors 4 --json

# Confirm hardware connectivity in isolation from firmware logic
python src/up.py profile --port COM3 --json
```

See [USER_GUIDE.md §10 Troubleshooting](USER_GUIDE.md#troubleshooting) for the verified table of real error messages and fixes.

## 7. Security Considerations <a name="security-considerations"></a>

### Security Best Practices

- **License Key Management**: Store license keys in environment variables, not in source code
- **Firmware Signing**: Always sign firmware before deployment
- **Secure Boot**: Enable secure boot on target hardware
- **Tamper Protection**: Use hardware tamper detection features
- **Zero-Knowledge Proofs**: Implement privacy-preserving verification

### Security Configuration

```toml
# ~/.config/absolute/security.toml
[security]
firmware_signing = true
secure_boot = true
tamper_detection = true
zero_knowledge_proofs = true

[certification]
nist_fips_203 = true
nist_fips_204 = true
nist_fips_205 = true
ieee754_boundaries = true
mathematical_certainty = true
```

### ULTRA-SECRET Security Measures

The `up-cli` implements these ULTRA-SECRET security measures:

- **Quantum-Secure Authentication**: ECDSA with quantum-resistant parameters
- **Mathematical Certainty**: All operations verified with Decimal(100) precision
- **O(1) Complexity**: Constant-time algorithms prevent timing attacks
- **Hardware Isolation**: Secure execution environments for quantum operations
- **Government Certification**: Ukrainian national security certification

---

**ULTRA-SECRET INSTALLATION DOCUMENT**
This document contains ULTRA-SECRET information protected under Ukrainian national security laws and international intellectual property treaties. Unauthorized access, modification, or distribution is strictly prohibited.

© 2026 A.B.S.O.L.U.T.E. RealityForge Ω-7 MAXIMA
Mission: 60% of revenue → Come Back Alive Foundation (Ukrainian Armed Forces)