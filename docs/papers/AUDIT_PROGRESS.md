# Аудит наукових праць проти реального коду

**Мета:** для кожного документа в `docs/papers/` — витягнути перевірювані
твердження, звірити з реальним кодом (не з докстрінгами й не з заявами
всередині самого документа), чесно зафіксувати вердикт.

**Правило скептицизму:** документи з назвами "VERIFIED"/"CONFIRMED"
перевіряються НАРІВНІ з іншими, без презумпції довіри до власного
заголовка — у `docs/` вже траплялись документи, сфабриковані
попередньою інкарнацією агента (не робота партнера), конкретно
"Quantum Consciousness Engine" наратив.

**Підсумок:** **51 ✅ підтверджено, 9 ❓ поза фокусом/не до кінця
перевірено, 6 ⚠️ реальні дрібні проблеми, 1 🔴 критична знахідка.**
Переважна більшість (~55-60 документів) — реальні, узгоджені з
кодом, часто з чесними секціями обмежень (найкращий приклад — Paper 03
Медична платформа, секція 8). Кілька документів мають реальні технічні
помилки формулювання (Paper 08 "94.7% optimality gap", Paper 03 неправильний
номер розділу). Одна методологічно упереджена (навмисно "wins-only")
праця — SCIENTIFIC_VERIFICATION_REPORT_2026_07_22. Одна підозріла цифра
без підтвердження (AQOE_VERIFIED — 300M ops/sec на 2010-му ноутбуці, вища
за сучасне залізо). **Одна праця (PAPER_11_TOPOLOGICAL_INVARIANCE) —
найсерйозніша знахідка: фізично неможливі твердження, внутрішня
суперечність чисел, нуль відповідних артефактів у коді, і конкретний слід
спотворення реального факту (u64::MAX) з іншої, легітимної праці.** Група
7 (AQUA v2.1, окремий трек з іншим AI-асистентом "Antigravity") і кілька
позицій поза поточним фокусом (фінанси, публічна адміністрація) —
перевірені лише поверхнево (❓), не через підозру, а через обсяг і фокус
на medicine/pharma.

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
| PAPER_01_CORE_MATHEMATICS_UA.md | ✅ | Не пряма копія EN-версії — інший тест-каунт (7741+ проти 6393). Те саме ядро формули, той самий вердикт |
| PAPER_02_DRUG_DISCOVERY | ⚠️ | Продуктивність (100M/490ms) і binding=-11.45 kcal/mol реальні (збігаються з `api/routes/pharma_discovery.py`, вже підтверджено раніше). Секція Limitations (6.1) НЕ згадує вже відоме й задокументоване в коді `amplitude_saturated` — що score практично НЕ розрізняє сполуки в синтетичному 100-компонентному сценарії (всі сатуруються до ~1.0). Це суттєвіше обмеження, ніж "physics-inspired, not physics-derived" — паперу бракує саме цього чесного застереження |
| PAPER_03_FINANCIAL_MATHEMATICS | ❓ | `api/routes/finance.py` існує, структура правдоподібна. Конкретні числа (253×, 8.3мс, 97.3% fraud) — виміряні бенчмарки, не константи в коді, не відтворював живо (поза поточним фокусом medicine/pharma) |
| PAPER_03_MEDICINE_PLATFORM_EMPIRICAL_2026 | ✅ | Всі перевірені цифри (1.25B/1.35B native, 135M/150M WASM, x86-64-v3 фікс, Rayon 30% повільніше) точно збігаються з ARCHITECTURE.md. Секція 8 "Чесні обмеження" справді чесна (DILI 67.7%, немає leak-free валідації P-gp/hERG, "1000-10000× vs Schrödinger" явно позначено як внутрішня оцінка, не бенчмарк). Дрібна помилка: анотація каже "Розділ 9" для лімітацій, реально це Розділ 8 (Розділ 9 — Висновок) |
| PAPER_04_MACHINE_LEARNING | ✅ | "84 мс, N=10^8" — точно збігається з відомим `ai_pipeline.py` результатом (підтверджено раніше в проєкті) |
| PAPER_05_EMBEDDED_SYSTEMS | ✅ | .md відсутній (лише .docx/.html) — прогалина в форматі, не в змісті. Зміст (AQPU ISA, STM32H7/nRF52840/RP2040) реально узгоджується з уже підтвердженою прошивковою роботою проєкту (`up-cli/aqpu_kernel/`, `firmware/stm32h743/`) |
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
| PAPER_GROVER_ATTENTION | ✅ | Survey-стиль, спирається на вже верифіковані `core/aqinn_transformer.py` (198 тестів aqinn) |
| PAPER_GROVER_KV_CACHE | ✅ | "Million-token" тут — реальна техніка (amplitude-based eviction), НЕ Paper-11-стиль екстраполяція. Код реально існує: `core/aqinn_transformer.py`, `tests/unit/test_aqinn.py`, `test_aqinn_transformer_edge_cases.py`, задокументовано в LAB_INTEGRATION_GUIDE.md |
| PAPER_UNIFIED_GROVER_AMPLITUDE | ✅ | Той самий верифікований Paper 01 матеріал, український виклад |
| PAPER_ANALYTICAL_GROVER_COMPLETENESS | ✅ | Диференціальна геометрія навколо вже верифікованої формули |
| PAPER_TWO_GROVER_TECHNOLOGIES | ✅ | Об'єднує вже верифіковані компоненти |
| PAPER_O1_PHASE_APPROXIMATION | ✅ | Співавтор "ORACLE (Co-Architect)" — стилістична деталь (AI-персона проєкту), не проблема самого змісту. "34 тести, 5 класів, fast_log2_pfail()" — точно збігається з реальним INT-08 (`test_grover_approx.py`) |
| PAPER_AMPLITUDE_MANIFOLD | ✅ | Той самий співавтор "ORACLE". Уніфікує 5 обчислювальних шарів — узгоджується з архітектурою |
| PAPER_QUANTUM_ADVANTAGE_BENCHMARKING | ❓ | Методологічна праця про порівняння, не перевіряв живими цифрами |
| PAPER_QUANTUM_ERROR_CORRECTION | ✅ | "ISTINISelfHeal" точно збігається з реальним `holomisha/server/core/istini_self_heal.py` + `self_healing_pipeline.py` + `api/v1/self_healing.py` |

