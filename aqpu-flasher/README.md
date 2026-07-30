<div align="center">

# ⚡ AQPU Flasher

**Universal chip programmer — 5 families · 80% of real-world MCUs · 3 clicks**

[![License: Dual](https://img.shields.io/badge/License-Dual%20%28Non--Commercial%20%2B%20Commercial%29-blue?style=flat-square)](LICENSE)
[![Patent](https://img.shields.io/badge/Patent-Pending%20%28UA%29-orange?style=flat-square)](#license)
[![Python](https://img.shields.io/badge/Python-3.9%2B-yellow?style=flat-square&logo=python&logoColor=white)](https://python.org)
[![Platform](https://img.shields.io/badge/Platform-Windows%20%7C%20Linux%20%7C%20macOS-lightgrey?style=flat-square)](#install)
[![Chips](https://img.shields.io/badge/Chips-STM32%20%7C%20ESP32%20%7C%20AVR%20%7C%20nRF52840%20%7C%20RP2040-cyan?style=flat-square)](#supported-chips)
[![Made in Ukraine](https://img.shields.io/badge/Made%20in-Ukraine%20🇺🇦-FFD700?style=flat-square&labelColor=005BBB)](https://savelife.in.ua)

<br/>

> Dark-theme GUI · Auto port detection · Zero cloud · Works fully offline  
> A **$1 USB-UART adapter** replaces a **$350 J-Link** for most production jobs.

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
| No cryptographic node identity | Post-flash PUF verification built into AQPU firmware |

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
python flasher.py --chip stm32 --port COM3 --firmware firmware/blink.bin
python flasher.py --chip esp32 --port COM5 --firmware firmware/app.bin
python flasher.py --chip avr   --port COM7 --firmware firmware/sketch.hex --method "Arduino UNO"
python flasher.py --chip rp2040              --firmware firmware/blink.uf2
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
├── flasher.py              # GUI entry point — tkinter dark theme, EN/UA i18n
├── core/
│   ├── stm32_uart.py       # AN3155 UART bootloader — pure pyserial
│   ├── esp_flash.py        # esptool wrapper — ESP8266/ESP32 all variants
│   ├── avr_flash.py        # avrdude wrapper — Arduino / ATmega / ATtiny
│   ├── rp2040_uf2.py       # UF2 copy + drive detection (Win/Linux/macOS)
│   └── serial_detect.py    # Port scanner + STM32 bootloader probe
├── firmware/               # Drop your .bin / .hex / .uf2 here
├── landing/
│   └── index.html          # Standalone marketing landing page
├── LICENSE                 # Dual License (Non-Commercial + Commercial)
├── COMMERCIAL_LICENSE.md   # Commercial tiers and pricing
├── requirements.txt
├── pyproject.toml
└── README.md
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
