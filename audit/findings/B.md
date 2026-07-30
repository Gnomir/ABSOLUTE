# Аудит Група B — Прошивка + Flasher: AQPU ISA, STM32, Flasher CLI

**Аудитор:** Claude Sonnet 4.6 | **Сесія:** 138 | **Дата:** 2026-06-03  
**Статус:** ✅ Готово

---

## 1. СТАН (що підтверджено коректним)

### 1.1 Flasher CLI / GUI
- **`PATENT/Aqpu-flasher/flasher.py`** — повноцінний Tkinter GUI, підтримує 9 типів чіпів: STM32 (UART/SWD/OpenOCD), nRF52840, RP2040 (UF2), ESP32, AVR, AQPU-native (AQPU_COLLAPSE challenge-response). ✅
- Двомовний UI (EN/UA), 100+ рядків перекладів у `TRANSLATIONS` dict. ✅
- `SecurityGuard` singleton + EMERGENCY WIPE кнопка. ✅
- `PATENT/Aqpu-flasher/core/` — 7 файлів: `stm32_uart.py`, `rp2040_uf2.py`, `esp_flash.py`, `avr_flash.py`, `serial_detect.py`, `aqpu_verifier.py`, `security_guard.py`. ✅

### 1.2 AQPU_COLLAPSE Verifier (ISSUE-01/02 fixes підтверджено)
- **`PATENT/Aqpu-flasher/core/aqpu_verifier.py`** — ISSUE-01 ✅: динамічний N=[4, 1023] (BUG-FL-01 fix: was 63 → now 1023, покриває всі три режими). ISSUE-02 ✅: `VerifyProfile` enum (PRODUCTION/FIELD/DEVELOPMENT/LEGACY), epsilon 1e-6..1e-3.
- Nonce + опціональний HMAC-SHA256 PUF binding. ✅

### 1.3 STM32H743 Firmware
- **`PATENT/прошивка/stm32h743/`** — 11 .c + 9 .h файлів: `main.c`, `thermal_monitor.h/c` (4 стани: NORMAL/WARNING/CRITICAL/EMERGENCY, 85/95/105°C), `hardware_init.h/c`, `puf_early_extract.h/c`, `military_modules.h/c`, `system_clock.h/c`.
- `SIMULATION_MODE` ifdef для CI тестів без реального HAL. ✅
- BUG-FW-01 fix задокументований у `main.c`: PUF bridge з RTC backup після .bss init. ✅

### 1.4 AQPU SDK C99 Headers
- **`PATENT/прошивка/aqpu_sdk/`** — 9 заголовків: `aqpu_core.h`, `aqpu_sdk.h`, `aqpu_link16.h`, `aqpu_security.h`, `aqpu_cluster.h`, `aqpu_anti_jam.h`, `aqpu_conformance.h`, `aqpu_verify.h`, `aqpu_arith.h`. ✅
- `aqpu_core.h` — три режими правильно: `REGIME_EXACT` (N≤53), `REGIME_LOGSCALE` (54–1023), `REGIME_UNDERFLOW` (N>1023, P=1.0). Межі `N=53` та `N=1023` відповідають решті codebase. ✅

### 1.5 AQPU Kernel Rust no_std (ISA v2.1)
- **`up-cli/aqpu_kernel/src/lib.rs`** — `cfg_attr(not(test), no_std)`. ✅
- `aqpu_sinf`/`aqpu_cosf` — 7-term Horner polynomials (no libm), error < 5 ULP. ✅
- `aqpu_reduce_angle()` — range reduction до [-π/4, π/4], 5 quadrants. ✅
- `aqpu_collapse()` — `dominant = max(|x|, |y|)` — критична деталь для N>100 де амплітуда в Y. ✅
- ISA v2.1 Extended Arithmetic: Groups A/B/C (RECIP/ABS/CLAMP/SQRT/NORM2/ATAN2/SINCOS/DOT4/MACC/SAT_MUL/UDIV16) — всі присутні. ✅
- PUF-броня: FxHash `wrapping_mul(0x9E3779B1)` + rotation. ✅

### 1.6 SPI Ring
- **`up-cli/src/spi_ring/ring.py`** — `SPIFrame` (MAGIC="AQPU", FNV-1a 32 CRC), `SPIFrameType` (TASK_SLICE/RESULT_PARTIAL/RESULT_FINAL/HEARTBEAT/RESET), `AQPUNode`, `SovereignRing`. ✅
- `CertifiedRingResult` + `compute_certified()` — INT-07 pipeline (repr() serial, HMAC token, transport waterfall). ✅
- Log-sum-exp агрегація при ring traversal. ✅

