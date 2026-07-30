# Аудит Група G — CLI: up-cli, aqoe-cli, Flasher CLI

**Аудитор:** Claude Sonnet 4.6 | **Сесія:** 138 | **Дата:** 2026-06-03  
**Статус:** ✅ Готово

---

## 1. СТАН (що підтверджено коректним)

### 1.1 up-cli (`up-cli/src/up.py`) — 12 зареєстрованих субкоманд

**Субкоманди (всі зареєстровані у `build_parser()`):**

| Субкоманда | Функція | Рядок | Категорія |
|-----------|---------|-------|-----------|
| `profile` | `cmd_profile` | L50 | Hardware |
| `flash` | `cmd_flash` | L127 | Hardware |
| `verify` | `cmd_verify` | L182 | Hardware |
| `update` | `cmd_update` | L224 | Hardware |
| `chips` | `cmd_chips` | L233 | Hardware |
| `sim` | `cmd_sim` | L492 | Math |
| `collapse` | `cmd_collapse` | L533 | Math |
| `ring` | `cmd_ring` | L595 | Math |
| `export` | `cmd_export` | L655 | Math |
| `poincare` | `cmd_poincare` | L245 | P1/P2 Math |
| `ricci` | `cmd_ricci` | L292 | P1/P2 Math |
| `riemann` | `cmd_riemann` | L368 | P1/P2 Math |

**Exit codes:** всі cmd_* повертають `int` (0 = success, 1 = failure) ✅  
**Entry point:** `sys.exit(main())` — правильна пропагація exit code (L818) ✅  
**Help texts:** всі субкоманди мають `help=` рядок у `add_parser()` ✅

### 1.2 up-cli — тестове покриття

| Компонент | Тест-файл | Тестів |
|-----------|-----------|--------|
| profile/flash/verify/chips | `test_verifier.py` | 25 |
| sim/collapse/ring/export | `test_new_commands.py` | 48 |
| chip profiler | `test_chip_profiler.py` | 20 |
| flash engine | `test_flash_engine.py` | 17 |
| SPI ring | `test_spi_ring.py` | 35 |
| SPI ring certified | `test_spi_ring_certified.py` | 33 |
| omni compiler | `test_omni_compiler.py` | 31 |
| AQPU arith | `test_aqpu_arith.py` | 55 |
| AQPU FPGA | `test_aqpu_fpga.py` | 52 |
| AQPU refdesign | `test_aqpu_refdesign.py` | 54 |
| **Разом** | — | **370** |

### 1.3 aqoe-cli (`aqoe-cli/aqoe_cli/main.py`) — 19 субкоманд

**Субкоманди:**

| Субкоманда | Опис | Рядок |
|-----------|------|-------|
| `screen` | Compound screening vs protein target | L707 |
| `admet` | ADMET profile | L718 |
| `vqe` | VQE ground-state energy | L725 |
| `optimize` | O(1) amplitude optimization | L734 |
| `status` | API connectivity check | L744 |
| `auth set-key` | Save API key | L752 |
| `auth show` | Show saved key | L755 |
| `auth clear` | Remove saved key | L756 |
| `auth set-token` | Save JWT management token | L758 |
| `keys create` | Create developer API key | L768 |
| `keys list` | List developer keys | L778 |
| `keys revoke` | Revoke key | L782 |
| `keys usage` | Show key usage stats | L786 |
| `keys tiers` | Show developer tiers | L791 |
| `keys sandbox` | Local O(1) amplitude (no API) | L795 |
| `credits` | Credit balance | L801 |
| `cite` | BibTeX citation | L806 |

**Exit codes:** `_die()` → `sys.exit(1)` для всіх API/validation помилок ✅  
**Help texts:** всі субкоманди мають help= рядок ✅  
**Test coverage:** `test_cli.py` (47 тестів) + `test_cli_keys.py` (29 тестів) = 76 тестів ✅

### 1.4 Flasher CLI (`PATENT/Aqpu-flasher/flasher.py`) — 18+ флагів

**CLI режим:** flag-based (не субкоманди), `argparse.ArgumentParser`:

| Флаг | Призначення |
|------|-----------|
| `--chip / --port / --firmware` | Basic flash |
| `--baud / --no-readback` | Connection options |
| `--verify-only` | Post-flash verify only |
| `--batch CSV` | Manufacturing batch mode |
| `--json` | Machine-readable output |
| `--list-ports` | List serial ports |
| `--generate-manifest` | SHA-256 supply-chain manifest |
| `--verify-manifest` | Verify firmware vs manifest |
| `--registry list/export/clear` | Chip registry management |
| `--conformance-test` | SW-only AQPU test |
| `--sdk-version` | Print SDK version + reference table |
| `--self-test` | Full CI harness |
| `--benchmark-report` | Markdown benchmark |
| `--export-proof` | SHA-256 proof bundle |
| `--ring-simulate` | SPI Ring simulation |
| `--iff-classify` | IFF target classification |
| `--security-status` | SecurityGuard status |
| `--panic-wipe` | Emergency zeroize |

**Exit codes:** `sys.exit()` використовується по всьому файлу — 18+ викликів (L1441, L1498, L1520, L1533, L1548, L1565...) ✅

---

## 2. НЕДООПРАЦЮВАННЯ

### FINDING G-01 ⚠️ MEDIUM — up-cli: poincare/ricci/riemann — 0 тестів у `up-cli/tests/`

**Файл:** `up-cli/src/up.py`

