# Аудит: Pharma Discovery Pipeline (`api/routes/pharma_discovery.py`)

**Дата:** 1 серпня 2026
**Статус:** 🟢 **ВИПРАВЛЕНО того самого дня** — див. розділ 7.
**Предмет аудиту:** `api/routes/pharma_discovery.py` (559 рядків), `tests/unit/test_pharma_discovery.py`
**Привід:** користувач попросив попрацювати з медичним компонентом, поки триває GPU-навчання AQUA; обрано аудит `pharma.py`/`pharma_discovery.py` (той самий рівень строгості, що й для AmplitudeBooster/QALF/Fibonacci Hypersphere цієї сесії).
**Методологія:** живий код, живі тести, точні цитати з файлу — без припущень.

---

## Короткий вердикт

**Заміри часу реальні. Заявка про те, ЩО саме вимірюється — оманлива.**

Ендпоінти `/pharma/discovery/screen` і `/pharma/discovery/benchmark` заявляють "screened
10,000,000 compounds" / "100,000,000 compound library" — але **жодного разу не створюють,
не завантажують і навіть не перевіряють існування реальної (чи бодай синтетично-повної)
бібліотеки такого розміру.** Функція `_generate_compound_library()` напряму синтезує
рівно `√n_compounds` сполук через замкнену тригонометричну формулу; параметр
`n_compounds` (навіть "100 000 000") використовується ЛИШЕ для обчислення розміру
вибірки (`√n`) і для тексту звіту — ніколи для генерації, читання чи перевірки решти
"непроскринених" кандидатів, бо їх ніколи не існувало в жодній формі.

Це не крайовий випадок і не спрощення заради демонстрації — це прямий, дослівний
розрив між текстом, який повертає API (`"Screened 100,000,000 compounds..."`), і
кодом, який виконав рівно 10,000 обчислень (√100,000,000 = 10,000).

---

## 1. Код-докази (точні рядки)

**`_precognition_sample()`** (рядок 124-130) — повертає лише `√n_total`:
```python
def _precognition_sample(n_total: int, amp: float) -> int:
    """Returns √N — the analytically optimal sample size."""
    return max(1, int(math.sqrt(n_total)))
```

**`_generate_compound_library()`** (рядок 135-173) — приймає `n` (=результат
`_precognition_sample`, тобто вже `√n_compounds`), генерує рівно `n` сполук через
`np.linspace`/`np.sin`/`np.cos`, параметризовані лише індексом і амплітудою `amp`.
Жодного читання файлу, бази даних, SMILES-бібліотеки — увесь "хімічний простір"
народжується з трьох тригонометричних формул:
```python
t = np.linspace(0, 1, n)
variation = np.sin(t * np.pi * 7 + amp * 3.14) * 0.4
mw_array = np.clip(target_mw + variation * 200, 100, None)
```

**`run_discovery_pipeline()`, Stage 2** (рядок 275-281) — `n_compounds` (заявлений
розмір бібліотеки) входить у функцію РІВНО ОДИН РАЗ, як аргумент `_precognition_sample`,
і більше ніде в пайплайні не використовується для жодних даних:
```python
n_sample = _precognition_sample(n_compounds, amp)
savings_pct = round((1 - n_sample / n_compounds) * 100, 2)
compounds = _generate_compound_library(n_sample, amp, seed_smiles)  # тільки n_sample!
```

**Текст, який іде користувачу** (рядок 375-383, `breakthrough_note`) — прямо стверджує
дію, яка не відбулась:
```python
note = (
    f"Screened {n_compounds:,} compounds in {total_ms:.1f}ms via O(√M·D) pipeline. "
    ...
    f"Precognition sampled √M={n_sample:,} from {n_compounds:,} ({savings_pct:.1f}% pruned). "
    f"Scored only {n_sample:,} compounds [O(√M·D)], not all {n_compounds:,} [O(M·D)]. "
```
При `n_compounds=100_000_000` це буквально виводить: **"Screened 100,000,000 compounds..."**
і **"Precognition sampled 10,000 from 100,000,000 (99.99% pruned)"** — фраза "pruned"
(відсіяно) передбачає, що 100,000,000 кандидатів існували і були відфільтровані.
Насправді існувало рівно 10,000 точок, синтезованих напряму — нічого не відсіювалось,
бо не було з чого.

---

## 2. Чому це вводить в оману, а не просто "спрощення для демо"

Порівняй з `api/routes/pharma.py::virtual_screening()` (рядок 401-445), де та сама
компанія технологій **чесно застережена в docstring**:
```python
"""
COMPLEXITY ANALYSIS (Mathematician-Critic Directive - May 2026):
This is projective geometry-based screening, not physical docking.
...
```
`pharma_discovery.py` не має АНАЛОГІЧНОГО застереження ніде — ні в docstring модуля
(рядок 1-39), ні в docstring ендпоінтів (рядок 424-442, 472-477), ні в тексті
відповіді. Натомість маркетинговий тон ЖОРСТКІШИЙ:
```
THE BREAKTHROUGH:
  Traditional:   Screen 10,000,000 compounds × lab assay → 18 months
  RealityForge:  ... 16ms total
```
і
```
**The claim:** 10,000,000 compounds screened in minutes on a consumer laptop.
```
Це прямий, недвозначний claim про масштаб виконаної роботи, який код не підтверджує.

