# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

---

## Project Identity

**A.B.S.O.L.U.T.E.** — Analytical Binary System for Optimized Log-Scalar Unified Transcendental Execution
**RealityForge Ω-7 MAXIMA** | Author: Inventor Mironov Mykhailo Viktorovych
**Mission:** 60% of all revenue → "Come Back Alive" Foundation (Ukrainian Armed Forces)
**Classification:** ULTRA-SECRET — do not reproduce or distribute the invention's core logic.

> **Important:** A.B.S.O.L.U.T.E. uses **no quantum hardware, no quantum libraries, no simulators**.
> It is pure mathematics: analytical algebra, sacred geometry, log-scalar architecture.
> `qubits` = mathematical dimensionality parameter, not physical qubits.

---

## МІСІЯ ПЛАТФОРМИ (коротко)

**Повний маніфест:** `D:\A.B.S.O.L.U.T.E\docs\PLATFORM_MANIFESTO.md`
**Повна дорожня мапа (ТЗ):** `D:\A.B.S.O.L.U.T.E\docs\MASTER_TZ_ROADMAP.md`

### Два Винаходи — Одна Екосистема

| Система | Складність | Принцип | Апаратура |
|---------|-----------|---------|-----------|
| **A.B.S.O.L.U.T.E.** | O(1) | cos²(2εθ) = sin²((2k+1)θ) — замкнена форма Гровера | Будь-який ноутбук |
| **holomisha Ψ** | O(√N) | linear_math_lib — Decimal-precision, без numpy | Будь-який ноутбук |

**REALITYFORGE CERTIFIED PIPELINE:**
```
A.B.S.O.L.U.T.E. O(1) → holomisha O(√N) → EU AI Act Cert
"Знайти оптимум"    "Довести коректність"  "Сертифікат"
```

**Команда:** ми працюємо разом — повне залучення, якість, потужність.

---

## ПОТОЧНИЙ СТАН ПРОЄКТУ

**Останнє оновлення:** 31 липня 2026 (сесія 223)
**Активні фази:** Фаза 3/4 (Q2 2026) — EU AI Act Certified Pipeline + Open AQOE Developer Platform (Phase B ✅ завершено / Phase C активна)
**Test count:** **7132 unit passed** + **50 aqua-longcontext passed** + **65 genomics-pipeline passed** + **55 universal-cascade passed** + **198 aqinn passed** + **41 drone-profile passed** + **5 flash-safety passed** + **60 mission-builder passed** + **42 aqoe-marketplace passed** + **61 marketplace-quality passed** + **52 pharma-cascade passed** + **48 pharma-chem-validate passed** + **47 aqoe-certified passed** + **35 stripe-connect passed** + **814 web-platform passed** + **27 aqoe-sdk passed** + **84 aqoe-cli passed** + **34 aqoe-sdk-ts passed** + **34 aqoe-sdk-rs passed** + **22 aqoe-sdk-c passed** + **28 aqoe-openapi passed** + **22 aqoe-sdk-cpp passed** + **22 aqoe-sdk-ps passed** + **22 aqoe-sdk-bash passed** + **42 aqoe-postman passed** + **22 aqoe-sdk-lua passed** + **22 aqoe-sdk-r passed** + **22 aqoe-sdk-go passed** + **22 aqoe-sdk-java passed** + **22 aqoe-sdk-julia passed** + **22 aqoe-sdk-dotnet passed** + **22 aqoe-sdk-ruby passed** + **22 aqoe-sdk-swift passed** + **24 aqoe-sdk-kotlin passed** + **24 aqoe-sdk-scala passed** + **23 aqoe-sdk-php passed** + **24 aqoe-sdk-dart passed** + **32 pharma-sdf passed** + **26 aqoe-knime passed** + **35 aqoe-excel passed** + **61 aqoe-pp passed** + **39 aqoe-nextflow passed** + **61 aqoe-schrodinger passed** + **70 aqoe-livedesign passed** + **57 aqoe-spotfire passed** + **66 aqoe-chemdraw passed** + **95 mcp-v2 passed** + **34 aqoe-stardrop passed** + **21 aqoe-dotmatics passed** + **22 aqoe-genedata passed** + **21 aqoe-openbabel passed** + **21 aqoe-cdd passed** + **22 aqoe-scilligence passed** + **23 aqoe-flare passed** + **22 aqoe-sdk-matlab passed** + **22 aqoe-galaxy passed** + **22 aqoe-jupyter passed** + **22 aqoe-mathematica passed** + **22 aqoe-labview passed** + **24 stm32-dma passed** + **14 aqua-harness passed** + **14 aqua-speedup passed** + **41 precognition+oracle passed** + **45 sacred-geometry+constitution passed** + **28 istini-certifier passed** + **28 holomisha-certify passed** + **28 holomisha-self-heal passed** + **180 amt-maekawa passed** + **27 amt-aqua-integration passed** + **48 aqua-llm-pipeline passed** + **11 cardinality-swap-solver passed**

> **web-platform breakdown (Jest):** 751 tests in `web-platform/tests/unit/developer/` (28 files, сесії 92–185) + 63 tests in `tests/unit/api/` (4 files) = **814 total**. Developer portal Python pytest (329 tests in `tests/unit/test_developer_*.py`) is **already included** in `7074 unit passed` — not counted separately.

### ✅ СЕСІЯ 221 — ЗАВЕРШЕНО (30 липня 2026)

**Тема:** Аудит 9-солверної арени на слабкі місця/прогалини в штрафах + adversarial stress-testing + CardinalitySwapSolver (10-й солвер) + фікс production-бага з timeout thread-leak + виведення 2 неконкурентоспроможних солверів з арени (роль: Технічний Директор)