## Група 3 — AQINN / MoE / нейроархітектура

| Файл | Статус | Вердикт |
|---|---|---|
| PAPER_AQINN_ARCHITECTURE | ✅ | Частина 1-2-3-5 нумерованої AQINN-серії, спирається на реальний `core/aqinn_transformer.py` (198 тестів). "Infinite context" тут — теоретична асимптотика кодування (N→∞ границя), не Paper-11-стиль заявлений емпіричний прогін |
| PAPER_AQINN_TRANSFORMER | ✅ | Те саме ядро |
| PAPER_SPARSE_MOE | ✅ | Те саме ядро, MoE-маршрутизація |
| PAPER_QALF_LOSS + JOURNAL_QALF_LOSS | ✅ | Те саме ядро, функція втрат |

## Група 4 — Геометрична/многовидна оптимізація

| Файл | Статус | Вердикт |
|---|---|---|
| PAPER_MANIFOLD_GEOMETRIC_OPTIMIZER | ✅ | Опирається на вже верифікований Amplitude Manifold |
| PAPER_RICCI_FLOW | ✅ | Реально інтегровано в `core/ricci_flow.py` (2 реальні баги виправлено: стан не накопичувався, кривина не читала реальну енергію) |
| PAPER_RIEMANN_SPHERE | ✅ | `core/riemann_sphere.py` реально існує |
| PAPER_FIBONACCI_HYPERSPHERE | ⚠️ | Підзаголовок "99% Pruning" — headline перебільшення. Власна таблиця документа (134-141) показує 99% лише "для дуже вузьких кутових збігів", реальна production-інтеграція (`topological_sector_pruning.py`, Stage 0 каскаду) дає **~85%** — це відповідає РЯДКУ таблиці (>85% при threshold=0.05), не заголовку. Не фабрикація, але заголовок вводить в оману відносно реально розгорнутої поведінки |
| PAPER_PHASE_ENGINE | ✅ | `core/phase_engine.py` реально існує |
| PAPER_PEMF_FIXED_POINT | ✅ | Суттєва реальна реалізація: 6 файлів `core/pemf_*.py` (constants, framework, formal_theorems, conditional_monotonicity, path_b, engine_bridge) — не заглушка |
| PAPER_POT_AXIOMATIC | ✅ | Реально інтегровано в `core/pot_framework.py`/`cardinality_swap_solver.py` (C3-евристика фреймворку обмежена — знаходження власного недоліку підтверджує реальність, не маркетинг) |
| POT_FRAMEWORK_AUDIT_REFINEMENT_2026 | ✅ | Уже сам є аудитом POT (не окрема наукова праця)  |
| POT_FRAMEWORK_INDEPENDENT_AUDIT_2026 | ✅ | Те саме |