### 1.7 O.M.N.I. Compiler
- **`up-cli/src/omni_compiler/`** — 5 файлів: `compiler.py` (3-tier pipeline, ChipProfile/CompileResult), `amplitude_branch.py`, `phase_branch.py`, `origami_optimizer.py` (O.R.I.G.A.M.I. Morton Z-curve), `__init__.py`. ✅
- `compiler.load_profile()` — завантажує TOML з `chip_profiles/`. ✅

### 1.8 Chip Profiles
- **`up-cli/chip_profiles/`** — **9 профілів**: stm32h743, stm32h7b0, stm32f767, stm32f429, stm32f403, stm32f103, nrf52840, rp2040, esp32s3. ✅ (ROADMAP очікував 6, реально 9 — більше, не менше).

### 1.9 AQPU Reference Design
- **`up-cli/src/aqpu_refdesign/`** — 5 Python файлів: `isa_v2.py` (ISA v2.1 encoding таблиці), `riscv_encoding.py`, `reference_chip.py`, `hal.py`, `__init__.py`. ✅

### 1.10 AQPU Simulator
- **`PATENT/Aqpu-flasher/aqpu_simulator.py`** — Pure-Python, stdlib only. Реалізує `aqpu_p(N)` із cos²(2εθ), три режими, Link-16 IFF, SPI ring cluster. ✅

### 1.11 Link-16
- **`core/link16/gateway.py`** + **`core/link16/j_messages.py`** — Python модулі: SimulatedGateway, UDPGateway, SerialGateway, J-messages (J00/J20/J30/J35/J70/J120). ✅
- **`api/routes/link16.py`** — 14 REST endpoints. ✅
- **`PATENT/прошивка/aqpu_sdk/aqpu_link16.h`** — C header. ✅

### 1.12 Тест-покриття
- `PATENT/Aqpu-flasher/tests/` — 11 файлів (test_security_guard, test_cli_args, test_aqpu_sdk, test_simulator, test_cli_benchmark, test_cli_selftest, test_avr_esp_rp2040, test_conformance_extended, test_cli_new, test_cli_direction_a, test_aqpu_verifier). 629 тестів. ✅
- `up-cli/tests/` — 10 файлів (test_omni_compiler, test_chip_profiler, test_flash_engine, test_verifier, test_spi_ring, test_spi_ring_certified, test_aqpu_refdesign, test_aqpu_fpga, test_new_commands, test_aqpu_arith). 378 тестів. ✅

---

## 2. НЕДООПРАЦЮВАННЯ

### FINDING B-01 🔴 HIGH — `amplitude_branch.py::collapse()` — wrong theta для N∈[54, 1023], генерує неправильний k_optimal
**Файл:** `up-cli/src/omni_compiler/amplitude_branch.py::collapse()` рядок 34  
**Код:**
```python
theta = math.asin(1.0 / math.sqrt(2 ** min(qubits, 53)))
```

**Проблема:** `min(qubits, 53)` обмежує N до 53 при обчисленні theta для **всіх** N > 53.  
- Для N=100: Python обчислює `theta = arcsin(1/√(2^53)) ≈ 1.054e-8` → `k_opt ≈ 74 617 536`
- Правильний theta (log-scale): `theta ≈ 2^(-50) ≈ 8.88e-16` → `k_opt ≈ 886 226 925 453`

**Чому Python-результат виглядає "правильним":** обидва `k_opt` приводять angle ≈ π/2 → P ≈ 1.0. Тести, що перевіряють лише `probability ≈ 1.0` для N > 53, пройдуть.

**Де реально ламається:** у `generate_c_collapse()` — генерований C код містить `k_opt = 74_617_536` замість `886_226_925_453`. Якщо такий код запустити на фізичному AQPU чіпі з реальним theta(N=100):
- angle на чіпі = 74 617 536 × 8.88e-16 ≈ 6.63e-8 (НЕ π/2!)
- P_chip ≈ sin²(6.63e-8) ≈ 4.4e-15 (майже нуль замість 1.0)

**Scope:** тільки Regime II (54 ≤ N ≤ 1023). Regime I (N ≤ 53) та Regime III (N > 1023) — коректні.

**Рекомендація:**
```python
# Замінити рядок 34:
if qubits <= 53:
    theta = math.asin(1.0 / math.sqrt(2 ** qubits))
else:
    theta = math.ldexp(1.0, -(qubits // 2))  # 2^(-N/2), log-scale
```

---

## 3. ЗАЙВЕ

*(Нічого суттєвого — Group B чистіша за Group A.)*

