<div align="center">

# ⚡ AQPU Flasher

**Universal chip programmer — 5 families · 80% of real-world MCUs · Mathematical proof-of-flash**

[![Version](https://img.shields.io/badge/Version-2.2.0-brightgreen?style=flat-square)](pyproject.toml)
[![License: Dual](https://img.shields.io/badge/License-Dual%20%28Non--Commercial%20%2B%20Commercial%29-blue?style=flat-square)](LICENSE)
[![Patent](https://img.shields.io/badge/Patent-Pending%20%28UA%29-orange?style=flat-square)](#license)
[![Python](https://img.shields.io/badge/Python-3.9%2B-yellow?style=flat-square&logo=python&logoColor=white)](https://python.org)
[![Platform](https://img.shields.io/badge/Platform-Windows%20%7C%20Linux%20%7C%20macOS-lightgrey?style=flat-square)](#install)
[![Chips](https://img.shields.io/badge/Chips-STM32%20%7C%20ESP32%20%7C%20AVR%20%7C%20nRF52840%20%7C%20RP2040-cyan?style=flat-square)](#supported-chips)
[![Made in Ukraine](https://img.shields.io/badge/Made%20in-Ukraine%20🇺🇦-FFD700?style=flat-square&labelColor=005BBB)](https://savelife.in.ua)

<br/>

> Dark-theme GUI · Auto port detection · Zero cloud · Works fully offline  
> A **$1 USB-UART adapter** replaces a **$350 J-Link** for most production jobs.  
> **v2.2.0** — `--self-test` CI harness (exit 0/1) · `--benchmark-report` SHA-256 evidence doc · SecurityGuard dead man's switch · HWID binding · `--panic-wipe`

</div>

---

## What is AQPU?

**AQPU** (Analytical Quantum Processing Unit) is a patented computation method that enables
standard ARM Cortex-M microcontrollers — chips costing $1–15 — to compute quantum-search-class
probability calculations in **O(1) time**:

| Platform | Computation time |
|----------|-----------------|
| STM32H743 @ 480 MHz | **18 nanoseconds** |
| nRF52840 @ 64 MHz | ~150 nanoseconds |
| RP2040 @ 133 MHz | ~400 nanoseconds |

No quantum hardware. No cryogenic cooling. No cloud. Works in air-gap environments.

**AQPU Flasher** is the tool that programs your chip with the AQPU firmware — transforming
an ordinary STM32, nRF52840, or RP2040 into a verified AQPU computation node.

After flashing, each chip receives a cryptographic identity via hardware PUF (Physically
Unclonable Function) derived from its unique SRAM entropy. No two chips produce the same
identity — even from the same batch.

---

## Why AQPU Flasher?

| Problem | AQPU Flasher solution |
|---|---|
| Different tool for every chip family | One GUI for STM32, ESP32, AVR, nRF52840, RP2040 |
| J-Link costs $350+ | $1 USB-UART adapter works for STM32 UART bootloader |
| Cloud dependency, internet required | 100% offline, zero telemetry |
| Complex CLI setup for each chip | Auto port detection, preset methods per chip |
| No batch manufacturing support | `--batch boards.csv` mode for production lines |
| EN-only tools | EN / UA language switch built-in |
| No cryptographic node identity | Post-flash PUF verification + chip registry built-in |
| Firmware corruption undetectable | SHA-256 manifest pre-flash check + post-flash readback |
| No way to verify without re-flashing | `--verify-only` mode: challenge-response without reflash |
| Baud rate not configurable in CLI | `--baud RATE` — 921600 default (8× faster than 115200) |

---

## Supported Chips

| Family | Variants | Flash Method | File |
|--------|---------|--------------|------|
| **STM32** | F103 · F429 · H743 · H7B0 · F767 … | UART Bootloader · SWD (pyocd) · OpenOCD | `.bin` `.hex` |
| **ESP32 / ESP8266** | ESP8266 · ESP32 · S3 · C3 · C6 · H2 | esptool auto-detect · ESP-IDF 3-part | `.bin` |
| **AVR / Arduino** | UNO · Nano · Mega · Leonardo · ATtiny85 | avrdude presets + custom | `.hex` `.bin` |
| **nRF52840** | DK · Dongle · custom | SWD (pyocd) · OpenOCD | `.hex` `.bin` |
| **RP2040** | Pico · Pico W · custom | UF2 (USB drive, auto-detected) | `.uf2` |

---

## Quick Start

```bash
# 1. Install minimal dependencies (STM32 UART + RP2040 + AVR)
pip install pyserial

# 2. Run
python flasher.py
```

That's it. The GUI opens, detects your port, and you flash.

---

## Install

```bash
# Minimal — STM32 UART + RP2040 UF2 + AVR (avrdude on system)
pip install pyserial

# Add SWD support (ST-Link / CMSIS-DAP / J-Link)
pip install pyocd

# Add ESP32 / ESP8266 support
pip install esptool

# Install as a package
pip install .
pip install ".[swd]"   # + pyocd
pip install ".[esp]"   # + esptool
pip install ".[all]"   # + both
```

**System tools:**

| Chip | Tool | Install |
|------|------|---------|
| AVR / Arduino | avrdude | `choco install avrdude` · `apt install avrdude` · `brew install avrdude` |
| STM32 / nRF / RP2040 (OpenOCD) | openocd | `choco install openocd` · `apt install openocd` |

> **Python 3.9+ required.** `tkinter` is bundled with the standard Python installer.

### Standalone .exe (Windows — no Python needed)

Download `AQPU_Flasher.exe` from [Releases](../../releases) — single file, no install required.

---

## Usage

### GUI Mode

```bash
python flasher.py
```

1. **Select chip family** — click the chip card (STM32 / ESP32 / AVR / nRF52840 / RP2040)
2. **Port is auto-detected** — or select manually from the dropdown
3. **Pick firmware file** — Browse or drop into `firmware/` folder for auto-listing
4. **⚡ FLASH** — done

Language toggle **EN / UA** is in the top-right corner.

### CLI — Single Board

```bash
# Flash STM32 at maximum speed (921 600 baud)
python flasher.py --chip stm32 --port COM3 --firmware firmware/aqpu.bin

# Flash with explicit baud rate
python flasher.py --chip stm32 --port COM3 --firmware firmware/aqpu.bin --baud 460800

# Flash without post-flash readback (faster; use only on trusted hardware)
python flasher.py --chip stm32 --port COM3 --firmware firmware/aqpu.bin --no-readback

# Flash and output machine-readable JSON (for CI/CD pipelines)
python flasher.py --chip stm32 --port COM3 --firmware firmware/aqpu.bin --json

# ESP32
python flasher.py --chip esp32 --port COM5 --firmware firmware/app.bin

# AVR / Arduino
python flasher.py --chip avr --port COM7 --firmware firmware/sketch.hex --method "Arduino UNO"

# RP2040
python flasher.py --chip rp2040 --firmware firmware/blink.uf2
```

### CLI — Verify Without Re-Flashing

Run the AQPU_COLLAPSE challenge-response on an already-flashed chip — confirms the chip is
authentic and the firmware is computing correctly, **without erasing or re-programming**:

```bash
# Verify only (no reflash)
python flasher.py --verify-only --port COM3

# Verify with PUF key for full HMAC authentication
python flasher.py --verify-only --port COM3 --puf-key aabbccdd11223344...

# Verify with JSON output for CI
python flasher.py --verify-only --port COM3 --json
```

### CLI — Port Discovery

```bash
# List all detected serial ports as JSON
python flasher.py --list-ports
```

Output example:
```json
[
  {"port": "COM3", "chip": "STM32H743", "id": "0x0450", "probed": true},
  {"port": "COM5", "chip": null, "id": null, "probed": false}
]
```

### CLI — Batch Manufacturing

```bash
python flasher.py --batch boards.csv
```

`boards.csv` format:
```csv
port,chip,firmware,method
COM3,stm32,firmware/aqpu_stm32h743.bin,
COM5,esp32,firmware/aqpu_esp32s3.bin,
COM7,avr,firmware/blink.hex,Arduino UNO
```

Produces a timestamped `.ndjson` audit log after completion — useful for production traceability.

### CLI — Security Guard (Field Protection)

> **For military / field deployments with `AQPU_LICENSE_KEY` set.**

```bash
# Check HWID and security status (copy HWID hash for token generation):
python flasher.py --security-status

# Accept a heartbeat token from the activation centre:
python flasher.py --heartbeat '{"issued_utc":"...","expires_utc":"...","hwid_hash":"...","token_id":"...","sig":"..."}'

# Emergency wipe — destroys registry, keys, HWID (irreversible!):
python flasher.py --panic-wipe
```

**At the activation centre (base camp):**

```bash
# Generate a 72-hour token for a specific field laptop:
AQPU_LICENSE_KEY=<your-key> python scripts/generate_heartbeat.py \
    --hwid <16-char-hash-from-security-status> \
    --hours 72
```

**Three-layer field security:**

| Layer | Mechanism | Effect |
|-------|-----------|--------|
| HWID binding | Token signed with SHA-256(machine fingerprint) | Captured token useless on enemy hardware |
| Heartbeat timer | Token expires in 24–720 h | Captured tool locks after timeout |
| Emergency wipe | 3-pass DoD overwrite of registry + keys | Instant sanitisation before capture |

**Workflow for multi-day operation:**
1. Pre-generate tokens for each expected day (e.g., 3 × 24 h tokens)
2. Hand tokens to operator on paper / encrypted USB
3. Operator accepts token each day: `flasher.py --heartbeat '<token>'`
4. If capture is imminent: `flasher.py --panic-wipe` or GUI "⚠ EMERGENCY WIPE" button

**ЗСУ free mode:** if `AQPU_LICENSE_KEY` is not set, all security checks are bypassed — the tool operates without restrictions (open mode, 🟢 badge in title bar).

### CLI — Self-Test (v2.2.0)

CI-harness-compatible integrity check for the complete flasher tool chain.
Exit code `0` = all checks pass, `1` = failure.

```bash
python flasher.py --self-test          # human-readable table
python flasher.py --self-test --json   # JSON: {"self_test_passed": true, "checks": {...}}
```

Five checks: math O(1) formula · all 3 regimes · conformance 5/5 · registry JSON · 7 SDK modules.

### CLI — Benchmark Report (v2.2.0)

Generates a tamper-evident Markdown evidence document with a SHA-256 integrity signature.

```bash
python flasher.py --benchmark-report bench.md          # write Markdown
python flasher.py --benchmark-report bench.md --json   # also print JSON metadata
```

Contains: O(1) formula · three-regime table · live Python latency (50 000 reps) · hardware perf table ·
conformance vectors · competitive analysis · `SHA-256: <hex>` final line.

Suitable for: Brave1 grant submissions · NATO CCDCOE audits · patent filing evidence packages.

### CLI — All Arguments

```
usage: aqpu-flasher [-h] [--chip CHIP] [--port PORT] [--firmware FIRMWARE]
                    [--method METHOD] [--baud RATE] [--no-readback]
                    [--puf-key HEX] [--batch CSV] [--verify-only]
                    [--list-ports] [--json]
                    [--generate-manifest FILE] [--verify-manifest FILE]
                    [--conformance-test] [--sdk-version]
                    [--registry {list,export,clear}]
                    [--heartbeat TOKEN] [--security-status] [--panic-wipe]
                    [--self-test] [--benchmark-report OUTPUT_MD]

arguments:
  --chip CHIP                 stm32 | esp32 | avr | rp2040 | nrf52840
  --port PORT                 COM3, /dev/ttyUSB0, E:\ (UF2 drive)
  --firmware FILE             .bin / .hex / .uf2
  --method METHOD             Flash method or AVR preset
  --baud RATE                 UART baud rate (default: 921600; 0 = auto)
  --no-readback               Skip SHA-256 post-flash readback
  --puf-key HEX               PUF key for HMAC-authenticated AQPU_COLLAPSE
  --batch CSV                 Batch manufacturing mode
  --verify-only               Challenge-response verify without reflash
  --list-ports                List serial ports as JSON
  --json                      Machine-readable JSON output (CI/CD)
  --generate-manifest FILE    Create SHA-256 supply-chain manifest
  --verify-manifest FILE      Check firmware against existing manifest
  --conformance-test          Run 5 canonical challenge self-tests
  --sdk-version               Print SDK module map and canonical reference table
  --registry {list,export,clear}  Manage chips_registry.json
  --heartbeat TOKEN           Accept heartbeat token from activation centre
  --security-status           Print HWID hash + security mode and exit
  --panic-wipe                Emergency zeroize: wipe registry, keys, HWID
  --self-test                 Comprehensive tool self-test (exit 0/1, CI-safe)
  --benchmark-report OUTPUT   Generate Markdown benchmark + SHA-256 report
```

---

## Firmware Integrity

Before flashing, AQPU Flasher verifies the firmware binary against a SHA-256 manifest:

```
firmware/
├── aqpu_stm32h743.bin
└── aqpu_stm32h743.bin.sha256    ← manifest (sha256sum format)
```

Generate with:
```bash
# Linux / macOS
sha256sum aqpu_stm32h743.bin > aqpu_stm32h743.bin.sha256

# Windows PowerShell
(Get-FileHash aqpu_stm32h743.bin -Algorithm SHA256).Hash.ToLower() + "  aqpu_stm32h743.bin" |
  Out-File aqpu_stm32h743.bin.sha256 -Encoding ascii
```

If the manifest exists and the hash does not match → flash is **blocked** with an error.  
If the manifest is absent → a warning is shown and flashing continues (backward compatible).

After flashing, a second SHA-256 readback is performed over UART: the flasher reads back every
byte from the chip's flash memory and compares the SHA-256 digest against the source file.
Use `--no-readback` to skip this step for speed.

---

## AQPU_COLLAPSE Verification (Flash + Prove)

After every flash, AQPU Flasher automatically runs a **challenge-response verification**:

1. Generates a random 128-bit nonce + N (qubit dimensionality challenge)
2. Sends the challenge to the chip over UART
3. The chip computes `P = cos²(2εθ)` using the AQPU O(1) formula
4. The host oracle computes the same P independently
5. Compares results: `|P_chip − P_ref| ≤ 1×10⁻⁵`
6. On match: issues a SHA-256 certificate + records chip in local registry

This proves:
- The chip is **not cloned** (PUF-derived HMAC bound to SRAM entropy)
- The firmware is **computing correctly** (mathematical oracle match)
- The flash write **succeeded** (chip responds to challenge)

---

## Chip Registry

Every successfully verified chip is recorded in `~/.aqoe_flasher/chips_registry.json`:

```json
[
  {
    "timestamp": "2026-05-29T10:15:42Z",
    "chip_id": "0x0450",
    "fw_sha256": "a3f1c2...",
    "P_chip": 0.999939,
    "P_ref": 0.999939,
    "N": 63,
    "nonce": "7f3a...",
    "hmac_verified": false,
    "verified": true,
    "profile": "production"
  }
]
```

`hmac_verified: false` means no PUF key was provided — mathematical match only.  
`hmac_verified: true` requires `--puf-key` (full cryptographic enrollment).

---

## AQPU C SDK v1.0 — Embedded Library

For developers integrating AQPU into their own firmware, the project ships a
**zero-dependency C library** for ARM bare-metal (STM32/nRF52840/RP2040/ESP32-S3).

Located at: `PATENT/прошивка/aqpu_sdk/`

```c
#include "aqpu_sdk.h"   // single include — pulls all 5 modules
AQPU_SDK_INIT(0x20000000UL);  // call in Reset_Handler BEFORE SystemInit
```

| File | Flash | Key API |
|------|-------|---------|
| `aqpu_core.h` | ~2 KB | `AQPU_Compute_P(N)` — O(1), 18 ns @ 480 MHz |
| `aqpu_security.h` | ~3 KB | `AQPU_PUF_Capture()`, `AQPU_IFF_BuildPassport()` |
| `aqpu_cluster.h` | ~1 KB | `AQPU_Cluster_Evaluate()`, 14-byte SPI ring frame |
| `aqpu_anti_jam.h` | ~1 KB | `AQPU_FHop_Next()` — < 10 ns/hop, O(1) sync |
| `aqpu_verify.h` | ~3 KB | `AQPU_ProcessChallenge()` — COLLAPSE v2, 52-byte challenge |
| `aqpu_sdk.h` | header | Master include + `AQPU_SDK_INIT(sram_base)` macro |
| `aqpu_sdk.c` | ~1.5 KB | FIPS 180-4 SHA-256 + HMAC-SHA256 — zero external deps |

**Total footprint: ~12 KB Flash, ~1 KB SRAM.**  
Compiles with `arm-none-eabi-gcc` — no `-lm`, no `-lc` required.

> **Critical integration requirement:** `AQPU_SDK_INIT` must execute as the **very first code in Reset_Handler**, before `SystemInit` and before C runtime BSS/data initialization. SRAM cells must be read in their raw power-on state — this is the PUF entropy source.

---

## Wiring

### STM32 UART Bootloader (BOOT0 = HIGH)

```
USB-UART adapter      STM32
─────────────────     ──────────────────────
TX  ─────────────► PA10  (USART1 RX)
RX  ◄─────────────  PA9  (USART1 TX)
GND ──────────────── GND
                     BOOT0 ── 3.3 V  ← pull HIGH before reset
                     NRST  ── LOW then release (or press Reset)
```

After flashing: pull BOOT0 back to GND and reset.

### ESP32 / ESP8266

Just plug the USB cable — `esptool` handles reset automatically via RTS/DTR.

### nRF52840 (SWD)

```bash
pip install pyocd
pyocd pack install nrf52840    # one-time, ~30 MB
```

Connect probe SWDIO / SWDCLK / GND, select **SWD (pyocd)** method.

### RP2040 (UF2)

1. Hold **BOOTSEL** while plugging USB
2. Board appears as **RPI-RP2** drive
3. AQPU Flasher auto-detects the drive
4. Pick `.uf2` → **⚡ FLASH** — board resets automatically

---

## Firmware Folder

Drop compiled binaries into `firmware/` — they are auto-listed on startup:

```
firmware/
├── aqpu_stm32h743.bin
├── aqpu_esp32s3.bin
├── aqpu_arduino_nano.hex
├── aqpu_nrf52840.hex
└── aqpu_pico.uf2
```

---

## Project Structure

```
aqpu-flasher/
├── flasher.py              # GUI + CLI entry point — tkinter dark theme, EN/UA i18n
│                           #   CLI: --chip --port --firmware --baud --no-readback
│                           #        --verify-only --list-ports --json --puf-key --batch
├── core/
│   ├── stm32_uart.py       # AN3155 UART bootloader (921 600 baud default)
│   │                       #   + read_memory() / verify_flash() SHA-256 readback
│   │                       #   + flash_firmware(verify=True) — full sequence
│   ├── aqpu_verifier.py    # AQPU_COLLAPSE v2 challenge-response oracle
│   │                       #   + verify_over_uart() — N∈[4..63], nonce, HMAC
│   │                       #   + VerifyProfile (PRODUCTION 10⁻⁶ / FIELD / DEV / LEGACY)
│   ├── esp_flash.py        # esptool wrapper — ESP8266/ESP32 all variants
│   ├── avr_flash.py        # avrdude wrapper — Arduino / ATmega / ATtiny
│   ├── rp2040_uf2.py       # UF2 copy + drive detection (Win/Linux/macOS)
│   └── serial_detect.py    # Port scanner + STM32 bootloader probe
├── firmware/               # Drop .bin / .hex / .uf2 + matching .sha256 here
├── tests/
│   └── test_aqpu_verifier.py   # 62 passing tests
├── landing/
│   └── index.html          # Standalone marketing landing page
├── LICENSE                 # Dual License (Non-Commercial + Commercial)
├── COMMERCIAL_LICENSE.md   # Commercial tiers and pricing
├── requirements.txt
├── pyproject.toml          # v2.0.0
└── README.md

PATENT/прошивка/aqpu_sdk/   # AQPU C SDK v1.0 — embedded library
├── aqpu_sdk.h              #   Master include + AQPU_SDK_INIT macro
├── aqpu_core.h             #   O(1) Grover probability (3 precision tiers)
├── aqpu_security.h         #   PUF entropy + BCH ECC + IFF passport 88B
├── aqpu_cluster.h          #   P_c=1−∏(1−P_i) + 14-byte SPI ring frame
├── aqpu_anti_jam.h         #   Weyl FHSS φ=0x9E3779B9 + spectral flatness
├── aqpu_verify.h           #   COLLAPSE v2 — 52B challenge / 72B response
└── aqpu_sdk.c              #   FIPS 180-4 SHA-256 + HMAC-SHA256 (~1.5 KB)

~/.aqoe_flasher/
├── config.json             # Persistent session state (port/chip/method/fw/lang)
└── chips_registry.json     # Tamper-evident audit trail of all verified chips
```

---

## License

**Dual License — see [`LICENSE`](LICENSE) and [`COMMERCIAL_LICENSE.md`](COMMERCIAL_LICENSE.md)**

| Use case | License | Cost |
|---|---|---|
| Personal / hobby / maker | Non-Commercial License | Free |
| Academic / research / non-profit | Non-Commercial License | Free |
| **ЗСУ · НГУ · Тероборона · Ukrainian volunteers 🇺🇦** | **Ukrainian Defense Exception** | **Free forever** |
| EMS / production / commercial product | Commercial License | Paid |

> **Patent Pending (Ukraine).** The AQPU computation method implemented in the firmware
> flashed by this tool is subject to a pending patent application filed by
> Mironov Mykhailo Viktorovych (UkrPatent, 2026).  
> The flasher software itself is licensed under the terms above.

For commercial licensing inquiries: **obukhivua@gmail.com**  
Subject: `AQPU Flasher — Commercial License Inquiry`

---

## Contributing

Bug reports and suggestions are welcome via [Issues](../../issues).

If you add support for a new chip family or flash method, open a pull request with:
- The new `core/` module
- At least one test case
- Updated chip entry in `CHIPS` list in `flasher.py`

Please do not submit code that removes or weakens the Ukrainian Defense Exception.

---

## Support This Project

AQPU Flasher is built by a solo Ukrainian inventor working without institutional funding.
This tool, and the AQPU computation method behind it, were developed independently —
driven by the belief that powerful computation should not require expensive hardware or cloud services.

**60% of all commercial licensing revenue is donated to the**  
**[Come Back Alive Foundation](https://savelife.in.ua) — supporting the Ukrainian Armed Forces. 🇺🇦**

If AQPU Flasher saves you money, time, or opens new possibilities for your project —
any support is genuinely appreciated and goes directly toward continued development:

- ☕ **[Ko-fi](https://ko-fi.com/aqpuflasher)** — one-time support, no account required
- ❤️ **[GitHub Sponsors](https://github.com/sponsors/mironov-mykhailo)** — monthly support

> For Ukrainian defense teams, volunteers, and Armed Forces:  
> **AQPU Flasher is free. Forever. No registration, no conditions.**  
> See the Ukrainian Defense Exception in [`LICENSE`](LICENSE).

---

## Mission

**Author:** Mironov Mykhailo Viktorovych  
Part of the **A.B.S.O.L.U.T.E. / AQPU** ecosystem.

> Standard microcontrollers — costing as little as $1 — should be capable of  
> computation that today requires million-dollar quantum hardware.  
> That is what AQPU makes possible.
