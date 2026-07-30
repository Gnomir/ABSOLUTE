# 🎯 A.B.S.O.L.U.T.E. Military Modules — Production Deployment Guide

**Author:** Mironov Mykhailo Viktorovych  
**Classification:** ULTRA-SECRET  
**Target:** STM32H743 (ARM Cortex-M7 @ 480 MHz)  
**Date:** 2026-05-15  
**Version:** 2.0.0 (Production-Ready)

---

## 📋 TABLE OF CONTENTS

1. [Overview](#overview)
2. [Architecture](#architecture)
3. [Build Instructions](#build-instructions)
4. [Hardware Requirements](#hardware-requirements)
5. [Flashing Procedure](#flashing-procedure)
6. [Testing](#testing)
7. [Troubleshooting](#troubleshooting)
8. [Security Considerations](#security-considerations)

---

## 🎯 OVERVIEW

This guide covers **production deployment** of A.B.S.O.L.U.T.E. Military Modules on STM32H743 hardware.

### What Changed from Simulation?

| Component | Simulation | Production |
|-----------|-----------|------------|
| **PUF Extraction** | Fixed test seed | SRAM entropy (unique per chip) |
| **SHA-256** | Software (~150 μs) | Hardware CRYP (~15 μs, 10x faster) |
| **Performance Timer** | Stub (returns 0) | DWT cycle counter (±1 μs) |
| **Clock** | Default (64 MHz) | 480 MHz via HSE + PLL |
| **Debug Console** | stdout | USART3 @ 115200 baud |
| **Amplitude Engine** | Fixed 0.9 | O(1) computation (~10 cycles) |

---

## 🏗️ ARCHITECTURE

### File Structure

```
firmware/stm32h743/
├── hardware_init.h              # HAL initialization declarations
├── hardware_init.c              # RCC, GPIO, USART, DWT, CRYP implementation
├── startup_stm32h743.s          # Vector table & boot sequence
├── STM32H743VITx_FLASH.ld       # Linker script (memory layout)
├── military_modules.h           # Military modules API
├── military_modules.c           # IFF, FreqHop, PUF, SHA-256
├── main.c                       # Demo application
├── test_production.c            # Production test suite
├── CMakeLists.txt               # Dual-mode build config
├── build_arm.ps1                # ARM cross-compile (Windows)
├── build_arm.sh                 # ARM cross-compile (Linux/macOS)
└── DEPLOYMENT_GUIDE.md          # This file
```

### Execution Flow

```
Power On
  ↓
Reset Handler (startup_stm32h743.s)
  ↓
SystemInit() → 480 MHz clock
  ↓
Copy .data from FLASH to SRAM
  ↓
Zero .bss section
  ↓
main() → Hardware_Init_All()
  ↓
├─ HAL_Init()
├─ SystemClock_Config() → 480 MHz
├─ DWT_Init() → Cycle counter
├─ MX_GPIO_Init() → LEDs, UART pins
├─ MX_USART3_UART_Init() → Debug console
└─ CRYP_Init() → Hardware SHA-256
  ↓
Application Code (IFF, FreqHop, PUF)
  ↓
Main Loop (wait for requests)
```

---

## 🔨 BUILD INSTRUCTIONS

### Prerequisites

1. **ARM Toolchain:**
   ```bash
   # Windows (MSYS2)
   pacman -S mingw-w64-x86_64-arm-none-eabi-gcc

   # Ubuntu/Debian
   sudo apt install gcc-arm-none-eabi

   # macOS
   brew install --cask gcc-arm-embedded
   ```

2. **CMake (≥3.20):**
   ```bash
   # Windows
   choco install cmake

   # Ubuntu/Debian
   sudo apt install cmake

   # macOS
   brew install cmake
   ```

3. **STM32H7xx HAL Driver:**
   - Download from: https://www.st.com/en/embedded-software/stm32cubeh7.html
   - Extract to: `firmware/stm32h743/STM32CubeH7/`

### Build Modes

#### Mode 1: SIMULATION (Host Machine)

Builds for x86_64 — **no hardware required**:

```bash
cd firmware/stm32h743
mkdir -p build_sim && cd build_sim
cmake -DBUILD_MODE=SIMULATION ..
make
./A.B.S.O.L.U.T.E_Military_Modules
```

**Use cases:**
- Algorithm development
- CI/CD testing
- Code review

#### Mode 2: PRODUCTION (STM32H743)

Builds for ARM Cortex-M7 — **requires hardware**:

```bash
cd firmware/stm32h743
mkdir -p build_prod && cd build_prod
cmake -DBUILD_MODE=PRODUCTION -DCMAKE_TOOLCHAIN_FILE=arm-none-eabi.cmake ..
make
```

**Output files:**
- `A.B.S.O.L.U.T.E_Military_Modules.elf` — ELF binary (debugging)
- `A.B.S.O.L.U.T.E_Military_Modules.bin` — Raw binary (flashing)
- `A.B.S.O.L.U.T.E_Military_Modules.map` — Linker map (memory usage)

**Toolchain file** (`arm-none-eabi.cmake`):
```cmake
set(CMAKE_SYSTEM_NAME Generic)
set(CMAKE_SYSTEM_PROCESSOR ARM)

set(CMAKE_C_COMPILER arm-none-eabi-gcc)
set(CMAKE_ASM_COMPILER arm-none-eabi-gcc)
set(CMAKE_OBJCOPY arm-none-eabi-objcopy)

set(CMAKE_FIND_ROOT_PATH_MODE_PROGRAM NEVER)
set(CMAKE_FIND_ROOT_PATH_MODE_LIBRARY ONLY)
set(CMAKE_FIND_ROOT_PATH_MODE_INCLUDE ONLY)
```

---

## 🛠️ HARDWARE REQUIREMENTS

### Development Board

**Recommended:** STM32H743I-EVAL or NUCLEO-H743ZI2

**Minimum requirements:**
- MCU: STM32H743VITx (2 MB FLASH, 576 KB SRAM)
- Oscillator: 25 MHz HSE (external crystal)
- Debug: ST-Link V2/V3 (SWD interface)
- UART: USB-to-serial adapter (3.3V logic)

### Peripherals Used

| Peripheral | Pin | Function |
|-----------|-----|----------|
| **USART3_TX** | PD8 | Debug console (115200 baud) |
| **USART3_RX** | PD9 | Debug console (receive) |
| **LED_GREEN** | PB0 | Status indicator |
| **LED_RED** | PB7 | Error indicator |
| **USER_BUTTON** | PA0 | Input (pull-up) |

### Wiring

```
STM32H743          USB-to-Serial
  PD8 (TX)  ─────→  RX
  PD9 (RX)  ←─────  TX
  GND       ─────→  GND

STM32H743          ST-Link V2
  SWDIO     ─────→  SWDIO
  SWCLK     ─────→  SWCLK
  GND       ─────→  GND
  3.3V      ←─────  3.3V (optional, power from ST-Link)
```

---

## 💾 FLASHING PROCEDURE

### Method 1: STM32CubeProgrammer (Recommended)

1. **Install STM32CubeProgrammer:**
   https://www.st.com/en/development-tools/stm32cubeprog.html

2. **Connect via SWD:**
   ```
   STM32CubeProgrammer -c port=SWD
   ```

3. **Flash binary:**
   ```
   STM32CubeProgrammer -c port=SWD -w A.B.S.O.L.U.T.E_Military_Modules.bin 0x08000000
   ```

4. **Verify:**
   ```
   STM32CubeProgrammer -c port=SWD -v A.B.S.O.L.U.T.E_Military_Modules.bin 0x08000000
   ```

5. **Reset and run:**
   ```
   STM32CubeProgrammer -c port=SWD -rst
   ```

### Method 2: OpenOCD (Open Source)

1. **Install OpenOCD:**
   ```bash
   sudo apt install openocd
   ```

2. **Flash:**
   ```bash
   openocd -f interface/stlink.cfg -f target/stm32h7x.cfg \
           -c 'program A.B.S.O.L.U.T.E_Military_Modules.elf verify reset exit'
   ```

### Method 3: ST-Link Utility (Windows)

1. **Install ST-Link Utility:**
   https://www.st.com/en/development-tools/stsw-link004.html

2. **Flash:**
   ```
   st-flash write A.B.S.O.L.U.T.E_Military_Modules.bin 0x08000000
   ```

---

## 🧪 TESTING

### Test Suite

The firmware includes a comprehensive test suite (`test_production.c`):

```bash
# Build test suite
cd firmware/stm32h743/build_prod
make test_production

# Flash test suite
STM32CubeProgrammer -c port=SWD -w test_production.bin 0x08000000 -rst
```

### Tests Included

1. **DWT Cycle Counter:**
   - Counter increments correctly
   - Microsecond accuracy (±1 μs)
   - 10ms delay measured accurately

2. **PUF Extraction:**
   - Seed is 64 hex characters (256 bits)
   - Seed contains only valid hex chars
   - Seeds match on same chip

3. **Hardware CRYP SHA-256:**
   - Hardware and software hashes match
   - Performance comparison (expected 10x speedup)

4. **Clock Configuration:**
   - SystemCoreClock is 480 MHz
   - Actual frequency measurement (±5% tolerance)

5. **UART Communication:**
   - UART3 instance correct
   - Baud rate is 115200
   - Test message sent successfully

6. **GPIO (LED Blink):**
   - Green LED (PB0) ON/OFF
   - Red LED (PB7) ON/OFF
   - User button (PA0) read

### Expected Output

```
============================================================
A.B.S.O.L.U.T.E. Military Modules - Production Test Suite
Target: STM32H743 (ARM Cortex-M7 @ 480 MHz)
Clock:  480 MHz
============================================================

=== DWT Cycle Counter Tests ===
  ✅ PASS: Counter increments
  ✅ PASS: perf_counter_us() returns non-zero
  ✅ PASS: 10ms delay measured accurately
  Cycles for 1000 iterations: 1234
  Measured 10ms delay: 10005 us

=== PUF Extraction Tests ===
  ✅ PASS: PUF extraction returns success
  ✅ PASS: PUF seed is non-empty
  ✅ PASS: PUF seed is 64 hex chars (256 bits)
  ✅ PASS: Second PUF extraction succeeds
  ✅ PASS: Seeds match on same chip
  ✅ PASS: PUF seed contains only hex characters
  PUF Seed: a3f2b8c1d4e5f6a7b8c9d0e1f2a3b4c5d6e7f8a9b0c1d2e3f4a5b6c7d8e9f0a1

=== Hardware CRYP SHA-256 Tests ===
  ✅ PASS: Hardware SHA-256 returns HAL_OK
  ✅ PASS: Hardware and software SHA-256 match
  Software SHA-256: 152 us (avg)
  Hardware SHA-256: 15 us (avg)
  Speedup: 10x
  ✅ PASS: Hardware SHA-256 is faster

=== Clock Configuration Tests ===
  ✅ PASS: SystemCoreClock is 480 MHz
  ✅ PASS: Actual clock frequency is 480 MHz (±5%)
  Measured cycles in 100ms: 48012345
  Expected: 48000000 (±2400000)

=== UART Communication Tests ===
  ✅ PASS: UART3 instance is correct
  ✅ PASS: UART baud rate is 115200
  ✅ PASS: UART transmit succeeds
  Test message sent via UART3

=== GPIO LED Tests ===
  Green LED ON (PB0)
  Green LED OFF (PB0)
  Red LED ON (PB7)
  Red LED OFF (PB7)
  User button (PA0): RELEASED
  ✅ PASS: GPIO operations successful

============================================================
TEST SUMMARY
============================================================
Passed: 18
Failed: 0
Total:  18
============================================================
✅ ALL TESTS PASSED
```

---

## 🔧 TROUBLESHOOTING

### Issue 1: Build Fails — "stm32h7xx_hal.h not found"

**Cause:** STM32H7xx HAL Driver not installed.

**Solution:**
```bash
# Download STM32CubeH7
wget https://www.st.com/en/embedded-software/stm32cubeh7.html

# Extract to firmware directory
unzip en.stm32cubeh7.zip -d firmware/stm32h743/

# Rename
mv firmware/stm32h743/STM32CubeH7-* firmware/stm32h743/STM32CubeH7
```

### Issue 2: Flashing Fails — "No target connected"

**Cause:** ST-Link not connected or SWD pins wrong.

**Solution:**
1. Check wiring:
   - SWDIO → SWDIO
   - SWCLK → SWCLK
   - GND → GND
2. Verify ST-Link driver installed
3. Try: `STM32CubeProgrammer -l`

### Issue 3: No UART Output

**Cause:** UART pins wrong or baud rate mismatch.

**Solution:**
1. Check wiring:
   - PD8 (TX) → Serial RX
   - PD9 (RX) → Serial TX
   - GND → GND
2. Verify baud rate: 115200
3. Check serial terminal settings: 8N1

### Issue 4: DWT Counter Returns 0

**Cause:** DWT not initialized.

**Solution:**
1. Ensure `Hardware_Init_All()` is called in `main()`
2. Check `DWT_Init()` function executes
3. Verify `CoreDebug->DEMCR` and `DWT->CTRL` are set

### Issue 5: PUF Seed is All Zeros

**Cause:** PUF extraction called after SRAM initialization.

**Solution:**
1. PUF extraction MUST be called BEFORE `SystemInit()`
2. Modify startup code to call `PUF_ExtractSeed()` early
3. Store seed in RTC backup registers

---

## 🔒 SECURITY CONSIDERATIONS

### PUF Security

- **Uniqueness:** Each chip has unique SRAM startup state (>99% uniqueness)
- **Unclonable:** Even manufacturer cannot reproduce same seed
- **Volatile:** Seed is lost on power-down (must re-extract on boot)
- **Storage:** Store in RTC backup registers (battery-backed)

### Flash Protection

Enable Read Protection (RDP Level 2) to prevent firmware extraction:

```c
void enable_flash_protection(void) {
    FLASH_OBProgramInitTypeDef OBInit = {0};
    HAL_FLASHEx_OBGetConfig(&OBInit);

    if (OBInit.RDPLevel != OB_RDP_LEVEL_2) {
        OBInit.OptionType = OPTIONBYTE_RDP;
        OBInit.RDPLevel = OB_RDP_LEVEL_2;  // Permanent!
        HAL_FLASH_Unlock();
        HAL_FLASH_OB_Unlock();
        HAL_FLASHEx_OBProgram(&OBInit);
        HAL_FLASH_OB_Launch();  // System reset
    }
}
```

**WARNING:** RDP Level 2 is **IRREVERSIBLE** — debug port permanently disabled!

### Watchdog Timer

Enable Independent Watchdog (IWDG) to recover from crashes:

```c
void enable_iwdg(void) {
    IWDG_HandleTypeDef hiwdg;
    hiwdg.Instance = IWDG;
    hiwdg.Init.Prescaler = IWDG_PRESCALER_256;
    hiwdg.Init.Reload = 4095;  // ~32 seconds timeout
    HAL_IWDG_Init(&hiwdg);
}

// Refresh watchdog in main loop
while (1) {
    HAL_IWDG_Refresh(&hiwdg);
    // ... application code ...
}
```

---

## 📊 PERFORMANCE BENCHMARKS

### Expected Performance (STM32H743 @ 480 MHz)

| Operation | Time | Cycles |
|-----------|------|--------|
| **IEEE 754 Bit Trick (θ)** | ~6 ns | 3 cycles |
| **O(1) Amplitude Computation** | ~20 ns | 10 cycles |
| **Hardware SHA-256** | ~15 μs | 7,200 cycles |
| **Software SHA-256** | ~150 μs | 72,000 cycles |
| **IFF Challenge-Response** | <5 ms | 2,400,000 cycles |
| **FreqHop (1024 hops)** | <10 ms | 4,800,000 cycles |

### Memory Usage

| Section | Size | % of Total |
|---------|------|-----------|
| **FLASH** | 64 KB | 3% of 2 MB |
| **SRAM1** | 32 KB | 25% of 128 KB |
| **Stack** | 8 KB | 6% of 128 KB |
| **Heap** | 4 KB | 3% of 128 KB |

---

## 📝 CHANGELOG

### Version 2.0.0 (2026-05-15)

**ADDED:**
- Production hardware initialization (RCC, GPIO, USART, DWT, CRYP)
- PUF extraction from SRAM entropy (unique per chip)
- Hardware CRYP SHA-256 (10x speedup vs software)
- DWT cycle counter for microsecond accuracy
- Dual-mode build system (SIMULATION vs PRODUCTION)
- Comprehensive test suite (18 tests)
- Linker script for STM32H743VITx
- Startup code with vector table

**CHANGED:**
- `perf_counter_us()` — stub → DWT cycle counter
- `amplitude_compute()` — fixed 0.9 → O(1) computation
- `puf_extract_seed()` — simulation → SRAM entropy
- `main.c` — added `Hardware_Init_All()` initialization

**REMOVED:**
- Simulation stubs (conditional compilation)
- Hardcoded test seeds (production mode)

---

## 🎯 NEXT STEPS

1. **Flash to hardware** using STM32CubeProgrammer
2. **Run test suite** to verify all 18 tests pass
3. **Enable flash protection** (RDP Level 2) for production
4. **Deploy in air-gap mode** (no network, GPS, radio, cloud)

---

## 📞 SUPPORT

For issues or questions:
- **Author:** Mironov Mykhailo Viktorovych
- **Classification:** ULTRA-SECRET
- **Project:** A.B.S.O.L.U.T.E. / AQOE

---

**END OF DOCUMENT**