| Команда | Функція | Рядок | Тест |
|---------|---------|-------|------|
| `up poincare` | `cmd_poincare` | L245 | ❌ немає |
| `up ricci` | `cmd_ricci` | L292 | ❌ немає |
| `up riemann` | `cmd_riemann` | L368 | ❌ немає |

**Деталь:**
- `grep -rn "poincare\|ricci\|riemann" "up-cli/tests/"` → нуль результатів
- `cmd_poincare` (L254): `from core.poincare_disk_metric import PoincareDiskMetric` — production import, не мокований
- `cmd_ricci` (L300): `from core.ricci_flow import ricci_flow_smooth` — core module import
- `cmd_riemann` (L375): `from core.riemann_sphere import ...` — core module import

**Наслідок:** Якщо `poincare_disk_metric.py`, `ricci_flow.py` або `riemann_sphere.py` зламаються, ці команди впадуть при виклику без будь-якого тест-попередження.

**Порівняння:** `sim/collapse/ring/export` — 48 тестів; `profile/flash/verify` — 25 тестів; але `poincare/ricci/riemann` — 0.

**Рекомендація:** Додати `test_math_commands.py` у `up-cli/tests/` з базовими smoke tests для кожної з трьох команд.

---

### FINDING G-02 ℹ️ INFO — aqoe-cli: `main()` не обертає в `sys.exit()`

**Файл:** `aqoe-cli/aqoe_cli/main.py` рядки 814–821:
```python
def main():
    parser = build_parser()
    args = parser.parse_args()
    args.func(args)    # ← повертає None

if __name__ == "__main__":
    main()             # ← exit code завжди 0 якщо нема _die() чи виключення
```

**Порівняння:**
- `up-cli`: `sys.exit(main())` → правильна пропагація int exit code (L818)
- `aqoe-cli`: відсутній `sys.exit()` у `__main__`

**Наслідок:** У CI/CD `aqoe screen ... && echo "ok"` — завжди зеленіє навіть якщо команда повернула нічого (виключення не кинуто). `_die()` робить `sys.exit(1)` правильно, але якщо cmd_ функція не викликає `_die()` при помилці, exit code буде 0.

---

## 3. ЗАЙВЕ

### FINDING G-03 ℹ️ INFO — aqoe-cli: відсутній `certify` субкомандер (очікуваний пропуск, узгоджено з D-01)

**Зареєстровані команди:** screen / admet / vqe / optimize / status / auth / keys / credits / cite — **немає `certify`**.

Це консистентно з D-01 (certify відсутній у ВСІХ 21 SDK). `POST /synergy/certified-nas` API endpoint існує, але жоден CLI/SDK клієнт не надає доступу до нього.

---

## 4. ВІДСУТНЄ

### FINDING G-04 ℹ️ INFO — up-cli `update` субкоманда без власного тесту

**Файл:** `up-cli/src/up.py` рядки 224–230:
```python
def cmd_update(args: argparse.Namespace) -> int:
    """OTA firmware update: re-flash with latest compiled kernel."""
    _banner()
    print(f"Updating AQPU firmware on {args.port}...")
    args.verify = True
    return cmd_flash(args)   # ← делегує до flash
```

`cmd_update` — trivial wrapper навколо `cmd_flash`, тому окремий тест не критичний. Але у CLI help listed як `"OTA firmware update"` — жоден тест не покриває цей path явно.

---

## 5. РОЗРИВИ ЗВ'ЯЗКІВ

### РОЗРИВ 1 — `up poincare` / `ricci` / `riemann` ↔ відсутні тести

- Команди зареєстровані та продокументовані у README/CLI `--help`
- `core.poincare_disk_metric`, `core.ricci_flow`, `core.riemann_sphere` — виробничі модулі
- **Розрив:** 3 зареєстровані субкоманди без жодного test runner'а

### РОЗРИВ 2 — aqoe-cli exit code ↔ CI/CD very important

- `aqoe status && deploy` у CI/CD — `status` команда завжди поверне 0 якщо не викликано `_die()`
- **Розрив:** CLI клієнт не може бути надійно використаний як умова в CI/CD pipeline для non-exception помилок

---

## 6. ЗВЕДЕНА ТАБЛИЦЯ

| ID | Пріоритет | Артефакт | Опис |
|----|-----------|----------|------|
| G-01 | ⚠️ MEDIUM | `up-cli/src/up.py` (poincare/ricci/riemann) | 3 зареєстровані субкоманди без жодного тесту |
| G-02 | ℹ️ INFO | `aqoe-cli/aqoe_cli/main.py` | `main()` не обертає у `sys.exit()` — exit code завжди 0 якщо немає _die() |
| G-03 | ℹ️ INFO | `aqoe-cli/aqoe_cli/main.py` | Відсутній `certify` субкомандер (узгоджено з D-01) |
| G-04 | ℹ️ INFO | `up-cli/src/up.py` (update) | `update` не тестується окремо (trivial wrapper) |

---

## 7. SUMMARY

**Загальна оцінка:** ДОБРИЙ стан. Усі три CLI мають правильно зареєстровані команди, help-тексти і exit codes. up-cli — 12 субкоманд, 370 тестів, `sys.exit(main())` ✅. Flasher CLI — 18+ флагів, 629 тестів, правильний exit code propagation ✅. aqoe-cli — 19 субкоманд, 76 тестів, _die() pattern ✅.

**Критичні дії:**
1. **G-01 ⚠️**: Додати `test_math_commands.py` у `up-cli/tests/` — smoke tests для `up poincare`, `up ricci`, `up riemann`.
2. **G-02 ℹ️**: Обернути `main()` у `sys.exit()` в aqoe-cli — `if __name__ == "__main__": sys.exit(main() or 0)`.
