# BRAVE1 FIELD TEST PROTOCOL — AQPU Edge Node v1.0
## TRL 6 → TRL 7: Програмна верифікація → Апаратна верифікація

**Статус:** ОФІЦІЙНИЙ робочий документ  
**Мета:** Покроковий план тестування AQPU Edge Node на реальному обладнанні  
**Автор:** Міронов Михайло Вікторович  
**Дата:** 14 червня 2026  
**Версія:** 1.0  

---

## 1. ЩО МИ ДОВОДИМО: TRL 6 → TRL 7

### 1.1 Поточний стан TRL 6 (підтверджено)

| Критерій | Факт |
|----------|------|
| Програмна реалізація | Python + Rust, 7 845+ тестів, 0 failed |
| HTTP Gateway | 38/38 маршрутів, 419 мс, PRODUCTION-READY |
| BRAVE1 Demo | 8/8 сценаріїв, 86.1 мс, на Python ноутбуці |
| PUF | Програмна симуляція (SHA-256 від текстового seed) |
| Середовище | 2-ядерний ноутбук @ 2.4 GHz, Python 3.11 |

**TRL 6 НЕ означає:** апаратний AQPU-чіп, фізичний SPI Ring, реальна FHSS антена, фізичний PUF.

### 1.2 Що потрібно для TRL 7

> "Technology demonstrated in a relevant environment."  
> — NASA TRL Definition (використовується BRAVE1)

| Критерій TRL 7 | Що потрібно зробити |
|----------------|---------------------|
| Реальний мікроконтролер | STM32H743 або nRF52840, запущений фізично |
| Реальний час виконання | Виміряний осцилографом або таймером чіпа |
| SRAM PUF | Читання реального SRAM при cold boot (не текстовий seed) |
| SPI зв'язок | Фізичний SPI між двома реальними вузлами |
| Реальне середовище | Тест проводиться не в Python, а на STM32/nRF firmware |

---

## 2. ОБЛАДНАННЯ (Bill of Materials)

### 2.1 Фаза 1 — Одиночний вузол (мінімум для початку)

| # | Компонент | Модель | Ціна (орієнтовна) | Де купити |
|---|-----------|--------|-------------------|-----------|
| 1 | Evaluation board | **STM32H743ZI Nucleo-H743ZI2** | $50 | Mouser, DigiKey, ST.com |
| 2 | Кабель USB-A → Micro-B | Стандартний | $3 | Будь-який магазин |
| 3 | Комп'ютер з USB | Будь-який ноутбук | — | є |
| 4 | STM32CubeIDE | Безкоштовно | $0 | st.com/stm32cubeide |
| 5 | Логічний аналізатор | Saleae Logic clone (Aliexpress) | $15–30 | Aliexpress |

**Бюджет Фази 1:** ~$70–80

### 2.2 Фаза 2 — Два вузли, SPI Ring

| # | Компонент | Модель | Ціна | Примітка |
|---|-----------|--------|------|----------|
| 6 | nRF52840 Dev Kit | **Nordic PCA10056** | $50 | Nordic Semiconductor |
| 7 | nRF52840 Dev Kit (другий) | Nordic PCA10056 | $50 | для A↔B синхронізації |
| 8 | З'єднувальні проводи | Dupont 20 см, 10 шт | $2 | SPI MOSI/MISO/SCK/CS |

**Бюджет Фази 2:** +$102 (загалом ~$180)

### 2.3 Фаза 3 — Повний C-UAS + GPS-Nav вузол

| # | Компонент | Модель | Ціна | Примітка |
|---|-----------|--------|------|----------|
| 9 | IMU модуль | **MPU-6050 breakout** | $5 | AZ-Delivery або аналог |
| 10 | FPV дрон (ціль) | Happymodel Mobula6 або будь-який 65mm | $30–50 | AliExpress |
| 11 | Мікрофон | Аналоговий MEMS (до $1) | $1 | AliExpress |
| 12 | Смартфон або Wi-Fi роутер | Для тесту false-positive | — | є |

**Бюджет Фази 3:** +$36–56 (загалом ~$220–240)

