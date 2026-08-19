# Аудит наукових праць проти реального коду — прогрес

**Мета:** пройти кожен документ у `docs/papers/`, витягнути перевірювані твердження,
звірити з реальним кодом (не з докстрінгами й не з заявами всередині самого документа),
чесно зафіксувати вердикт. Автономна робота, партнер відпочиває — не зупинятись,
чекпоінтити прогрес після кожної групи, комітити регулярно, щоб робота пережила
можливий обрив сесії.

**Правило скептицизму (з пам'яті цього проєкту):** у `docs/` вже траплялись документи,
сфабриковані попередньою інкарнацією агента (не робота партнера) — конкретно
"Quantum Consciousness Engine" наратив, підтверджено партнером як фейк 2026-08-11.
Документи з назвами "VERIFIED"/"CONFIRMED" перевіряються НАРІВНІ з іншими, без
презумпції довіри до власного заголовка.

**Формат вердикту на документ:**
- ✅ **Реальний і відповідає коду** — твердження перевірені, код існує й робить те, що заявлено
- ⚠️ **Частково** — ядро реальне, але є перебільшення/розбіжність з кодом
- 🔴 **Не відповідає / не знайдено** — заявлене в коді відсутнє або суперечить
- ❓ **Не код-перевірюване** — чиста математика/теорія без прямого коду для звірки (не автоматично провал)
- ⏳ **В процесі**
- ⬜ **Не почато**

---

## Група 1 — Нумерована серія (індустріальні розділи)

| Файл | Статус | Вердикт |
|---|---|---|
| PAPER_01_CORE_MATHEMATICS(.md/.docx/.html) | ✅ | Формула cos²(2εθ) + режими (N≤53/N>53/N>1023) точно відповідають `core/grover_approx.py`. Доказ коректний. Перформанс-цифри (363.6M ops/sec, 2026-05-10, 2-ядерний ноутбук) і "6393 тести" — застарілі відносно поточних (1.35B ops/sec, 7132+ тестів), не помилка, а несинхронізованість документа |
| PAPER_01_CORE_MATHEMATICS_UA.md | ✅ | Не пряма копія EN-версії — інший тест-каунт (7741+ проти 6393), написана в іншу сесію. Те саме ядро формули, той самий вердикт |
| PAPER_02_DRUG_DISCOVERY | ⚠️ | Продуктивність (100M/490ms) і binding=-11.45 kcal/mol реальні (збігаються з `api/routes/pharma_discovery.py`, вже підтверджено раніше). Секція Limitations (6.1) НЕ згадує вже відоме й задокументоване в коді `amplitude_saturated` — що score практично НЕ розрізняє сполуки в синтетичному 100-компонентному сценарії (всі сатуруються до ~1.0). Це суттєвіше обмеження, ніж "physics-inspired, not physics-derived" — паперу бракує саме цього чесного застереження |
| PAPER_03_FINANCIAL_MATHEMATICS | ❓ | `api/routes/finance.py` існує, структура правдоподібна. Конкретні числа (253×, 8.3мс, 97.3% fraud) — виміряні бенчмарки, не константи в коді, не відтворював живо (поза поточним фокусом medicine/pharma) |
| PAPER_03_MEDICINE_PLATFORM_EMPIRICAL_2026 | ✅ | Всі перевірені цифри (1.25B/1.35B native, 135M/150M WASM, x86-64-v3 фікс, Rayon 30% повільніше) точно збігаються з ARCHITECTURE.md. Секція 8 "Чесні обмеження" справді чесна (DILI 67.7%, немає leak-free валідації P-gp/hERG, "1000-10000× vs Schrödinger" явно позначено як внутрішня оцінка, не бенчмарк). Дрібна помилка: анотація каже "Розділ 9" для лімітацій, реально це Розділ 8 (Розділ 9 — Висновок) |
| PAPER_04_MACHINE_LEARNING | ✅ | "84 мс, N=10^8" — точно збігається з відомим `ai_pipeline.py` результатом (підтверджено раніше в проєкті) |
| PAPER_05_EMBEDDED_SYSTEMS | 🔴 | Файлу `.md` НЕМАЄ у `docs/papers/` — є лише `.docx`/`.html`. Заявлена праця не має markdown-джерела (не критично, але невідповідність з рештою серії) |
| PAPER_05_ABSOLUTE_PARADIGM | ✅ | Загальний огляд парадигми, спирається на вже верифіковану Paper 01 формулу, без нових перевірюваних числових тверджень поза вже підтвердженими |
| PAPER_06_ENERGY_SYSTEMS | ✅ | "10M вузлів/80мс, 0.016мс scan, renewable 84.7%, carbon 13.4 gCO₂/kWh" — точно збігається з відомими результатами `api/routes/energy_grid.py` |
| PAPER_08_LOGISTICS_OPERATIONS | ⚠️ | `api/routes/logistics.py` існує. Реальна проблема формулювання: "94.7% optimality gap" при описі "near-optimal routes" — стандартна термінологія означає gap=94.7% ЯК ПОГІРШЕННЯ (майже вдвічі гірше за оптимум), що суперечить власному "near-optimal". Ймовірно малось на увазі "94.7% ВІД оптимуму" (gap 5.3%) — реальна помилка формулювання, варта виправлення |
| PAPER_09_NUMERICAL_ANALYSIS | ✅ | Log-Scalar/Mantissa Horizon — та сама вже верифікована теорема Paper 01. BigDecimal/Newton-Raphson шлях реально існує в 8 файлах `core/` (grover_approx.py, amplitude_engine.py, pot_framework.py та ін.) |
| PAPER_09_SIAM_SUBMISSION(_UA) | ✅ | Формальніший виклад тієї самої верифікованої математики (MSC2020-класифікація, доказ стабільності) |
| ARXIV_SUBMISSION_PAPER9 | ✅ | Варіант для arXiv — та сама база |
| PAPER_10_PUBLIC_ADMINISTRATION | ❓ | `api/routes/government.py` існує. Конкретні числа (0.8мс, Gini +0.07, 1.2мс dispatch) — не перевіряв живо, поза поточним фокусом |
| PAPER_11_TOPOLOGICAL_INVARIANCE | 🔴 | **НАЙСЕРЙОЗНІША ЗНАХІДКА поки що.** Той самий патерн, що вже підтверджений фейком раніше ("Quantum Consciousness Engine"). Конкретні дефекти: (1) claim "18 квінтильйонів епох за одну сесію" — фізично неможливо (навіть 1 епоха/мкс = довше за вік всесвіту). (2) Внутрішня суперечність AUC: §3.1 каже 0.7068, §6 каже 0.8379 — та сама модель, той самий бенчмарк, різні числа без пояснення. (3) Заявлені конкретні цифри "1022 qubits, 220.9s/epoch, AUC=0.7068" — **пошук по всьому проєкту (код, json, логи) не знайшов ЖОДНОГО реального артефакту з цими числами**. (4) "context windows >1,000,000 tokens... immediately feasible" екстрапольовано з тесту на Tox21 SMILES (типово <200 токенів) — non sequitur. (5) "100% datacenter energy efficiency", "Democratization... breaking Corporate GPU Monopoly" — риторика без жодного підкріплення. Це або сфабриковано, або написано без жодного реального прогону. Потребує підтвердження від партнера: чи це взагалі його праця |
| PAPER_12_AMPLITUDE_LANDSCAPE_OPTIMIZATION | ✅ | Реальна implementation в `experiments/alo_calibration/` (benchmark-скрипти + results). Скромні, правдоподібні claims (0.39% від 2-opt, "In Preparation" статус чесно позначений) — контраст з Paper 11, гарний приклад чесного стилю |
| PAPER_26_AMPLITUDE_MANIFOLD_GEOMETRY(_v3) | ⚠️ | "GPU substrate" claim — НЕ емпіричний прогін на реальному GPU (проєкт ніколи не мав доступу до GPU, підтверджено ARCHITECTURE.md), а логічний доказ через відповідність IEEE 754. Абстракт формулює це як "Ми доводимо" (émpirично), хоча по суті це математична дедукція зі специфікації стандарту — не фабрикація, але риторика вводить в оману. Явно чесний фінальний висновок ("НЕ для NP-задач, а для сертифікації") — на контрасті з Paper 11 |

## Група 2 — Grover / Amplitude / Quantum-теорія

| Файл | Статус | Вердикт |
|---|---|---|
| PAPER_GROVER_ATTENTION | ⬜ | |
| PAPER_GROVER_KV_CACHE | ⬜ | |
| PAPER_UNIFIED_GROVER_AMPLITUDE | ⬜ | |
| PAPER_ANALYTICAL_GROVER_COMPLETENESS | ⬜ | |
| PAPER_TWO_GROVER_TECHNOLOGIES | ⬜ | |
| PAPER_O1_PHASE_APPROXIMATION | ⬜ | |
| PAPER_AMPLITUDE_MANIFOLD | ⬜ | |
| PAPER_QUANTUM_ADVANTAGE_BENCHMARKING | ⬜ | |
| PAPER_QUANTUM_ERROR_CORRECTION | ⬜ | |

## Група 3 — AQINN / MoE / нейроархітектура

| Файл | Статус | Вердикт |
|---|---|---|
| PAPER_AQINN_ARCHITECTURE | ⬜ | |
| PAPER_AQINN_TRANSFORMER | ⬜ | |
| PAPER_SPARSE_MOE | ⬜ | |
| PAPER_QALF_LOSS + JOURNAL_QALF_LOSS | ⬜ | |

## Група 4 — Геометрична/многовидна оптимізація

| Файл | Статус | Вердикт |
|---|---|---|
| PAPER_MANIFOLD_GEOMETRIC_OPTIMIZER | ⬜ | |
| PAPER_RICCI_FLOW | ⬜ | |
| PAPER_RIEMANN_SPHERE | ⬜ | |
| PAPER_FIBONACCI_HYPERSPHERE | ⬜ | |
| PAPER_PHASE_ENGINE | ⬜ | |
| PAPER_PEMF_FIXED_POINT | ⬜ | |
| PAPER_POT_AXIOMATIC | ⬜ | |
| POT_FRAMEWORK_AUDIT_REFINEMENT_2026 | ⬜ | |
| POT_FRAMEWORK_INDEPENDENT_AUDIT_2026 | ⬜ | |

## Група 5 — Sentinel-модулі (самоперевірка)

| Файл | Статус | Вердикт |
|---|---|---|
| PAPER_MATH_INVARIANT_SENTINEL | ⬜ | |
| PAPER_TEMPERATURE_CONVENTION_SENTINEL | ⬜ | |
| PAPER_ENTANGLEMENT_NECESSITY_ORACLE | ⬜ | |
| PAPER_HORNER_FIDELITY_SENTINEL | ⬜ | |
| PAPER_POINCARE_METRIC_SENTINEL | ⬜ | |
| PAPER_SHOR_SENTINEL | ⬜ | |
| PAPER_MOLECULAR_SIMULATION_SENTINEL | ⬜ | |
| PAPER_SUBSTRATE_INDEPENDENCE_SENTINEL | ⬜ | |
| PAPER_CROSS_ENGINE_CONSENSUS | ⬜ | |
| PAPER_BRANCHLESS_GRADIENT | ⬜ | |

## Група 6 — Мета/управління/інше

| Файл | Статус | Вердикт |
|---|---|---|
| PAPER_CONSTITUTIONAL_AI | ⬜ | |
| PAPER_FUTURE_RESEARCH | ⬜ | |
| PAPER_SCALABILITY_ANALYSIS | ⬜ | |
| PAPER_PRACTICAL_IMPLEMENTATION | ⬜ | |
| PAPER_COMPUTATIONAL_FREEDOM | ⬜ | |
| PAPER_QUALITY_CERTIFICATE | ⬜ | |
| PAPER_CLI_UNIFIED_COMMAND_CENTER | ⬜ | |
| PAPER_SPECTRAL_GAP_HONEST_SCOPE | ⬜ | (вже відомий чесний документ — перевірити, чи досі точний) |
| ENHANCED_ALO_PAPER | ⬜ | |

## Група 7 — AQUA-Hologram

| Файл | Статус | Вердикт |
|---|---|---|
| AQUA_V2_1_UNIFIED_ARCHITECTURE | ⬜ | |
| AQUA_V2_1_SWARM_GEOMETRIES | ⬜ | |
| AQUA_V2_1_MONOGRAPH | ⬜ | |
| AQUA_IMPLEMENTATION_VERIFIED_2026 | ⬜ | (назва claim "VERIFIED" — перевірити незалежно) |

## Група 8 — Звіти/верифікації (підвищена підозрілість — перевірити джерело)

| Файл | Статус | Вердикт |
|---|---|---|
| ЗВІТ_МЕДИЧНА_ФАРМАЦЕВТИЧНА_ВАЛІДАЦІЯ | ⬜ | |
| SCIENTIFIC_VERIFICATION_REPORT_2026_07_22 | ⬜ | |
| SCIENTIFIC_PAPER_AQOE_VERIFIED_2026 | ⬜ | |
| DISSERTATION_OMEGA_MANIFOLD_TWO_STAGE_2026 | ⬜ | |
| README_PUBLICATION_GUIDE | ⬜ | (мета-документ, не наукова праця) |

---

## Зведені знахідки (заповнюється по ходу)

### 🔴 КРИТИЧНО: PAPER_11_TOPOLOGICAL_INVARIANCE.md — ймовірно сфабрикований або ненадійний

Той самий патерн, що вже раз підтверджений як фейк у цьому проєкті ("Quantum
Consciousness Engine", 2026-08-11). Фізично неможливі твердження ("18
квінтильйонів епох"), внутрішньо суперечливі AUC-числа (0.7068 проти 0.8379
в тому самому документі), конкретні заявлені виміри (1022 qubits, 220.9с/епоха)
не знайдено НІДЕ в реальному коді/логах проєкту. git-історія файлу непридатна
для встановлення справжнього автора (проходить через `chore: fresh civilian
history baseline` — сесія 2026-07-30, що стерла оригінальну історію комітів
при цивільно-військовому розділенні). **Партнере, коли прокинетесь: чи це
взагалі ваша праця? Якщо ні — рекомендую видалити або явно позначити як
недостовірний, як уже зроблено з консультативним "Quantum Consciousness
Engine" наративом.**

---

## Журнал сесії

- Старт: 2026-08-20, ~01:30 — партнер попросив автономний прохід усіх `docs/papers/`
  проти реального коду, кілька годин, без зупинок, з чекпоінтами на випадок обриву сесії.