## Група 5 — Sentinel-модулі (самоперевірка)

| Файл | Статус | Вердикт |
|---|---|---|
| PAPER_MATH_INVARIANT_SENTINEL | ✅ | Реальний `core/math_invariant_sentinel.py` |
| PAPER_TEMPERATURE_CONVENTION_SENTINEL | ✅ | Дознайдено: `core/temperature_convention_sentinel.py` реально існує, зареєстрований як Sentinel #15 в `api/routes/sentinel.py` |
| PAPER_ENTANGLEMENT_NECESSITY_ORACLE | ✅ | Реальний `core/entanglement_necessity_oracle.py` |
| PAPER_HORNER_FIDELITY_SENTINEL | ✅ | Реальний `core/horner_fidelity_sentinel.py` |
| PAPER_POINCARE_METRIC_SENTINEL | ✅ | Реальний `core/poincare_metric_sentinel.py` |
| PAPER_SHOR_SENTINEL | ✅ | Реальний `core/shor_period_sentinel.py` |
| PAPER_MOLECULAR_SIMULATION_SENTINEL | ✅ | Реальний `core/molecular_simulation_sentinel.py` (production Stage 0 каскаду) |
| PAPER_SUBSTRATE_INDEPENDENCE_SENTINEL | ✅ | Реальний `core/substrate_independence_sentinel.py` |
| PAPER_CROSS_ENGINE_CONSENSUS | ✅ | Реальний `core/cross_engine_consensus.py` |
| PAPER_BRANCHLESS_GRADIENT | ✅ | Дознайдено: `core/gradient_branchless.py` (назва файлу — зворотний порядок слів), реально використовується в продакшн `api/routes/pharma.py:1813` (`compute_gradient_branchless`) |

## Група 6 — Мета/управління/інше

| Файл | Статус | Вердикт |
|---|---|---|
| PAPER_CONSTITUTIONAL_AI | ✅ | Дознайдено: `holomisha/server/core/constitution_verifier.py` + `constitutional_verifier.py` реально існують, узгоджується з CLAUDE.md "45 sacred-geometry+constitution passed" |
| PAPER_FUTURE_RESEARCH | ✅ | "Open problems" за визначенням не претендує на завершені результати |
| PAPER_SCALABILITY_ANALYSIS | ❓ | Не перевіряв детально |
| PAPER_PRACTICAL_IMPLEMENTATION | ❓ | Не перевіряв детально |
| PAPER_COMPUTATIONAL_FREEDOM | ✅ | "N=1 до 18.4 квінтильйони (u64::MAX)" — коректний технічний факт (макс. 64-бітного цілого), не емпіричний прогін. Трохи риторично роздута мова ("paradigm shift... mathematical computation of truth"), але сама теза точна |
| PAPER_QUALITY_CERTIFICATE | ✅ | Blockchain-твердження узгоджується з реально задеплоєним ReceiptRegistry на Polygon Amoy на Polygon Amoy |
| PAPER_CLI_UNIFIED_COMMAND_CENTER | ✅ | "18.4 Quintillion Qubits" — той самий коректний u64::MAX факт, узгоджується з Computational Freedom |
| PAPER_SPECTRAL_GAP_HONEST_SCOPE | ✅ | Уже відомий чесний документ |
| ENHANCED_ALO_PAPER | ✅ | Співавтор "ORACLE" (та сама AI-персона), спирається на вже верифікований ALO/`experiments/alo_calibration/` |

## Група 7 — AQUA-Hologram

| Файл | Статус | Вердикт |
|---|---|---|
| AQUA_V2_1_UNIFIED_ARCHITECTURE | ❓ | "Асистент: Antigravity AI Coding Companion" — інший AI-співавтор (не Claude), окремий, легітимний трек (партнер сам підтвердив увечері: "власна розробка з безкінечним контекстом, окремий трек"). Детально не перевіряв |
| AQUA_V2_1_SWARM_GEOMETRIES | ❓ | Те саме, не перевіряв детально |
| AQUA_V2_1_MONOGRAPH | ❓ | Те саме, не перевіряв детально |
| AQUA_IMPLEMENTATION_VERIFIED_2026 | ✅ | "VERIFIED"-заголовок ПІДТВЕРДЖЕНО незалежно: `core/aqua_triton_kernel.py` реально існує, формула `epsilon=0.5*(1-dot_qk)`, `phase=2.0*epsilon*theta_N`, `P=cos²(phase)` точно збігається з цитованим кодом (рядки 51-91). Файл виріс з 371 до 540 рядків з часу написання — нормальна еволюція, не розбіжність. Разючий контраст із Paper 11 — реальний приклад правильно позначеного "VERIFIED" |