### 2.4 Альтернатива без нових витрат (мінімальний TRL 7)

Якщо немає бюджету на нові плати — почати з **Фази 1 лише на STM32H743 Nucleo**, яка вже є або коштує $50. Це достатньо для першого TRL 7 claim (одиночний вузол, виміряний час).

---

## 3. ПІДГОТОВКА СЕРЕДОВИЩА

### 3.1 Встановлення інструментів (одноразово)

```bash
# 1. STM32CubeIDE — офіційне безкоштовне IDE від ST
# Завантажити з: https://www.st.com/en/development-tools/stm32cubeide.html
# Встановити на Windows 10

# 2. Перевірити підключення плати
# Підключити Nucleo-H743ZI2 по USB
# Windows: Device Manager → STMicroelectronics STLink → порт з'явився
# Зелений LED на платі = живлення є

# 3. Arm GNU Toolchain (входить в STM32CubeIDE)
# Перевірити: Help → About STM32CubeIDE → версія arm-none-eabi-gcc
```

### 3.2 Структура firmware проекту (що потрібно написати)

Мінімальний firmware для Фази 1 — **~200 рядків C**:

```c
// main.c — AQPU Edge Node Firmware v1.0
// Компілюється STM32CubeIDE під STM32H743ZI

#include "stm32h7xx_hal.h"
#include <math.h>
#include <stdint.h>
#include <string.h>

// ── AQPU core (P = cos²(2εθ)) ────────────────────────────────────────────────
static float aqpu_p(uint32_t n) {
    if (n == 0) return 0.0f;
    if (n > 100) return 1.0f;
    float theta = asinf(powf(2.0f, -(float)n / 2.0f));
    float k_raw = (float)M_PI / (4.0f * theta) - 0.5f;
    int k = (int)roundf(k_raw);
    float eps = (float)k - k_raw;
    float val = cosf(2.0f * eps * theta);
    return val * val;
}

// ── φ-FHSS hop (Weyl sequence) ────────────────────────────────────────────────
#define PHI 1.6180339887f
static float phi_hop(uint32_t seed_frac, uint32_t hop_index,
                     float base_mhz, float bw_mhz) {
    float sf = (float)(seed_frac & 0xFFFFFFFF) / (float)0x100000000ULL;
    float frac = fmodf((float)hop_index * PHI + sf, 1.0f);
    return base_mhz + frac * bw_mhz;
}

// ── Вимірювання часу через DWT cycle counter ──────────────────────────────────
// DWT (Data Watchpoint and Trace) — вбудований лічильник циклів Cortex-M7
// Роздільна здатність: 1 / 480 МГц ≈ 2.08 нс
static void dwt_init(void) {
    CoreDebug->DEMCR |= CoreDebug_DEMCR_TRCENA_Msk;
    DWT->CYCCNT = 0;
    DWT->CTRL |= DWT_CTRL_CYCCNTENA_Msk;
}
static inline uint32_t dwt_cycles(void) { return DWT->CYCCNT; }
static inline float cycles_to_us(uint32_t cycles) {
    return (float)cycles / 480.0f;  // 480 MHz
}
```

### 3.3 SRAM PUF читання (реальний фізичний PUF)

```c
// Читання SRAM PUF при cold boot — КЛЮЧОВИЙ тест для TRL 7
// УВАГА: треба читати ДО ініціалізації HAL (HAL_Init затирає SRAM!)
// Помістити у самий початок startup_stm32h743xx.s або Reset_Handler

// У Reset_Handler, ПЕРЕД call до __main:
// 1. Скопіювати перші 256 байт SRAM (адреса 0x20000000) у буфер
// 2. HAL_Init() — після цього SRAM може бути очищено
// 3. Використати збережені 256 байт як PUF entropy

// Реалізація (у startup файлі або у main перед HAL_Init):
#define SRAM_PUF_OFFSET 0x20000000UL
#define PUF_BYTES 64  // перші 64 байти SRAM = 512 біт entropy

static uint8_t puf_raw[PUF_BYTES];  // зберегти до HAL_Init

// У Reset_Handler (assembly):
// LDR R0, =SRAM_PUF_OFFSET
// LDR R1, =puf_raw
// MOV R2, #PUF_BYTES
// copy_loop: LDRB R3, [R0], #1; STRB R3, [R1], #1; SUBS R2, R2, #1; BNE copy_loop

// Потім SHA-256 від puf_raw → 32-байтний ключ
// Це і є реальний SRAM PUF
```