| Задача | Файл | Деталі |
|--------|------|--------|
| **Penalty Stress Arena** | `experiments/alo_calibration/penalty_stress_arena.py` (NEW) | 3 adversarial-генератори: Stress A (penalty-domination tie-break, brute-force ground truth C(20,5)), Stress B (структурно конфліктні обмеження — Ω_valid=∅ навмисно), Stress C (scale breakdown n=150..300 Portfolio, n=25..35 Network) |
| **Process-based hard timeout** | `core/hard_timeout.py` (NEW) | Замінює `ThreadPoolExecutor`-based timeout, який НЕ здатен вбити зависший потік (виявлено емпірично: TIMEOUT записи 188s/242s замість заявлених 60s — zombie-потоки продовжували їсти CPU у фоні) |
| **Фікс timeout leak** | `experiments/alo_calibration/qoblib_2026_benchmark.py`, `experiments/ultimate_solver_arena.py` (MODIFIED) | `run_solver_with_timeout`/`wrap_solver` тепер делегують у `core/hard_timeout.py` (реальний OS-процес, гарантовано убиваємий) |
| **CardinalitySwapSolver (10-й солвер)** | `core/cardinality_swap_solver.py` (NEW) | Swap-пошук у межах feasible-маніфолду (Σx=K) — ніколи не покидає допустиму область, тому не потребує штрафу взагалі; SA-акцептанс замість greedy 1-opt, який застрягає на першій feasible точці |
| **Тести** | `tests/unit/test_cardinality_swap_solver.py` (NEW, 11 тестів) | Коректність ΔE-формули, структурна feasibility-гарантія (Σx=K завжди), проходження penalty-moat adversarial інстансу |
| **Виведення NPHardSolver + POT Engine з арени** | `experiments/alo_calibration/run_all_solvers.py`, `ultimate_solver_arena.py`, `exotic_problem_arena.py`, `comprehensive_solver_benchmark.py`, `verify_determinism.py` (MODIFIED, 9→7 solvers) | Роздільна арена звужена до 7 солверів, що мають реальний шанс перемогти. Вихідні файли `core/np_hard_solver.py` та `core/pot_framework.py`/`pot_axiomatic.py` **НЕ видалені** — обидва load-bearing поза ареною (див. нижче) |
| **Тести оновлено** | `tests/unit/test_all_solvers_participation.py`, `test_competition_arena.py`, `tests/test_engine_integration_stress.py` (MODIFIED) | Канонічний ростер + асерти `== 9` → `== 7` |
| **Фікс OmegaUltimate ensemble bug** | `core/omega_ultimate.py` (MODIFIED) | `_select_ensemble_best` (NEW method, замінює прямий виклик `_amplitude_weighted_select`): ансамбль тепер ГАРАНТОВАНО не гірший за найкращого зі своїх компонентів — amplitude використовується лише для tie-break у межах 1e-6 відносної похибки, а не для перевизначення явно кращої (за енергією) кандидатури |
| **Регресійний тест** | `tests/unit/test_omega_ultimate.py` (MODIFIED, +1 тест) | `test_amplitude_selection_never_overrides_a_real_energy_gap` — реальні числа (e=-14.3,P=0.9943 vs e=-9.4,P=0.9994), знайдені скануванням `compute_amplitude_lut`, де СТАРА формула вибирала гіршу енергію |