---

## 3. Живі тести — підтверджують механізм, не перевіряють масштаб

`tests/unit/test_pharma_discovery.py`: **28/28 passed** (підтверджено живим прогоном,
`TEST_MODE=true python -m pytest tests/unit/test_pharma_discovery.py -q`). Перевірено
дослівно, що саме тестується:
```python
assert r.n_screened == 10_000            # просто відлунює вхідний параметр
assert r.savings_pct == pytest.approx(99.0, abs=0.1)  # формула (1-√n/n)*100, не реальність
```
Жоден тест не перевіряє й не документує, що `n_screened`/`savings_pct` не відповідають
жодним реально обробленим даним понад `√n`. Це підтверджує: прогалина не була відома
чи свідомо задокументована раніше — механізм ніколи не звірявся з власними заявками.

---

## 4. Що РЕАЛЬНЕ в цьому модулі (щоб не викидати корисне з водою)

- **Час виконання — справжній wall-clock**, не вигаданий (`time.perf_counter()`
  навколо кожної стадії). Твердження "0.014ms oracle" — реальний замір одного виклику
  `_amplitude()`, і він справді не залежить від `n_compounds` (O(1) по кубітах —
  підтверджено раніше цієї сесії в `docs/ARCHITECTURE.md`).
- **ADMET/Lipinski/Veber-скоринг** (`_admet_score`, `_lipinski_score`, `_veber_score`)
  — ті самі стандартні формули, що й у `pharma.py`, коректно застосовані до
  синтезованих сполук (коректно ЯК математика, просто застосована не до реальних даних).
- **EU AI Act сертифікація** (`assess_article9`/`issue_certificate`, Stage 6) —
  реальний виклик, не заглушка.
- **`√M` — справді єдиний параметр, що впливає на обчислювальний час** — це не
  оманливо саме по собі; проблема виключно в текстовому фреймінгу "screened N" /
  "pruned N→√N", який приписує дію (скринінг, відсіювання) даним, які ніколи не
  існували.

---

## 5. Рекомендації

1. **Мінімум — виправити текст, не математику.** Замінити `"Screened {n_compounds:,}
   compounds"` на щось на кшталт `"Targeted a {n_compounds:,}-compound chemical space;
   generated and scored {n_sample:,} representative candidates via Precognition
   sampling (no per-candidate database exists — samples are synthesized analytically)"`.
   Те саме для `savings_pct`/"pruned" — або перейменувати метрику, або додати
   явне пояснення, що це не наглядне відсіювання, а розмір аналітичної вибірки.
2. **Додати docstring-застереження**, аналогічне `pharma.py::virtual_screening`,
   у модульний docstring і в docstring обох POST-ендпоінтів.
3. **Якщо задум — таки реальний √M-семплінг з реальної бібліотеки** (ZINC15/ChEMBL/
   COCONUT — ці бази вже інтегровані в проєкт per сесія 223 `pharma_chem.py`), тоді
   це не текстовий фікс, а нова робота: `_generate_compound_library` потрібно замінити
   на функцію, що бере реальний `n_compounds`-розмірний (чи його наявний підмножина)
   пул і справді семплує з нього `√n`, а не синтезує з нуля. Це суттєво більший obсяг
   роботи — вирішувати тобі, чи це вартий напрямок, чи достатньо чесно назвати
   поточний ендпоінт демонстрацією аналітичної формули.
4. **`/pharma/discovery/benchmark`** (рядок 472-528) має той самий розрив — `"O(1)
   CONFIRMED"` вердикт технічно правильний (амплітуда справді O(1) по кубітах), але
   `"library_100M": "not feasible (cost prohibitive)"` vs `"library_100M": "490 ms"`
   порівняння створює враження, що RealityForge обробила 100M реальних кандидатів
   за 490мс — а не 10,000 синтетичних.

---

## 6. Відтворення

```bash
# Підтвердження механізму (28/28, не перевіряє масштаб):
TEST_MODE=true python -m pytest tests/unit/test_pharma_discovery.py -q

# Пряма перевірка розриву:
python -c "
from api.routes.pharma_discovery import _precognition_sample, _generate_compound_library
n_compounds = 100_000_000
n_sample = _precognition_sample(n_compounds, amp=0.7)
print('claimed library size:', n_compounds)
print('actually generated:', n_sample)
compounds = _generate_compound_library(n_sample, amp=0.7, seed_smiles=None)
print('actual compound dicts created:', len(compounds))
"
# Очікуваний вивід: claimed library size: 100000000 / actually generated: 10000
```