**Важливо:** SRAM PUF читати при **cold boot** (повне знеживлення чіпа). Warm reset НЕ дає реальний PUF — SRAM зберігає попередній стан.

---

## 4. ФАЗА 1 — ОДИНОЧНИЙ STM32H743 (Bench Test)

**Мета:** Довести, що 4 базові AQPU операції виконуються на реальному чіпі з вимірюваним часом.

**Обладнання:** STM32H743ZI Nucleo + USB кабель + ПК з STM32CubeIDE

### 4.1 Тест IFF — Ідентифікація Свій/Чужий

**Що тестуємо:** P = cos²(2εθ) для N=32 кубіт + PUF-seed прив'язка

**Процедура:**
```c
// Тест 1.1: IFF Timing Measurement
void test_iff_timing(void) {
    uint32_t t0, t1;
    float results[100];
    
    // 100 вимірювань для усереднення
    for (int i = 0; i < 100; i++) {
        t0 = dwt_cycles();
        float p = aqpu_p(32);           // AQPU amplitude
        // + HMAC-SHA256 від PUF (використати STM32 HASH peripheral)
        t1 = dwt_cycles();
        results[i] = cycles_to_us(t1 - t0);
    }
    
    // Вивід через UART (115200 baud):
    // "IFF: mean=XXX.X us, min=XX.X us, max=XXX.X us"
    float mean = 0;
    for (int i = 0; i < 100; i++) mean += results[i];
    printf("IFF: mean=%.1f us, target<1000 us\r\n", mean / 100);
}
```

**Критерій PASS:**
- Середній час IFF **< 1 000 мкс** (= 1 мс)
- Максимальний час **< 2 000 мкс**
- 100/100 обчислень дають результат в [0.0, 1.0]

**Очікуваний результат на STM32H743:**
- AQPU_P(32): ~125 нс (60 FPU ops @ 480 МГц)
- SHA-256 HASH peripheral (256 байт): ~5–10 мкс
- HMAC overhead: ~10–20 мкс
- Загалом: **~30–50 мкс** (в 8–14 разів швидше Python 0.41 мс)

**Порівняння з Python BRAVE1 Demo:** 0.41 мс → очікується < 0.05 мс

---

### 4.2 Тест FHSS — Частотний Стрибок

**Що тестуємо:** Генерація 64 φ-Weyl хопів + вимірювання інтервалу

**Процедура:**
```c
void test_fhss_timing(void) {
    uint32_t t0, t1;
    float hops[64];
    uint32_t seed_frac = 0x7F3A2B1C;  // фіксований seed для повторюваності
    
    t0 = dwt_cycles();
    for (int i = 0; i < 64; i++) {
        hops[i] = phi_hop(seed_frac, i, 136.0f, 30.0f);
    }
    t1 = dwt_cycles();
    
    float total_us = cycles_to_us(t1 - t0);
    float per_hop_ns = total_us * 1000.0f / 64.0f;
    
    printf("FHSS 64 hops: total=%.2f us, per_hop=%.1f ns\r\n",
           total_us, per_hop_ns);
    printf("EW reaction: 1000000 ns, advantage: %.0fx\r\n",
           1000000.0f / per_hop_ns);
}
```

**Критерій PASS:**
- 64 хопи за **< 1 000 мкс** (= 1 мс)
- Кожен хоп **< 100 мкс**
- Всі 64 значення в діапазоні [136.0, 166.0] МГц
- Унікальність: > 50% різних значень (φ-Weyl guarantee)