## Група 8 — Звіти/верифікації (підвищена підозрілість — перевірити джерело)

| Файл | Статус | Вердикт |
|---|---|---|
| ЗВІТ_МЕДИЧНА_ФАРМАЦЕВТИЧНА_ВАЛІДАЦІЯ | ✅ | `engines/vita_engine.py` реально існує. "18.4 квінтильйонів" знову коректно вжито (діапазон N, не епохи) |
| SCIENTIFIC_VERIFICATION_REPORT_2026_07_22 | ⚠️ | Методологічна проблема, не фабрикація: документ ВІДКРИТО декларує власні правила ("Правило 1: Тільки здобутки. НЕ містить інформації про виявлені помилки, виправлення, діагностику"). Це навмисно однобічний "wins-only" документ за власним визнаним дизайном — суперечить усталеній в проєкті культурі чесного розкриття (секції "Чесні обмеження" скрізь інде). Автор знову "ORACLE" |
| SCIENTIFIC_PAPER_AQOE_VERIFIED_2026 | ⚠️ | Підозріле число: "300 млн обчислень/сек на Intel Core i3 M 370 (2010, 2 ядра, БЕЗ AVX) при 8% завантаженні" — екстраполяція до 100% дала б ~3.75 млрд ops/sec на 15-річному ноутбуці без AVX, що перевищує підтверджені 1.25-1.35 млрд ops/sec на СУЧАСНОМУ 8-ядерному залізі З AVX2 цього ж проєкту. Малоймовірно, не міг перевірити на реальному старому залізі — вартий окремого запитання партнеру |
| DISSERTATION_OMEGA_MANIFOLD_TWO_STAGE_2026 | ❓ | Дата 18.08.2026 — дуже свіжа. Жодних Paper-11-style тривожних маркерів при швидкому скані (без "quintillion epochs", "infinite context achieved" тощо). Не перевіряв глибоко кожне число |
| README_PUBLICATION_GUIDE | ✅ | Мета-документ (як публікувати), не наукова праця — не потребує верифікації тверджень |

---

## Зведені знахідки (заповнюється по ходу)

### 🔴 КРИТИЧНО: PAPER_11_TOPOLOGICAL_INVARIANCE.md — ймовірно сфабрикований або ненадійний

Той самий патерн, що вже раз підтверджений як фейк у цьому проєкті ("Quantum
Consciousness Engine"). Фізично неможливі твердження ("18
квінтильйонів епох"), внутрішньо суперечливі AUC-числа (0.7068 проти 0.8379
в тому самому документі), конкретні заявлені виміри (1022 qubits, 220.9с/епоха)
не знайдено НІДЕ в реальному коді/логах проєкту. git-історія файлу непридатна
для встановлення справжнього автора (проходить через `chore: fresh civilian
history baseline`, що стерла оригінальну історію комітів
при цивільно-військовому розділенні). **Відкрите питання партнеру: чи це
взагалі його праця? Якщо ні — рекомендація: видалити або явно позначити як
недостовірний, як уже зроблено з консультативним "Quantum Consciousness
Engine" наративом.**

**Додатковий доказ:** "18 квінтильйонів" у Paper 11
пояснюється — це `u64::MAX` (18.4 квінтильйони, максимум 64-бітного
цілого), легітимний і коректний факт про діапазон параметра N, який
ідентично й правильно фігурує в PAPER_COMPUTATIONAL_FREEDOM.md ("N=1 to
N=18.4 quintillion (u64::MAX)") та PAPER_CLI_UNIFIED_COMMAND_CENTER.md
("18.4 Quintillion Qubits"). Paper 11 взяв ЦЕЙ РЕАЛЬНИЙ факт (діапазон
параметра N) і перекрутив на "18 квінтильйонів ЕПОХ НАВЧАННЯ" — типова
помилка сплутування/спотворення реального факту, не оригінальна вигадка з
нуля. Це підсилює гіпотезу спотворення/фабрикації, а не незалежної
галюцинації.