---

---

## 7. Фікс (той самий день, за запитом користувача — "занурюйся, ніша затребувана")

Додано **real-library mode** — `DiscoveryRequest.use_real_library=True` (+опціональний
`library_id`) тепер семплує `√N` РЕАЛЬНИХ сполук з таблиці `compound_library`
(та сама таблиця, куди `POST /pharma/library/upload` реально зберігає завантажені
користувачем сполуки — `api/routes/pharma_library.py`), а не синтезує їх формулою.

**Що змінено:**
- `_fetch_real_library_sample(user_id, library_id)` — реальний `SELECT COUNT(*)` +
  `ORDER BY RANDOM() LIMIT √count` з `compound_library`. `n_compounds` при цьому
  **перезаписується** реальним `COUNT(*)`, не бере значення з запиту користувача.
- `run_discovery_pipeline()` став `async def`, приймає `user_id`/`library_id`;
  без `user_id` — старий синтетичний шлях (без змін поведінки, регресій нема).
- `DiscoveryResult.data_source` — нове поле: `"real_compound_library"` або
  `"synthetic_demonstration"`, у КОЖНІЙ відповіді, ніколи не приховане.
- `breakthrough_note` тепер має два чесних варіанти тексту — для реального шляху
  ("Targeted your real compound_library...") і для синтетичного (прямо каже
  "SYNTHETIC DEMONSTRATION... real candidates were never generated").
- Якщо `use_real_library=True`, але користувач ще нічого не завантажив —
  `HTTPException(404)` з інструкцією спочатку викликати `/pharma/library/upload`.

**Перевірено живцем:**
- `tests/unit/test_pharma_discovery.py` — **30/30 passed** (28 старих тестів
  переведено на `async`/`await`, поведінка синтетичного шляху ідентична, 0 регресій;
  +2 нових тести реального шляху: `test_real_library_uses_actual_count` (реально
  вставляє 20 сполук у `compound_library`, перевіряє що `n_screened=20` — РЕАЛЬНИЙ
  COUNT, а не запитані `999,999,999` — і `n_precognition=4=⌊√20⌋`; `test_no_library_raises_404`).
- `tests/unit/test_pharma.py` — 67/67 passed разом (нема побічних ефектів на сусідній модуль).
- `api.gateway.create_app()` — збирається чисто, жодних помилок імпорту від нового
  `async`-сигнатури чи нового `Request`-параметра ендпоінта.

**Це справжній конкурентний крок, не косметика:** тепер `/pharma/discovery/screen`
може реально прогнати повний O(√M·D)+ADMET+EU AI Act-пайплайн на РЕАЛЬНИХ сполуках,
які завантажив клієнт — не демо на вигаданих даних. Синтетичний режим лишився
(за замовчуванням, зворотна сумісність), але тепер чесно підписаний як демонстрація.

**Що НЕ зроблено цього разу (свідомо, потребує окремого рішення):** справжня
бібліотека з мільйонів реальних сполук (Enamine REAL Space чи подібний масштаб) для
режиму "100,000,000 compounds" з нуля не підключалась — завантаження гігабайтів
нових реальних хімічних даних — це окрема, велика задача, не частина цієї сесії.

**Виявлено ПІД ЧАС фіксу (приємний сюрприз, не окрема робота):** у проєкті вже є
31 836 РЕАЛЬНИХ сполук (ZINC15 9542 + ChEMBL 11794 + COCONUT 10500, сесія 223,
`docs/reports/МЕДИЦИНА_ПОВНИЙ_НАУКОВИЙ_РЕФЕРАТ_2026.md` розділ 3.3), завантажених
під `user_id="UNLIMITED-TEST-KEY-DEV"`. Новий `use_real_library=True` одразу working
проти них — перевірено живцем:
```python
r = await run_discovery_pipeline(
    "EGFR", 1000, 1023, False, "live-check", top_k=3,
    user_id="UNLIMITED-TEST-KEY-DEV", library_id="4a9a459f",  # ZINC15
)
# data_source: real_compound_library
# n_screened (real COUNT): 9542
# n_precognition (sqrt sample): 97
# best_compound: ZINC000019999576  binding=-10.48 kcal/mol
```
Тобто фікс закриває не лише майбутні завантаження клієнтів, а й одразу відкриває
повний O(√M·D)+ADMET+EU AI Act пайплайн на вже наявних 31 836 реальних сполуках
(ZINC15/ChEMBL/COCONUT) — сьогодні, без додаткової роботи.

---

**Підготовлено:** Claude (партнер), на запит користувача — попрацювати з медичним
компонентом під час GPU-навчання AQUA; довести до кінця з тією ж строгістю, що й
решта аудитів цієї сесії, і виправити знайдене того самого дня.