**Очікуваний результат на STM32H743:**
- 1 φ-hop: VMUL + VADD + VMOD ≈ 4 FPU ops @ 480 МГц = **~8 нс/хоп**
- 64 хопи: **~0.53 мкс** (в 7 700 разів швидше від EW реакції 1 000 мкс)

**Порівняння з Python BRAVE1 Demo:** 4.08 мс / 64 = 63.75 мкс/хоп → очікується **~0.008 мкс/хоп**

---

### 4.3 Тест BDA — Бойова Оцінка Збитків

**Що тестуємо:** AQPU scan 16 секторів (16 × P=cos²(2εθ))

**Процедура:**
```c
void test_bda_timing(void) {
    uint32_t t0, t1;
    float sector_scores[16];
    uint32_t n_values[16] = {8,12,16,20,24,28,32,36,40,44,48,52,56,60,62,64};
    
    t0 = dwt_cycles();
    for (int i = 0; i < 16; i++) {
        sector_scores[i] = aqpu_p(n_values[i]);
    }
    t1 = dwt_cycles();
    
    float total_us = cycles_to_us(t1 - t0);
    printf("BDA 16 sectors: %.2f us\r\n", total_us);
}
```

**Критерій PASS:**
- 16 секторів за **< 1 000 мкс**
- Всі значення в [0.0, 1.0]

**Очікуваний результат:** 16 × 125 нс = **~2 мкс**

---

### 4.4 Тест ECM — Аналіз Радіоелектронної Протидії

**Що тестуємо:** AQPU classify сигналу + jam resistance ratio

**Процедура:**
```c
void test_ecm_timing(void) {
    uint32_t t0, t1;
    
    t0 = dwt_cycles();
    float p_signal = aqpu_p(48);
    float hop_interval_ns = 7800.0f / fmaxf(0.1f, p_signal);
    float ew_reaction_ns = 1000000.0f;
    float advantage = ew_reaction_ns / hop_interval_ns;
    t1 = dwt_cycles();
    
    float total_us = cycles_to_us(t1 - t0);
    printf("ECM: %.2f us, advantage=%.1fx\r\n", total_us, advantage);
}
```

**Критерій PASS:**
- ECM classify за **< 1 000 мкс**
- Advantage_x > 100

---

### 4.5 SRAM PUF Стабільність (Золотий тест)

**Найважливіший тест Фази 1.** Доводить, що PUF фізично реальний.

**Процедура:**
```
1. Прошити firmware, що читає перші 64 байти SRAM при boot
2. Вивести SHA-256(SRAM[0:64]) через UART як hex string
3. ПОВНІСТЮ знеживити плату (вийняти USB)
4. Підключити знову, записати новий SHA-256
5. Повторити 10 разів
6. Порівняти всі 10 значень
```

**Критерій PASS:**
- Hamming distance між першим і кожним наступним boot: **< 10%** (стабільний PUF)
- Не всі байти нулі (не ініціалізовано HAL до зчитування)
- Не всі байти однакові (є ентропія)

**Критерій FAIL:**
- Всі 10 boot дають однакові байти (HAL ініціалізував до нас — треба виправити startup)
- Hamming distance > 30% (нестабільний PUF — потрібен ECC код)

**Примітка:** STM32H743 SRAM1 (0x20000000) типово має 10–15% нестабільних бітів між boot-ами. Це нормально — ECC corrects them. Стабільні ~85% бітів = ключ.

---

### 4.6 Підсумок Фази 1 — Таблиця Результатів

| Тест | Ціль | Очікується | Виміряно | Pass/Fail |
|------|------|-----------|----------|-----------|
| IFF (100 runs) | < 1 мс | ~50 мкс | ___ мкс | ___ |
| FHSS 64 hops | < 1 мс | ~0.53 мкс | ___ мкс | ___ |
| BDA 16 sectors | < 1 мс | ~2 мкс | ___ мкс | ___ |
| ECM classify | < 1 мс | ~0.5 мкс | ___ мкс | ___ |
| SRAM PUF stability (10 boots) | Hamming < 10% | ~5–8% | ___% | ___ |

**Фаза 1 PASS** = всі 5 тестів пройдені.

---