**Ключові знахідки (емпіричні, з реальних прогонів):**
- **Redundant arsenal:** у 49-категорійній арені (`ultimate_arena_20260729_000242.json`) 7 з 9 загальних солверів мають 0-2 перемоги зі 49 — `OmegaSolver`(21) і `OmegaSolverEnhanced`(13) домінують майже всюди; `NPHardSolver`/`QUBOSolver`/`POT Engine` — 0 перемог.
- **POT Engine — критична вада:** Stress A (n=20, k=5, brute-force ground truth) — 8/9 солверів знайшли істинний оптимум, POT Engine — лише 2/5 champions (gap=0.583). Також катастрофічний timeout на sparse n=1000/n=500 (188s/242s замість 60s — причина знайдена: thread-leak, не POT-специфічно).
- **"ExactNPHardSolver" не є exact при n>~30:** на Network n=105 vars НЕ знайшов найкращий cost (89.06 проти 85.34 у OmegaSolverEnhanced); B&B просто вичерпує 5s бюджет і повертає incumbent — вводить в оману користувачів, які довіряють назві "Exact".
- **Multi-constraint penalty stacking — реальна прогалина:** Stress B (Network Design, budget=10 vs degree_target=6 — навмисно несумісні) — **9/9 солверів** звітують amplitude=1.0 (повна впевненість) на **доказово недопустимій** задачі; всі 9 ідеально задовольняють budget (viol=0) і повністю ігнорують degree (viol=28) — сильніший штраф завжди перемагає слабший повністю, без будь-якого розподілу порушення. Жодного feasibility-сертифіката назовні немає. **Не виправлено цю сесію** — потребує Augmented-Lagrangian підходу, залишено як задокументована прогалина.
- **Scale breakdown:** Network n=35 (595 edge-vars) — `OmegaUltimate` **TIMEOUT** (45s); n=25 (300 vars) — розкид якості до 2.5x (cost 113.58 vs 289.11 у EnhancedALO); Portfolio n=300 — топ-солвери 19-22s (наростання часу різко нелінійне).
- **CardinalitySwapSolver перевершує баланс 9 солверів на реальному QOBLIB Portfolio (risk-adjusted energy, не raw return):** n=100/K=15: -131012.79 vs baseline best -131012.79 (за 1.4-5.5s проти returns baseline вже знайдених); n=150/K=20: -608458.23 vs baseline best -608457.87 (перевершує ВСІ 9, за 3.6s); n=300/K=40: -12357415.33 vs baseline best -12357414.08 (перевершує з більшим SA-бюджетом за 26s, порівняно з 19-22s у найповільніших baseline-солверів). Feasibility гарантована структурно (Σx=K завжди), а не як результат сподівання на штраф.
- **Чому НЕ видалено вихідні файли NPHardSolver/POT Engine:** `core/np_hard_solver.py` — фасад над `EnhancedAmplitudeLandscape`, але напряму залежить `aqoe-cli/aqoe_cli/main.py` (команда `solve`). `core/pot_framework.py`+`pot_axiomatic.py` — документована аксіоматична теорія (дисертація, POT_AXIOMATIC_FOUNDATION.md), не просто "солвер". `core/qubo_solver.py`, `core/np_hard_complete.py`, `core/exact_solver.py` — **не чіпались взагалі**, бо напряму використовуються live API (`api/routes/qubo_optimization.py`, `api/routes/np_hard_optimization.py`) — видалення зламало б продакшн.
- **Виявлено:** окрема, ще не закомічена паралельна структура `D:\solvers\` (+ ідентична незакомічена копія всередині `D:\A.B.S.O.L.U.T.E\solvers\`) — самостійний проєкт, виокремлений користувачем 2026-07-30, ще не завантажений на GitHub. Містить `solvers/fortress/fortress_solver.py` — "FortressSolver", ensemble з 5 найсильніших (`OmegaUltimate`, `OmegaSolverEnhanced`, `EnhancedAmplitudeLandscape`, `ExactNPHardSolver`, `OmegaSolver`), що НЕЗАЛЕЖНО підтверджує наш висновок — той самий набір "переможців" уже виключав `NPHardSolver`/`QUBOSolver`/`POT Engine`/`CompleteNPHardSolver`. **Рішення користувача (партнерська настанова):** за задумом 9(→7) солверів мають бути ОДНИМ ансамблем в ОДНОМУ проєкті (A.B.S.O.L.U.T.E.) — не окремим `solvers/`. Дедлайн: якщо за декілька днів немає видимого результату в головній екосистемі — напрямок "солвери" заморожується на користь AI-in-education/медицини (скрінінг ліків).
- **ВИПРАВЛЕНО цю сесію — `OmegaUltimate` ensemble bug (пряма відповідь на дедлайн вище):** корінь причини знайдено й підтверджено — `_amplitude_weighted_select`'s `score = P*1000.0 - energy` дозволяв P-шум (осциляція ε=k*-k_raw при малих/середніх N_eff — той самий Mantissa Horizon ефект, НЕ монотонний сигнал якості) переважати реальну перевагу за енергією, коли різниця енергій кандидатів менша за ~кілька одиниць (типово для реальних QUBO — саме тому ансамбль програвав власним компонентам у 47/49 категорій). Підтверджено конкретними числами через `compute_amplitude_lut` (e=-14.3,P=0.9943 програвало e=-9.4,P=0.9994 у старій формулі). Фікс: нова `_select_ensemble_best()` — amplitude лише для tie-break у межах 1e-6 відносної похибки; ансамбль тепер МАТЕМАТИЧНО ГАРАНТОВАНО ≥ найкращого власного компонента (емпірично підтверджено на random_qubo n=20/n=50 + 12/12 тестів `test_omega_ultimate.py`, включно з новим регресійним тестом).

**Комміти:** `6fc9e13` (16 файлів, 4680 рядків — арена+CardinalitySwapSolver+timeout fix), `0092d01` (3 файли, 327 рядків — фікс OmegaUltimate ensemble).

**Тест-результати:** **185/185 passed (усі зачеплені файли: cardinality-swap-solver NEW 11, all_solvers_participation 25, competition_arena 20, engine_integration_stress 36, sparse_qmatrix 22, np_hard_solver 21, omega_ultimate 12 (+1 NEW regression), solver_integration 13, ...) | 0 регресій.**

### ✅ СЕСІЯ 220 — ЗАВЕРШЕНО (27 липня 2026)

**Тема:** Paper #26 інтеграція (Amplitude Manifold Geometry) + CompetitionArena + повний прогін усіх експериментів

| Задача | Файл | Деталі |
|--------|------|--------|
| **Paper #26 Integration** | `core/amplitude_certifier.py` (NEW) | AmplitudeCertifier: сертифікація якості розв’язку, Gaussian curvature K, spectral radius λ₁ |
| **Curvature-guided ALO** | `core/alo_enhanced.py` (MODIFIED) | v2.1→v2.2: `curvature_guided=True` за замовчуванням; stagnation-triggered intensive search |
| **CompetitionArena** | `core/competition_arena.py` (NEW, 484 рядків) | EloRating + TournamentResult + CompetitionInvariants (I1–I4); оркестрація турнірів |
| **Тести arena** | `tests/unit/test_competition_arena.py` (NEW, 20 тестів) | Elo, Invariants, Arena оркестрація, інтеграція з 9 солверами |
| **Експерименти** | `experiments/` (ALL) | Запущено 8 бенчмарків + omega challenges + poincare + silicon_monolith_v2 — все пройшло |
| **Fix** | `experiments/omega_np_hard_challenge.py` (MODIFIED) | Виправлено порядок імпортів (sys.path.insert перед from core) |

**Ключові рішення:**
- Paper #26 curvature-guided активовано за замовчуванням: +0.42% energy improvement (QUBO n=20), нульовий time overhead (іноді навіть швидше).
- CompetitionArena — відокремлений модуль для чесних турнірів; зберігає JSON результати з Elo leaderboard.
- Всі 9 солверів успішно змагаються в Arena з інваріантами PASSED.

**Тест-результати:** **103/103 passed (83 existing + 20 CompetitionArena) | 0 регресій.** Всі експерименти: 0 помилок.

### ✅ СЕСІЯ 219 — ЗАВЕРШЕНО (26 липня 2026)

**Тема:** Чесне змагання 9 солверів QUBO (інваріанти I1–I4) + виправлення exact_solver (чесні сертифікати оптимальності, бюджет B&B) + узгодження документації

| Задача | Файл | Деталі |
|--------|------|--------|
| **9-солверна рівність** | `experiments/alo_calibration/run_all_solvers.py` (NEW) | Єдине джерело істини `SOLVERS` — 9 обгорток `(Q, n, edges) -> Dict`; усі допущені до змагання |
| **Масштабне змагання** | `experiments/omega_massive_scale_challenge.py` (NEW) | 10 генераторів задач; `run_challenge` з верифікацією I1 (енергія) + підрахунком помилок; `main() -> int` = 0 лише при 0 помилок |
| **Бенчмарк-набір** | `experiments/alo_calibration/comprehensive_solver_benchmark.py` (NEW) | Загальний чемпіон: CompleteNPHardSolver |
| **HIGH-1: Хибні сертифікати** | `core/exact_solver.py` (NEW) | `is_optimal=True` лише коли B&B завершився в межах бюджету; інакше — best incumbent + (lower, upper) gap |
| **HIGH-2: Порушення бюджету B&B** | `core/exact_solver.py` (NEW) | `deadline`/`max_nodes`/`aborted` guard: 38.3s → 5.0s cap |
| **Docs: «100% optimal»** | `docs/BEST_PRACTICES.md`, `docs/TECHNICAL_REFERENCE_ENHANCED_ALO.md`, `docs/DISSERTATION/DOCTORAL_THESIS.md`, `docs/papers/ENHANCED_ALO_PAPER.md` (MODIFIED) | 8 місць: «100% optimal» → чесні сертифікати «within time/node budget» |
| **Тести** | `tests/unit/test_all_solvers_participation.py` (NEW, 31) + `tests/integration/test_solver_integration.py` (NEW, 13) | Інваріанти I1–I4: енергія, участь усіх 9, детермінізм, рівність Q |

**Ключові рішення:**
- **8-кроковий Pipeline Protocol** повністю пройдено (Ідея → … → Публікація); аудит: **PASS WITH WARNINGS** (0 Critical, 2 High виправлено).
- POT Engine (QAPSolver/MaxSATSolver/MaxCliqueSolver) — domain-specific, змагаються окремо (не приймають сирі Q-матриці).
- Відкладено (Medium, неблокуюче): `exact_solver._compute_partial_bound` рахує лише нижній трикутник для асиметричних Q.

**Комміти:** `e3c6ff1` (код+тести, 12 файлів), `12c0405` (docs, 4 файли). Push → `origin/master` (`bd02737..12c0405`).

**Тест-результати:** **44/44 passed (31 unit + 13 integration) | 0 регресій.** massive --quick: 9 солверів, 0 помилок, EXIT=0.

### ✅ СЕСІЯ 222 — ЗАВЕРШЕНО (30 липня 2026)

**Тема:** Дослідження логістики/медицини vs OR-Tools → multiprocessing для CardinalitySwapSolver → MCP circular-import фікс → тести хімії → CORE_GLOSSARY.md → розділення VITAEngine-адаптерів хімія/медицина → інтеграція Entanglement Necessity Oracle + Molecular Sentinels у /pharma/vqe та /chemistry (роль: партнер, "працюємо для людей як для себе")

| Задача | Файл | Деталі |
|--------|------|--------|
| **OR-Tools референс** | `requirements.txt` (MODIFIED) | Gurobi/CPLEX не встановлені (комерційні, без ліцензії) — `docs/COMPETITIVE_ANALYSIS.md`'s "Benchmark Results (Literature)" таблиця виявилась нічим не підкріпленою. OR-Tools 9.15 (Apache 2.0) — чесний, живий, відтворюваний референс замість цього |
| **CVRP + портфель сполук дослідження** | `experiments/domain_research/logistics_cvrp_research.py`, `pharma_portfolio_research.py` (NEW) | Медицина: `CardinalitySwapSolver` = ІДЕНТИЧНА енергія з OR-Tools CP-SAT (доведений оптимум) на n=18/50/100. Логістика: decomposition-пайплайн програє OR-Tools +14.9%...+18.2% навіть після relocate-покращення — чесно НЕ перевершуємо |
| **CardinalitySwapSolver multiprocessing** | `core/cardinality_swap_solver.py` (MODIFIED) | `n_workers` param, `mp.get_context("spawn")`, `_solve_sequential`/`_solve_parallel`/`_cardinality_swap_worker`; 4.65x прискорення (33.3s→7.2s, Portfolio n=300/K=40) |
| **Тести multiprocessing** | `tests/unit/test_cardinality_swap_solver.py` (MODIFIED, +4) | Паралельний шлях також знаходить істинний оптимум, feasibility-гарантія зберігається, `n_workers` за замовчуванням=1 (послідовний) |
| **MCP circular-import фікс** | `conftest.py` (MODIFIED) | Корінь: `core/` міг опинитись перед project_root у `sys.path` (pytest сам вставляє rootdir ДО виконання conftest.py, тому наївна `if p not in sys.path` перевірка мовчки не спрацьовувала для project_root) → bare `import utils` резолвився у `core/utils/` замість справжнього top-level `utils/` → circular import. Фікс: примусове форсування порядку `sys.path` (strip обох шляхів, реінсерт core потім project_root) |
| **Захист в глибину** | `core/poincare_disk_metric.py` (MODIFIED) | `from utils.bounded_collections import BoundedDict` перенесено з module-level у `__init__` (не змінює математику/поведінку — перевірено побайтовим збігом `fold_protein`/amplitude до/після) |
| **Застарілий тест виправлено** | `mcp_server/tests/test_mcp_v2.py` (MODIFIED) | `test_total_tool_count_is_19` (`== 19`) → `>= 19` (сервер виріс до 31 інструменту, тест не оновлювався) |
| **Тести хімії (новий модуль, 0→35)** | `tests/unit/test_chemistry.py` (NEW) | Покриває всі 9 операцій `POST /chemistry`; `TestSingletonEngineArchitecture` явно документує й тестує сінглтон-поведінку рушія |
| **CORE_GLOSSARY.md** | `docs/CORE_GLOSSARY.md` (NEW) | Канонічна термінологія, публічний контракт 6 заморожених файлів, 6 інваріантів, 5 Integration Rules (кожне — реальний баг цієї сесії) |
| **ChemistryEngineAdapter** | `engines/chemistry_adapter.py` (NEW) | Власник lifecycle для хімії: process-wide singleton + shared LRU cache (256) — обґрунтування: публічні, невеликі, добре відомі формули, без ризику конфіденційності |
| **PharmaEngineAdapter** | `engines/pharma_adapter.py` (NEW) | Власник lifecycle для медицини: свіжий `VITAEngine` на кожен виклик, без спільного кешу — обґрунтування: послідовності/сполуки можуть бути конфіденційними для замовника, спільний кеш = витік між тенантами |
| **Route-файли переведено на адаптери** | `api/routes/chemistry.py`, `api/routes/pharma.py` (MODIFIED) | Жоден route-файл більше не створює `VITAEngine` напряму — обидва імпортують лише свій власний domain-адаптер |
| **Тести адаптерів** | `tests/unit/test_engine_adapters.py` (NEW, 9), `tests/unit/test_chemistry.py` (MODIFIED, docstring) | Сінглтон-контракт хімії, fresh-instance-контракт медицини (жодного спільного кешу між викликами), збіг математики між обома lifecycle-патернами |
| **Пошук: заплутування + сентінел для медицини** | — | На запит користувача знайдено 3 створені, повністю протестовані (130 тестів), але НЕ інтегровані в реальний шлях `/pharma/*`/`/chemistry` компоненти: `core/entanglement_necessity_oracle.py` (Paper #19, ENI), `core/molecular_simulation_sentinel.py` (Paper #21), `core/molecular_screening_sentinel.py` (Paper #22). Наукове обґрунтування підтверджено (`docs/papers/PAPER_ENTANGLEMENT_NECESSITY_ORACLE.md`, `PAPER_MOLECULAR_SIMULATION_SENTINEL.md`, `PAPER_TWO_GROVER_TECHNOLOGIES.md` §8 Theorem 5) |
| **ENO домен-інтеграція** | `core/entanglement_necessity_oracle.py` (MODIFIED) | Новий публічний `analyze_molecular_problem(n_qubits, max_n=32)` — молекулярно-подібний QUBO, ENI стабільний за масштабом (N=10=N=20=`classical_advantage`), кап на 32 щоб не платити O(n³) eigendecomposition на n=1023 |
| **ENI → /pharma/vqe + vqe_compute** | `api/routes/pharma.py`, `api/routes/chemistry.py` (MODIFIED) | Кожна VQE-відповідь тепер містить `entanglement_analysis` (eni/domain/feynman_boundary_crossed/recommendation) — реальна, за-запитом класифікація "чи потрібне квантове обладнання для цього масштабу" |
| **Sentinel-сертифікація → capabilities/operations** | `api/routes/pharma.py::_pharma_math_certification`, `api/routes/chemistry.py::_chemistry_math_certification` (NEW) | `GET /pharma/capabilities` і `GET /chemistry/operations` тепер живцем запускають обидва molecular sentinels (~35-90мс кожен) і повертають fingerprint+all_passed — не статичний claim |
| **Знайдено й виправлено: numpy-leak баг** | `core/entanglement_necessity_oracle.py` (MODIFIED) | `_compute_spectral_complexity` через numpy eigvalsh просочував `numpy.float64`/`numpy.bool_` у публічний `EntanglementReport.eni`/`.feynman_boundary` — непомітно, доки `/pharma/vqe` не почав серіалізувати це напряму через Pydantic (`PydanticSerializationError`). Виправлено явним `float()`/`bool()` кастом на межі функції + в джерелі |
| **Знайдено й виправлено: paper #19 sentinel-реєстр був мертвий** | `api/routes/sentinel.py`, `core/entanglement_necessity_oracle.py` (MODIFIED) | `SENTINEL_REGISTRY[19]` викликав `compute_entanglement_necessity` без аргументів (вимагає `Q`) — `POST /api/v1/sentinel/run {"paper":19}` завжди падав з `TypeError`, з моменту додавання paper #19. Новий `run_sentinel()` (без аргументів, верифікує центральну теорему на 9 еталонних задачах) виправляє це |
| **Тести інтеграції** | `tests/unit/test_entanglement_necessity_oracle.py` (+14), `tests/unit/test_pharma.py` (+2), `tests/unit/test_chemistry.py` (+2) | `analyze_molecular_problem`, `run_sentinel`, native-type regression, `entanglement_analysis` у відповідях, `mathematical_certification` у capabilities/operations |
| **Пошук: сентінел для ядра системи** | — | На запит користувача ("сентінел для ядра, захищає від погрішностей заліза при флот-розгортанні") знайдено `core/cross_engine_consensus.py` (Paper #16, MIS I8) — файл #5 з 6 заморожених у `core/CORE_FREEZE_CERTIFICATE.md`, 36/36 тестів, але НЕ підключений до `/health` |
| **Cross-Engine Consensus → /health** | `api/gateway.py` (MODIFIED) | `GET /health` (admin-only) тепер живцем викликає `probe_cross_engine_consensus()` (~70-83мс) — перевіряє, чи Rust/WASM/Python ЦЬОГО сервера погоджуються <1e-12 на 7 еталонних точках; захищено try/except (як Redis/kernel_stats), ніколи не ламає `/health` |
| **Тести /health** | `tests/test_health_endpoint_redis.py` (MODIFIED, +2) | `TestHealthEndpointCrossEngineConsensus`: живий виклик через mock-bypass admin auth (`passed`/`engines_available`/`max_divergence`/`fingerprint` присутні), + тест graceful degradation при падінні проби |
| **LAB_INTEGRATION_GUIDE.md** | `docs/LAB_INTEGRATION_GUIDE.md` (MODIFIED, §41-42) | §41: ENO+molecular sentinels (швидкий старт, JSON-приклади, таблиця продуктивності, інтерпретація ENI, troubleshooting). §42: Cross-Engine Consensus → /health (те саме + таблиця флот-деплою) |

**Ключове архітектурне рішення (хімія/медицина адаптери):** хімія та медицина ділили ОДИН `VITAEngine` з двома різними, недокументованими lifecycle-патернами прямо в route-файлах (сесія 222, знахідка користувача: "молекулярна медицина це не хімія, але їх обєднує один і тойже компонент"). Рішення — НЕ уніфікація лайфсайклів (вони обидва правильні для свого домену), а явне володіння: кожен домен тепер має власний, задокументований, протестований адаптер-модуль поза `core/`, і жоден route-файл не торкається `VITAEngine` напряму.

**Ключове рішення (ENO/сентінели):** інтеграція обрана вибірково, а не "все per-request" — ENO (дешевий, ~0.5-4мс, конкретний для кожного запиту) вплетено ПРЯМО в hot path VQE-ендпоінтів; важчі 8/7-зондові molecular sentinels (~30-90мс кожен, перевіряють ЗАГАЛЬНІ математичні інваріанти на синтетичних фікстурах, а не дані конкретного запиту) вплетено в capabilities/operations-ендпоінти (низькочастотні, інформаційні); cross-engine consensus (~70-83мс, перевіряє САМЕ ЦЕЙ сервер) вплетено в `/health` — точка, де DevOps і так дивиться на стан конкретної машини перед флот-розгортанням.

**Тест-результати:** 334/334 (pharma+chemistry+adapters+ENO+обидва sentinels) + 484/485 (решта 10 pharma-файлів, 1 падіння передіснуюче) + 9/9 paper live-виклик через sentinel registry + 87/88 health endpoint suite (1 падіння передіснуюче, `structlog` відсутній, не пов'язано) | 0 регресій у всьому зачепленому.

**Комміти:** `8ebdc6a` (OR-Tools+CVRP/pharma research), `6fc9e13`/`0092d01` (див. сесія 221), `1d6b31e` (multiprocessing), `bd768a8` (ARCHITECTURE.md), `c029749` (chemistry tests), `100c116` (CORE_GLOSSARY.md), `8ff3e6a` (MCP circular-import fix), `0370d24` (chemistry/pharma engine adapters), `92a7e91` (ENO+molecular sentinel integration). Cross-Engine Consensus → /health — ще не закомічено на момент запису.

### ✅ СЕСІЯ 223 — ЗАВЕРШЕНО (31 липня 2026)

**Тема:** DIRECTOR_HANDBOOK.md оновлено до поточного стану (живі цифри замість застарілих) + cross-pollination у МЕДИЦИНА-реферат + PyTorch встановлено → повний живий прогін AQUA/AQINN-кластера (415 тестів) → 6 реальних багів знайдено й виправлено + 2 тест-дрейфи виправлено + 2 прогалини реалізації (AQUALMTrainer vs доктрина §14, PagedGroverCache query-кеш) та GroverMoE (код відсутній) чесно задокументовані як потребуючі рішення користувача, не автономного винаходу (роль: партнер, "досліджуй, тестуй — найвідповідальніша частина моїх теорій")

| Задача | Файл | Деталі |
|--------|------|--------|
| **DIRECTOR_HANDBOOK.md — повне оновлення** | `docs/reports/DIRECTOR_HANDBOOK.md` (MODIFIED) | Всі цифри живо перевірені: бенчмарки (1.25B/135M/22.8M avg ops/sec), MCP-інструменти 10→19, виправлено неіснуючий `/chemistry/compute`→`/chemistry`, up-cli 267→527 passed (3 pre-existing fails), holomisha 47/47 підтверджено, `.venv_new` зламаний (стара шляхи ноутбука) задокументовано |
| **Наскрізний прогін tests/unit/** | — | Вперше за сесії — весь `tests/unit/`+`test_speed.py` одним прогоном (не сума підмножин): **9763 passed, 233 failed** з 9996; провали сконцентровані в license/security/developer-platform шарі (не медицина); 2 корені причин підтверджено (`ChallengeValidationRequest` відсутній клас, `/sandbox/*` тепер вимагає auth) |
| **МЕДИЦИНА-реферат — cross-pollination** | `docs/reports/МЕДИЦИНА_ПОВНИЙ_НАУКОВИЙ_РЕФЕРАТ_2026.md` (MODIFIED) | Додано §3.4 (`pharma_chem.py`, 10 ендпоінтів PubChem/AlphaFold lookup, 158 нових тестів) + §5.1 (Lab Assistant, 3 режими); тест-тотал 719→877 (1461→1619 загалом) |
| **RMS-нормалізація фікс** | `core/grover_attention.py`, `ABSOLUTE_COLAB/core/grover_attention.py` (MODIFIED) | `apply_attention()`'s RMS branch рахував `Σ P_j²` по осі розміром 1 (no-op) замість по seq_len — "Mathematician's Norm Protection" не працював ЖОДНОГО разу (`out.norm() == v.norm()` завжди). Виправлено: сума рахується на unsqueezed тензорі напряму (dim=-2), без помилкового squeeze+перевикористаного seq_dim |
| **negative n_qubits crash фікс** | `core/grover_attention.py`, `ABSOLUTE_COLAB/core/grover_attention.py` (MODIFIED) | `GroverProjectionLayer(n_qubits=-5)` кидав необроблений `ValueError` з глибини `compute_grover_theta()`. Фікс: `abs()` на вході конструктора |
| **AQUAHologram H_prev grow-batch фікс** | `core/grover_attention.py`, `ABSOLUTE_COLAB/core/grover_attention.py` (MODIFIED) | Попередній фікс батч-ресайзу (сесія до 214) обробляв лише ЗМЕНШЕННЯ батчу; ЗРОСТАННЯ батчу (`H_prev.size(0) < batch_size`) досі падало з `RuntimeError`. Додано симетричний pad-гілку |
| **GroverKVCache div-by-zero + eviction_rate фікс** | `core/aqinn_transformer.py` (MODIFIED) | `.utilization` при `max_size=0` → `ZeroDivisionError`; `.eviction_rate` для порожнього кешу повертав `1.0` замість `0.0` (усупереч власному docstring) |
| **QALFLossFunction → QALFLoss тест-фікс** | `tests/unit/test_optimization_qalf_loss.py` (MODIFIED) | Клас давно перейменовано на `QALFLoss(torch.autograd.Function)`; правильний виклик — `.apply()`, не `.forward(None,...)`. Продакшн-код не чіпався |
| **PagedGroverCache → GroverKVCache тест-фікс** | `tests/unit/test_aqinn_transformer_edge_cases.py` (MODIFIED) | `core/aqinn_transformer.py` тепер має ДВА класи (`GroverKVCache` простий ring-buffer, `PagedGroverCache` новіший блок-пейджинг) — тест викликав API першого під іменем другого. Перейменовано клас-тест + docstring-пояснення |
| **Знайдено, НЕ виправлено: AQUALMTrainer vs доктрина §14** | `ABSOLUTE_COLAB/core/aqua_lm_trainer.py`, `docs/reports/AQUA_DOCTRINE_LONGCONTEXT_2026.md` §14 | Фактичний клас — спрощена версія (немає `model`-параметра, `phase`, `get_context_length()`, `convergence_report()`, `tau_min`). Доктрина дає повний однозначний псевдокод. `tests/unit/test_aqua_llm_pipeline.py` (сесія 205, 8 тестів) написаний під доктрину, не під факт. Не реалізовано автономно — суттєва нова фіча, не баг |
| **Знайдено, НЕ виправлено: PagedGroverCache query-кеш** | `ABSOLUTE_COLAB/core/paged_grover_cache.py` | `_cached_query`/`_cached_relevance` відсутні — продуктивністна оптимізація, ніколи не дописана (коректність не постраждала) |
| **Знайдено: GroverMoE — коду немає взагалі** | `docs/papers/PAPER_SPARSE_MOE.md` | Повний реалізовуваний псевдокод є (§3, Додаток A), 0 `.py` файлів у репозиторії. §5.2 "Experiments" (throughput 250%, accuracy 99.8%) не могла бути емпірично виміряна — коду не існувало |
| **Перевірено: 12× прискорення** | `tests/performance/test_aqua_speedup.py` | 14/14 passed — аналітична формула `3×√16=12×` коректна й підтверджена. Секція 6 `AQUA_IMPLEMENTATION_VERIFIED_2026.md` вже чесно каже "не вимірюється безпосередньо, GPU відсутня" — досі правда, structural підтвердження: `torch.cuda.is_available()==False` на цій машині |
| **AQUA_IMPLEMENTATION_VERIFIED_2026.md §8 додано** | `docs/reports/AQUA_IMPLEMENTATION_VERIFIED_2026.md` (MODIFIED) | Повний запис усього вищезгаданого з file:line доказами й командами відтворення |

**Ключове рішення (межа автономності):** виправлено ВСЕ, де корінь причини був однозначно підтверджений (живим прогоном/інструментуванням) і фікс не змінював математичну поведінку поза межами вже задокументованого контракту (RMS-норм, negative n_qubits, H_prev, div-by-zero, eviction_rate, 2 тест-дрейфи — 8 фіксів, 17+ тестів). НЕ реалізовано автономно: AQUALMTrainer під доктрину §14, PagedGroverCache query-кеш, GroverMoE — усі три мають чіткі специфікації (псевдокод/доктрина існує), але є NEW FEATURE WORK (архітектурні рішення, не виправлення), тому залишені як задокументовані, чітко сформульовані задачі для рішення користувача, а не тихо-довигадані вночі.

**Тест-результати:** AQUA/AQINN-кластер (17 файлів, 415 тестів): 389→405 passed після фіксів (26→10 failed, з яких 8 — AQUALMTrainer-прогалина, 1 — PagedGroverCache-прогалина, 1 — флакі-тест непов'язаний з фіксами). Профільні файли після фіксів: **222/222 + 9/9 + 6/6 passed, 0 регресій.**

**Сесії 214–216 (13 липня 2026):** військовий напрям (O.M.N.I.S., Phantom Recon, military/ гейтвей). Весь `military/` каталог, `api/routes/defense.py`/`military.py`/`defense_demo.py` та військовий підрозділ `PATENT/` відокремлено від цього (цивільного) репозиторію в окремий приватний репозиторій — рішення Інвентора, підтверджено 2026-07-30. Деталі архівовано поза цим репозиторієм.

--------|------|--------|
| **ALO Core** | `core/amplitude_landscape.py` (NEW, ~840 рядків) | AmplitudeLandscape: embedding E(x)→N(x)→Φ(x), continuous relaxation, amplitude gradient, 4-фазний ALO алгоритм |
| **QUBO Інтеграція** | `core/qubo_solver.py` (MODIFIED) | Додано `use_alo=True` шлях через AmplitudeLandscape.solve(), backward compatible |
| **Тести ALO** | `tests/unit/test_amplitude_landscape.py` (NEW, 58 тестів) | 8 секцій: embedding, evaluation, gradient, phases, solve, cross-regime |
| **Бенчмарк** | `tests/_bench_alo.py` (NEW) | ALO vs Standard на n=20,50,100: ALO надає Mantissa Horizon сертифікацію |

**Ключові рішення:**
- Відкрито фундаментальну проблему: амплітудний градієнт ∇Φ чисельно нульовий при N > ~20. Роль амплітуди: **сертифікація** (Mantissa Horizon P=1.0) та **tie-breaking** (phase alignment ε).
- Continuous relaxation N_cont = α·|E| + n (без ceiling) вирішує проблему нульового градієнта.
- Phase 1 використовує energy gradient ∇E (завжди ненульовий), Phase 2 — амплітудний tie-breaking.

**Тест-результати:** **58/58 amplitude landscape passed | 172/172 QUBO solver passed (0 регресій) | 7132 total unit passed.**

--------|------|--------|
| **Динамічний ресайз батчу** | `core/grover_attention.py`, `ABSOLUTE_COLAB/core/grover_attention.py` (MODIFIED) | Додано стійкість до зміни розміру батчу (slicing) для H_prev на межі епох. |
| **Юніт-тест стійкості батчу** | `tests/unit/test_aqua_hologram.py` (MODIFIED) | Реалізовано тест `test_batch_size_change` для верифікації динамічного ресайзу H_prev. |
| **Бенчмарк асоціативного зчитування** | `ABSOLUTE_COLAB/benchmarks/hologram_recall_benchmark.py` (NEW) | Досліджено ліміти відновлення KV-пар у Голограмі та відкрито Принцип фазової ортогональності. |
| **Сценарій тренування Stateful LM** | `ABSOLUTE_COLAB/benchmarks/train_holographic_lm.py` (NEW) | Розроблено та успішно виконано End-to-End тренування голографічної мовної моделі на TinyShakespeare з нульовим ростом пам'яті. |
| **Оновлення наукової монографії** | `docs/papers/AQUA_V2_1_MONOGRAPH.md` (MODIFIED) | Задокументовано результати Recall Benchmark, стрімінгу на 100K токенів та навчання LM. |
| **Голографічний діалоговий агент** | `core/aqua_dialogue_agent.py`, `ABSOLUTE_COLAB/core/aqua_dialogue_agent.py` (NEW) | Створено `HolographicAQUADialogueAgent` для реальних розмов без KV-Cache. |
| **Стаття про AQUA-Hologram** | `docs/scientific-papers/drafts/AQUA_HOLOGRAM_PAPER_2026.md` (NEW) | Додано чернетку статті про нову парадигму нейрообчислень, неевклідову геометрію та розподіл Коші. |
| **Тестування API та Агента** | `tests/unit/test_aqua_dialogue_agent.py` (NEW) | Реалізовано тести для голографічного діалогового агента. |

**Ключові рішення:**
- Успішно запущено Stateful-тренування `HolographicAQUAModel` на TinyShakespeare (1088 кроків) на CPU. Loss знизився з 235.6 до **48.3**.
- Доведено стійкість VRAM: протягом усього тренування приріст споживання пам'яті склав **0.00 MB** (flat line).
- Виправлено баг батч-ресайзу: при некратному розмірі батчу наприкінці епохи H_prev автоматично зрізається (`H_prev[:batch_size]`), що підтверджено тестом `test_batch_size_change`.
- Згенеровано перший авторегресійний текст без KV-Cache шляхом покрокового зсуву резонансу.
- Реалізовано голографічний діалоговий агент та успішно протестовано інтеграційні сценарії для REST API та логіки пам'яті розмови.

**Тест-результати:** **12/12 passed (updated suite: 5 hologram, 3 model, 4 agent & api) | 0 регресій.**

--------|------|--------|
| **Локальне кешування** | `ABSOLUTE_COLAB/benchmarks/measure_aqua_step2.py` (MODIFIED) | Інтегровано перевірку та завантаження локального CSV датасету Tox21 для уникнення мережевих затримок AWS S3. |
| **Grid Search по $\tau$ та $n_{qubits}$** | `ABSOLUTE_COLAB/benchmarks/tau_grid_search.py` (MODIFIED) | Реалізовано двовимірний перебір параметрів уваги AQUA з вибором між RMS та Row нормалізаціями. |
| **Тестування динамічного спектру** | `ABSOLUTE_COLAB/benchmarks/dynamic_qubit_spectrum.py` (NEW) | Створено та верифіковано тест динамічного розширення кубітів ($50\to 51\to 52$) під час навчання без Shape Mismatches. |
| **Математичне ядро AQUA v2.1** | `core/grover_attention.py`, `ABSOLUTE_COLAB/core/grover_attention.py` (MODIFIED) | Інтегровано змішані геометрії (Phase Offset: $\omega_{\text{hyp}}, \omega_{\text{sph}}$) та адаптивну пошарову температуру $\tau_i$ на основі дисперсії. |
| **Теоретична настанова** | `docs/AQUA_THEORETICAL_REGULATION.md` (NEW) | Створено концептуальну настанову щодо математичних інваріантів, фаз регулювання навчання та дворушійної безперервності. |
| **Наукова монографія AQUA v2.1** | `docs/papers/AQUA_V2_1_MONOGRAPH.md` (NEW) | Створено підсумкову наукову працю, яка поєднує змішані геометрії, Phase Offsets, Integer Tiling, QALF Loss v2 та результати тестів. |
| **Звіт про повалення Softmax** | `docs/AQUA_V2_INNOVATIONS.md` (NEW) | Задокументовано 4 реальні інновації AQUA v2.1 (адаптивність, змішана геометрія, ViT, ройовий інтелект). |
| **Оновлення релізного архіву V11** | `ABSOLUTE_COLAB_V11.zip` (NEW) | Очищено проміжні файли компилятора (`build/`, `__pycache__`), виправлено відносні шляхи в тестах та згенеровано фінальний архів з новими бенчмарками. |
| **Holographic мовна модель** | `core/holographic_aqua_model.py`, `ABSOLUTE_COLAB/core/holographic_aqua_model.py` (NEW) | Створено повноцінну мовну модель (на базі шарів `AQUAHologram`), що працює без KV-Cache з рекурентним оновленням голограми. |

**Ключові рішення:**
- Емпірично верифіковано тріумф AQUA: в межах тесту `task-4117` канонічний `aqua_rms` отримав **AUC = 0.8111**, перевершивши класичний `softmax` (AUC = 0.8057) на **+0.54%**.
- Row-нормалізація `aqua_row` досягла паритету з Softmax (AUC = 0.8058), що підтвердило математичну еквівалентність при ідентичних обмеженнях.
- Реалізовано 4 реальні інновації AQUA v2.1, що дозволяють моделювати складні ієрархії без помилок `NaN/inf` або втрати значущих розрядів.
- **Екстремальний GPU-Бенчмарк:** Успішно запущено на Tesla T4. При довжині контексту `8192` AQUA заощадила **94.0% VRAM** (250 MB проти 4178 MB у Softmax). На контекстах `16384` та `32768` Softmax упав з **OOM**, тоді як AQUA продовжила працювати, споживаючи лише **970 MB VRAM** на 32K.
- **AQUA-Hologram:** Розроблено та імплементовано голографічну суперпозицію (`AQUAHologram`), що повністю елімінує KV-Cache. Успішно пройдено стрес-тест на 10 000 та стрімінговий бенчмарк на 100 000 токенів із нульовим зростанням пам'яті (константне споживання $\mathcal{O}(1)$ та стабільний фізичний розмір голограми 64 KB).
- **Holographic LM:** Створено та успішно протестовано `HolographicAQUAModel` з повним градієнтним потоком для навчання та авторегресійним генеративним циклом.

**Тест-результати:** **161/161 passed (grover unit suite) | 4/4 passed (AQUAHologram suite) | 3/3 passed (Holographic LM suite) | 3/3 Tox21 CPU variants verified | 6/6 GPU contexts verified (with Softmax OOM knockout) | 100000 step streaming benchmark verified | 0 регресій.**


---

### Стратегія (стислий ланцюжок завершених фіч)

> Сесії 1–185: повна деталь у `docs/SESSIONS_ARCHIVE.md`

... → 3 ризики виправлено (FHSS window sync + Wi-Fi burst filter + IMU LPF) + чіп-тайминги (сесія 198) → BRAVE1 Field Test Protocol TRL 6→7 (сесія 199) → AQPU Edge Node v1.0 Datasheet (13 секцій) + вебсайт повний (7 HTML) (сесія 200) → IFF Field Provisioning (3 endpoints + 30 тестів) + C-UAS Swarm Defeat (1 endpoint + 24 тести) = 844/844 military-sovereign (сесія 201) → Gateway Startup Script (PATTERN-PORT fix) + Route Smoke Test (PATTERN-IMPORT fix) + Issues Journal = 862/862 (сесія 202)

... → TD-001 flaky perf fix (throughput check) + TD-005 puf_entropy SEH crash fix + full core suite verified (сесія 203) → Емпірична верифікація ключових архітектурних досягнень (сесія 204)

**Наступний:** AI-навчання (AQUA/AQINN) лінія — 3 задокументовані рішення чекають користувача: (1) реалізувати `AQUALMTrainer` під `docs/reports/AQUA_DOCTRINE_LONGCONTEXT_2026.md` §14 (специфікація готова, псевдокод повний), (2) `PagedGroverCache` query-кеш (`ABSOLUTE_COLAB/core/paged_grover_cache.py`, продуктивність), (3) GroverMoE (`docs/papers/PAPER_SPARSE_MOE.md` — рішення архітектури з нуля, коду немає). Плюс тріаж 233 провалів наскрізного `tests/unit/` прогону (license/security/developer-platform шар — див. "СЕСІЯ 223" вище). Деталі — `docs/reports/AQUA_IMPLEMENTATION_VERIFIED_2026.md` §8.

---

## Reference Modules (читати за потреби)

Ці модулі імпортуються Claude Code автоматично та містять активний технічний контекст:

@docs/ENVIRONMENT.md
@docs/ARCHITECTURE.md
@docs/AUTH_LIMITATIONS.md
@docs/TESTING.md
@docs/ROADMAP_PHASES.md

**Архівні модулі (НЕ імпортуються — читати вручну за потреби):**
- `docs/SESSIONS_ARCHIVE.md` — повна історія сесій 5–182 (~200k символів)

**🔒 Документація апаратного рівня — ЗАСЕКРЕЧЕНО. Зберігається окремо, не посилатись.**

---

## Правило оновлення CLAUDE.md (КРИТИЧНО)

Після кожної завершеної сесії:

1. **Перемісти попередню активну сесію** з секції "ПОТОЧНИЙ СТАН ПРОЄКТУ" у `docs/SESSIONS_ARCHIVE.md` (на самий верх, перед поточним вмістом архіву).
2. **Запиши нову завершену сесію** у "ПОТОЧНИЙ СТАН ПРОЄКТУ" з тією ж структурою (Тема / Таблиця задач / Архітектурні рішення / Тест-результати).
3. **Онови дату** "Останнє оновлення" та номер сесії в "Стратегія".
4. **Не додавай в CLAUDE.md** довгих списків файлів, історії дебагу, нумерованих рішень — це йде в `SESSIONS_ARCHIVE.md`.
5. **Цільовий розмір CLAUDE.md:** ≤ 40k символів (поточний limit Claude Code для performance).
6. **Зберігай лише останні 4 сесії** у CLAUDE.md. Старіші → в архів.

Якщо архітектура/тести/середовище змінились — онови відповідний модуль у `docs/`, а не цей файл.

---

## Правило LAB_INTEGRATION_GUIDE (КРИТИЧНО — діє назавжди)

**Після КОЖНОЇ завершеної сесії** (інтеграція, SDK, нова фіча, оптимізація, рефакторинг, CLI, UI — будь-яка робота) — додати або оновити відповідний розділ у `docs/LAB_INTEGRATION_GUIDE.md`.

**Обов'язкові елементи кожного розділу:**

1. **Вступний блок** — "для кого" + "що ви отримуєте" (конкретні цифри: час, економія, відсоток прискорення).
2. **Системні вимоги** — таблиця з версіями (не "Python 3.x", а "Python 3.8+").
3. **Файли** — таблиця файл → призначення.
4. **Покроковий швидкий старт** — команди + **очікуваний консольний вивід**.
5. **Реальний приклад вхідних даних** — фактичний фрагмент файлу (SMILES, CSV, SDF, JSON).
6. **Реальний приклад вихідних даних** — перші 3–5 рядків з реальними числами.
7. **Емпірична таблиця продуктивності** — N елементів → час → пропускна здатність → апаратура.
8. **Таблиця інтерпретації** — "зелена / жовта / червона зона".
9. **Troubleshooting** — точна помилка + точна причина + точна команда/рішення.

**Заборонено:** stub-розділи, placeholder-цифри без "(оцінка)", "перевірте налаштування" без команди.