### FINDING B-02 ℹ️ INFO — `lib.rs` ще імпортує `libm::{expf, floorf, logf, sqrtf}`
**Файл:** `up-cli/aqpu_kernel/src/lib.rs` рядок 28: `use libm::{expf, floorf, logf, sqrtf};`  
**Стан:** CA-2 backlog (задокументований у `feedback/feedback_ca2_libm_fix.md`).  
**Пояснення:** `aqpu_sinf`/`aqpu_cosf` вже переписані на Horner (no libm) ✅; `expf/logf/sqrtf` залишились для `aqpu_batch_collapse` та ін.  
**Статус:** Відома проблема, не нова. Низький пріоритет після AQOE docs.

---

## 4. ВІДСУТНЄ

### FINDING B-03 🔴 HIGH — FPGA RTL Verilog файли відсутні в `up-cli/src/aqpu_refdesign/fpga/`
**MANIFEST очікує:**
- `aqpu_top.v`, `decoder`, `cordic`, `fma`, `logred`, `ice40_wrapper.v` — RTL синтез
- `aqpu_tb.v` — симуляція
- `synth.ys` + `ice40hx8k.pcf` — синтез скрипти

**Реально знайдено:** тільки `Makefile` та `gen_collapse_rom.py`

**CLAUDE.md (сесія 91/88):** "FPGA RTL (aqpu_top/decoder/cordic/fma/logred/ice40_wrapper.v)" — задокументовано як ✅ FIXED.

**Наслідок:** `test_aqpu_fpga.py` (30 тестів) тестує Python simulation model (gen_collapse_rom.py + reference_chip.py), а не реальний RTL.  
**Patent-readiness ризик:** патентний HTML зазначає FPGA implementation — без RTL файлів це твердження не підкріплене кодом у репо.

**Рекомендація:** Або відновити .v файли з останнього backup, або оновити MANIFEST/CLAUDE.md щоб відбивати реальний стан.

---

### FINDING B-04 ℹ️ INFO — `PATENT/Aqpu-flasher/scripts/` містить лише 1 файл
**MANIFEST:** очікує `scripts/` директорію з utility scripts.  
**Реально:** тільки `scripts/generate_heartbeat.py`.  
Скоріше за все інші скрипти не були закомічені або видалені. Низький пріоритет.

---

## 5. РОЗРИВИ ЗВ'ЯЗКІВ

### РОЗРИВ 1 — `amplitude_branch.py` ↔ `aqpu_core.h` (theta formula)
- `aqpu_core.h`: правильний log-scale theta для Regime II (N∈[54,1023])
- `amplitude_branch.py::collapse()`: `min(qubits, 53)` — завжди theta для N=53
- **Розрив:** Python codegen виробляє k_opt несумісний з C firmware для Regime II

### РОЗРИВ 2 — `test_aqpu_fpga.py` ↔ RTL файли
- `test_aqpu_fpga.py` (30 тестів) тестує Python simulation
- Verilog RTL відсутній у репо
- **Розрив:** тести проходять але реальний FPGA синтез не верифікується

### РОЗРИВ 3 — `aqpu_kernel/lib.rs` ↔ `amplitude_branch.py` (theta computation)
- `lib.rs::aqpu_collapse()`: рядок 123 — правильний bit-trick для theta: `127u32.saturating_sub(n_qubits/2)` для N>26
- `amplitude_branch.py`: `min(qubits, 53)` — не використовує той самий bit-trick
- **Розрив:** Python і Rust дають різні k_opt для N∈[54,1023]; Python codegen неправильний

---

## 6. ЗВЕДЕНА ТАБЛИЦЯ

| ID | Пріоритет | Файл | Опис |
|----|-----------|------|------|
| B-01 | 🔴 HIGH | `amplitude_branch.py::collapse()` | `min(qubits, 53)` → wrong k_optimal для N∈[54,1023] у генерованому C коді |
| B-02 | ℹ️ INFO | `aqpu_kernel/src/lib.rs` | libm import (CA-2 backlog, відомо) |
| B-03 | 🔴 HIGH | `up-cli/src/aqpu_refdesign/fpga/` | FPGA RTL .v файли відсутні |
| B-04 | ℹ️ INFO | `PATENT/Aqpu-flasher/scripts/` | Лише 1 скрипт у директорії |

---

## 7. SUMMARY

**Загальна оцінка:** ДОБРИЙ стан — більшість компонентів повні та коректні. Flasher, verifier, STM32 firmware, Rust kernel ISA v2.1, SPI Ring, omni_compiler pipeline — все функціонально.

**Критичні дії:**
1. **B-01**: Виправити theta в `amplitude_branch.py::collapse()` для N∈[54,1023] — інакше код, згенерований O.M.N.I. Compiler для чіпів у Regime II, запустить неправильну кількість ітерацій на фізичному hardware.
2. **B-03**: Відновити або перезгенерувати FPGA RTL .v файли. `test_aqpu_fpga.py` тестує Python sim, не Verilog.