## 5. ФАЗА 2 — ДВА ВУЗЛИ, SPI RING (Синхронізація)

**Мета:** Довести FHSS синхронізацію між двома фізично розділеними пристроями.

**Обладнання:** 2 × nRF52840 Dev Kit + SPI дроти (4 проводи) + 2 × USB кабелі

### 5.1 Схема підключення SPI Ring (2 вузли)

```
nRF52840 #A          nRF52840 #B
P0.29 (MOSI) ──────── P0.28 (MISO)
P0.28 (MISO) ──────── P0.29 (MOSI)
P0.31 (SCK)  ──────── P0.31 (SCK)
P0.30 (CS)   ──────── P0.30 (CS)
GND          ──────── GND
(НЕ з'єднувати VCC — кожен живиться від свого USB)
```

**SPI параметри:** CPOL=0, CPHA=0, 1 МГц, MSB first, 8-bit frame

### 5.2 Тест синхронізації φ-FHSS

**Що тестуємо:** Обидва вузли незалежно генерують однакову послідовність частот.

**Процедура:**
```
1. Прошити A і B однаковою firmware з однаковим PUF-seed (для тесту — хардкоджений)
2. A і B починають генерувати φ-FHSS послідовність ОДНОЧАСНО (синхронний старт по GPIO)
3. Кожен вузол:
   a) Генерує hop[i] = phi_hop(seed, counter, 136.0, 30.0)
   b) Відправляє hop[i] через SPI (4 байти float)
   c) Отримує hop[i] від іншого вузла
   d) Порівнює: |hop_self - hop_received| < 0.001
4. Після 64 хопів вивести через UART: "Sync: 64/64 matched"
```

**Критерій PASS:**
- 64/64 хопів співпадають (sync_ratio = 1.0)
- Час 1 SPI транзакції (4 байти @ 1 МГц): < 32 мкс

### 5.3 Тест Window Recovery (Пропущений Хоп)

**Найважливіший тест Фази 2.**

**Процедура:**
```
1. A і B стартують синхронно (counter=0)
2. Після 10 успішних хопів: B штучно ПРОПУСКАЄ 2 хопи
   (B.counter += 2 без відправки, щоб симулювати втрату пакету)
3. A продовжує на counter=12, B думає що він на counter=10
4. B запускає window_sync_check (±3 window):
   - Генерує hop(seed, 10+δ) для δ ∈ {-3,-2,-1,0,1,2,3}
   - Порівнює з hop(seed, 12) від A
   - Знаходить δ=+2 → B.counter += 2 → re-synced
5. Продовжують ще 10 хопів, перевіряють 10/10 match
```

**Критерій PASS:**
- Window recovery після 2 пропущених хопів: SUCCESS
- Window FAIL після 8 пропущених хопів (> window=3): DESYNC_ALERT — ВАЖЛИВО перевірити обидва

### 5.4 Підсумок Фази 2

| Тест | Ціль | Виміряно | Pass/Fail |
|------|------|----------|-----------|
| FHSS sync 64/64 | 100% match | ___/64 | ___ |
| SPI latency per hop | < 100 мкс | ___ мкс | ___ |
| Window recovery (2 missed) | SUCCESS | ___ | ___ |
| Window FAIL (8 missed) | DESYNC | ___ | ___ |
| Both nodes independent | No wire needed post-provision | ___ | ___ |

**Фаза 2 PASS** = всі 5 тестів пройдені.

---

## 6. ФАЗА 3 — 16-ВУЗЛОВИЙ C-UAS + GPS-DENIED NAV

**Мета:** Довести повний бойовий сценарій на реальному обладнанні.

**Обладнання:** 1 × STM32H743 (hub) + 2–4 × nRF52840 (nodes) + MPU-6050 + FPV дрон

> **Примітка:** Повноцінні 16 вузлів для демонстрації BRAVE1. Початковий тест можна провести з 4 вузлами + 12 симульованими (через UART).

### 6.1 Тест C-UAS — Виявлення FPV Дрона

**Обладнання:** nRF52840 + MEMS мікрофон + аналоговий компаратор

**Процедура:**
```
1. Встановити nRF52840 вузол з мікрофоном на відстані 3 м від дрона
2. Запустити дрон (4 мотори @ 8 000–15 000 RPM)
3. nRF52840 зчитує ADC (акустичний сигнал), обчислює RMS амплітуду
4. Перетворює в intensity_db: db = 20*log10(rms / ref)
5. AQPU: P = _threat_score(intensity_db) → classification
6. Вивести: "FPV_DRONE: P=0.95, action=ENGAGE" через UART
```

**Критерій PASS:**
- Дрон в 3 м: classification == "FPV_DRONE" або "MILITARY_UAV" (P > 0.60)
- Тиша: classification == "BIRD_OR_NOISE" (P < 0.20)
- Час classify: < 1 мс на nRF52840

### 6.2 Тест Wi-Fi False Positive Filter

**Обладнання:** Смартфон як точка доступу (2.4 ГГц) + RF модуль

**Процедура:**
```
1. Включити hotspot на смартфоні (2.4 ГГц, активний трафік)
2. RF модуль (nRF52840 @ 2.4 ГГц BLE scan) детектує присутність
3. Зафіксувати burst_duration_ms: nRF52840 вимірює тривалість пакетів
   (Wi-Fi beacon: ~1–5 мс burst кожні 100 мс)
4. Передати до AQPU: rf_detected=True, rf_freq_mhz=2400, rf_burst_duration_ms=5.0
5. Перевірити: RF boost НЕ застосовується (classification тільки від акустики)
6. Запустити FPV дрон (реальна FHSS рація > 100 мс burst)
7. Перевірити: RF boost застосовується, classification підвищується
```

**Критерій PASS:**
- Wi-Fi (burst < 10 мс): amplitude_p == acoustic_only_p (без RF boost)
- FPV (burst > 100 мс): amplitude_p > acoustic_only_p (RF boost застосовано)

### 6.3 Тест GPS-Denied Navigation

**Обладнання:** nRF52840 + MPU-6050 (I²C @ 400 кГц)

**Процедура:**
```
1. Встановити MPU-6050 на руку або ногу
2. Підключити MPU-6050 до nRF52840 (I²C: SDA=P0.26, SCL=P0.27)
3. Прошити firmware з _apply_lpf() та AQPU IMU confidence weighting
4. Пройти 20 кроків по прямій (крок = 0.75 м, відстань = 15 м)
5. Виміряти реальну кінцеву позицію (рулетка)
6. Порівняти з AQPU-estimated позицією
```

**Критерій PASS:**
- AQPU dead reckoning: помилка < 0.5 м/крок (< 5× від теоретичних 0.25 м)
- Некоректований (без LPF+AQPU): помилка > 1.0 м/крок (доводимо перевагу)
- LPF знижує estimated noise: smoothed_accel_mag < raw_accel_mag на 20%+

### 6.4 Тест IMU LPF — Фільтрація Вібрації Моторів

**Обладнання:** Електродриль або вібраційний двигун + MPU-6050

**Процедура:**
```
1. Прикріпити MPU-6050 до ручки дриля (7 000–15 000 RPM)
2. Запустити дриль — вібрація ~117–250 Гц
3. nRF52840 читає 100 зразків @ 100 Гц (1 секунда)
4. Порівняти RMS до і після _apply_lpf():
   - raw_rms = sqrt(mean(ax² + ay² + az²))  — до LPF
   - lpf_rms = sqrt(mean(sx² + sy² + sz²))  — після LPF
5. Вивести: "LPF reduction: XX%"
```

**Критерій PASS:**
- LPF reduction > 20% (вібрація зменшена принаймні на 1/5)
- AQPU confidence на вібруючому MPU > AQPU confidence без LPF

### 6.5 Підсумок Фази 3

| Тест | Ціль | Виміряно | Pass/Fail |
|------|------|----------|-----------|
| FPV drone detected @ 3m | P > 0.60 | P=___ | ___ |
| Wi-Fi no false positive | RF boost=0 | ___ | ___ |
| FPV RF boost | RF boost>0 | ___ | ___ |
| GPS-nav error/step | < 0.5 м | ___ м | ___ |
| IMU LPF reduction | > 20% | ___% | ___ |

**Фаза 3 PASS** = всі 5 тестів пройдені.

---

## 7. ВИМІРЮВАЛЬНІ ІНСТРУМЕНТИ

### 7.1 Вимірювання часу на чіпі (безкоштовно)

```c
// DWT Cycle Counter — вбудований в Cortex-M4/M7
// Точність: 1 / f_core (2.08 нс @ STM32H743, 15.6 нс @ nRF52840)
// НЕ потрібен осцилограф для часових вимірювань!

uint32_t t0 = DWT->CYCCNT;
// ... операція ...
uint32_t t1 = DWT->CYCCNT;
uint32_t cycles = t1 - t0;
float us = (float)cycles / CORE_MHZ;  // 480 для STM32H743, 64 для nRF52840
```

### 7.2 Виведення результатів (UART)

```c
// STM32H743: USART3 → ST-LINK → USB Virtual COM Port
// Швидкість: 115 200 baud
// На ПК: TeraTerm, PuTTY або Serial Monitor

// Приклад виводу:
// === AQPU Field Test Phase 1 ===
// IFF: 100 runs, mean=42.3 us, min=41.1 us, max=44.8 us [PASS]
// FHSS 64hops: 0.53 us total, 8.3 ns/hop [PASS]
// BDA 16sectors: 2.1 us [PASS]
// ECM: 0.5 us, advantage=120485x [PASS]
// PUF stability: 10/10 boots, hamming=6.2% [PASS]
// === PHASE 1: ALL PASS ===
```

### 7.3 Логічний аналізатор (опціонально, $15–30)

Для візуалізації SPI Ring у Фазі 2:
- Підключити канали до MOSI/MISO/SCK/CS
- Saleae Logic або PulseView (безкоштовний з $15 clone)
- Підтвердити SPI timing, frame format, timing між хопами

---

## 8. КРИТЕРІЇ TRL 7

### 8.1 Мінімальний TRL 7 (Фаза 1 + SRAM PUF)

Для заявлення TRL 7 в BRAVE1 Фаза 2 достатньо:

| Критерій | Вимога |
|----------|--------|
| Реальний мікроконтролер | STM32H743 або nRF52840 фізично запущений |
| Вимірювальний час | AQPU P(N) < 1 мс на чіпі (DWT виміряно) |
| SRAM PUF | 10 cold boot, Hamming < 10%, не тривіальний |
| Відтворюваність | 100/100 runs без помилок |
| Документація | CSV з виміряними циклами + UART лог |

### 8.2 Повний TRL 7 (Фаза 1 + 2 + 3)

| Критерій | Вимога |
|----------|--------|
| Всі вище | ✓ |
| SPI Ring sync | 64/64 matched між двома фізичними пристроями |
| Window recovery | 2 пропущені хопи відновлені (±3 window) |
| FPV detection | Реальний дрон виявлений @ 3 м |
| GPS-nav | 20-крокова ходьба < 0.5 м/крок помилка |

### 8.3 Що писати в BRAVE1 звіті після тестів

```markdown
**TRL 7 досягнуто:** [ДАТА]

Апаратне середовище:
- STM32H743ZI Nucleo-H743ZI2 (Cortex-M7 @ 480 МГц)
- nRF52840 Dev Kit (Cortex-M4F @ 64 МГц) × 2
- MPU-6050 IMU (I²C @ 400 кГц)

Виміряні результати (DWT Cycle Counter):
- IFF: XX.X мкс (ціль < 1 000 мкс) ✅
- FHSS 64 hops: X.XX мкс (ціль < 1 000 мкс) ✅
- BDA 16 sectors: X.X мкс ✅
- ECM: X.X мкс ✅
- SRAM PUF Hamming: X.X% (< 10%) ✅

Висновок: Система підтверджена на реальному обладнанні.
Перевищення Python BRAVE1 Demo: IFF XX× швидше, FHSS XX× швидше.
```

---

## 9. ЧАСОВА ШКАЛА ТА ВАРТІСТЬ

### 9.1 Фаза 1 (мінімум, для першого TRL 7 claim)

| Крок | Час | Що потрібно |
|------|-----|-------------|
| Замовити STM32H743 Nucleo | 3–7 днів | $50 + доставка |
| Встановити STM32CubeIDE | 2 години | Безкоштовно |
| Написати firmware (200 рядків C) | 1–2 дні | — |
| Запустити Фазу 1 тести | 1 день | — |
| Записати результати в таблицю | 2 години | — |
| **РАЗОМ Фаза 1** | **~1 тиждень** | **$50–80** |

### 9.2 Повний цикл Фаз 1–3

| Фаза | Час | Вартість |
|------|-----|----------|
| Фаза 1 (STM32H743) | 1 тиждень | $70–80 |
| Фаза 2 (2× nRF52840 + SPI) | 1 тиждень | +$102 |
| Фаза 3 (MPU-6050 + FPV) | 2 тижні | +$36–56 |
| **РАЗОМ** | **4 тижні** | **$208–238** |

---

## 10. ФОРМА ЗАПИСУ РЕЗУЛЬТАТІВ (роздрукувати)

```
AQPU FIELD TEST — Phase ___ — Дата: ___________

Апаратура:
  Board: _______________________  Freq: ___ МГц
  Firmware ver: ________________  IDE: _____________

ФАЗА 1 РЕЗУЛЬТАТИ:
  IFF (100 runs):  mean=_____ мкс  min=_____ мкс  max=_____ мкс  [PASS/FAIL]
  FHSS 64 hops:   total=_____ мкс  per_hop=_____ нс             [PASS/FAIL]
  BDA 16 sectors: _____ мкс                                       [PASS/FAIL]
  ECM classify:   _____ мкс  advantage=_____×                     [PASS/FAIL]
  SRAM PUF:       hamming=_____% (10 boots)                       [PASS/FAIL]

ФАЗА 2 РЕЗУЛЬТАТИ:
  FHSS sync:      ___/64 matched                                  [PASS/FAIL]
  SPI latency:    _____ мкс/hop                                   [PASS/FAIL]
  Window +2:      RECOVERED / FAILED                              [PASS/FAIL]
  Window +8:      DESYNC / RECOVERED (має бути DESYNC)           [PASS/FAIL]

ФАЗА 3 РЕЗУЛЬТАТИ:
  FPV detection:  P=_____ cls=_____________                       [PASS/FAIL]
  Wi-Fi filter:   boost applied? YES(FAIL) / NO(PASS)             [PASS/FAIL]
  GPS-nav error:  _____ м/крок                                    [PASS/FAIL]
  LPF reduction:  _____%                                          [PASS/FAIL]

ЗАГАЛЬНИЙ ВИСНОВОК: TRL 7 ДОСЯГНУТО / НЕ ДОСЯГНУТО

Підпис: _______________________  Дата: ___________
```

---

## 11. ВІДОМІ РИЗИКИ ТА ОБХІДНІ ШЛЯХИ

| Ризик | Причина | Обхідний шлях |
|-------|---------|---------------|
| SRAM PUF нестабільний | HAL_Init очищує SRAM до нашого читання | Читати в Reset_Handler до call __main |
| FPU функції недоступні | -mfpu не вказано при компіляції | Додати `-mfpu=fpv5-d16 -mfloat-abi=hard` в CubeIDE |
| DWT не рахує | CoreDebug->DEMCR не встановлено | Додати `CoreDebug->DEMCR |= CoreDebug_DEMCR_TRCENA_Msk` |
| I²C MPU-6050 не відповідає | Pull-up резистори відсутні | Додати 4.7 кОм pull-up на SDA та SCL до 3.3V |
| SPI sync між двома nRF | Різний старт | Використати GPIO trigger: A піднімає P0.13, B чекає |

---

*Документ є офіційним технічним протоколом для BRAVE1 грант-заявки.*  
*Автор: Міронов Михайло Вікторович | 14 червня 2026*
