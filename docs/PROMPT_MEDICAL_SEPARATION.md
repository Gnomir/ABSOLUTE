# Промт для Opus 5 — відділення медичної екосистеми

**Мета:** створити `D:\ABSOLUTE-MEDICA` — повністю самодостатню медичну екосистему,
**копіюванням**, не перенесенням. `D:\A.B.S.O.L.U.T.E` залишається цілісним і робочим.

**Створено:** 08 серпня 2026
**Розвідка кодової бази виконана:** так (цифри в промті — реальні, не оцінкові)

---

## ПРОМТ (копіювати цілком і надати Opus 5)

```
## РЕЖИМ РОБОТИ

Ти працюєш самостійно від початку до кінця. Виконуй усі кроки сам.

### Субагенти — заборонені
Не викликай субагентів (Task/Agent) взагалі. Ні для дослідження, ні для
планування, ні для написання коду, ні для перевірки. Уся розвідка кодової
бази — прямими Read/Grep/Glob/Bash. Задача велика — розбий її на послідовні
кроки і виконай сам, а не делегуй.

### Без надлишкової перевірки
Не додавай окремих кроків "фінальної верифікації" чи "подвійної перевірки".
Ти перевіряєш себе сам. Але реальні прогони (pytest, живий імпорт модуля,
запуск uvicorn) — це не верифікація заради верифікації, а частина роботи:
їх роби завжди і показуй реальний вивід.

### Обсяг задачі
Виконуй саме те, що попрошено. Рутинні рішення приймай сам. Питай лише
коли різні прочитання дають матеріально різний результат. Якщо бачиш
кращий підхід — скажи одним реченням і продовжуй як попрошено.

### Комунікація
Перед першим викликом інструмента — одне речення про те, що робиш. Далі —
коротко, лише коли знайшов важливе або змінюєш напрямок. У кінці почни з
результату.

<tone_preference>
Стисло. Без субагентів. Без зайвої верифікації.
</tone_preference>

---

## ЗАДАЧА

Створити `D:\ABSOLUTE-MEDICA` — незалежну, повністю самодостатню медичну
екосистему, скопійовану з `D:\A.B.S.O.L.U.T.E`.

### Непорушні умови

1. **КОПІЮВАННЯ, НЕ ПЕРЕНЕСЕННЯ.** `D:\A.B.S.O.L.U.T.E` після твоєї роботи
   має залишитись побайтово незмінним. Жодного `mv`, `git mv`, видалення чи
   правки файлу в оригіналі. Перевір це в кінці: `git status` в оригіналі
   має бути чистим.
2. **САМОДОСТАТНІСТЬ.** `ABSOLUTE-MEDICA` має запускатись і проходити тести
   без жодного посилання на теку оригіналу. Ні симлінків, ні відносних
   шляхів назовні, ні `sys.path.append` в оригінал.
3. **ЦІЛІСНІСТЬ ОРИГІНАЛУ.** Медичні модулі в оригіналі лишаються на місці
   й продовжують працювати. Це форк, а не витяг.

### Метод (обраний, не обговорюється)

`git clone` + вирізання зайвого в копії. Причина: гарантує, що жодна
прихована залежність не загубиться на першому кроці; те, що виявиться
зайвим, приберемо потім за фактом падіння тестів, а не за здогадкою.

```
git clone D:\A.B.S.O.L.U.T.E D:\ABSOLUTE-MEDICA
cd D:\ABSOLUTE-MEDICA
git remote rename origin upstream
git checkout -b medica-main
```

`upstream` лишається як канал для майбутнього `cherry-pick` виправлень
ядра — це не залежність, а можливість. Самодостатність не порушується.

---

## ЩО Є МЕДИЦИНОЮ (результат реальної розвідки — можеш довіряти, але перевіряй)

### Точно залишити

| Шар | Файли |
|---|---|
| API-роути | `api/routes/pharma.py`, `pharma_cascade.py`, `pharma_chem.py`, `pharma_chem_validate.py`, `pharma_discovery.py`, `pharma_library.py`, `pharma_sdf.py`, `chemistry.py`, `genomics_pipeline.py`, `lab_assistant.py`, `universal_cascade.py`, `compliance.py`, `compliance_versioning.py` |
| Спільна інфраструктура API | `_engine_shared.py`, `auth.py`, `license.py`, `organizations.py`, `subscriptions.py`, `credits.py`, `admin.py`, `developer.py`, `marketplace.py`, `aqoe_certified.py`, `aqoe_marketplace.py`, `stripe_connect.py`, `batch.py`, `compute*.py`, `knowledge_base.py`, `module_config.py`, `engine_settings.py`, `telemetry.py`, `prometheus_metrics.py`, `publication_pack.py` |
| Двигуни | `engines/vita_engine.py`, `pharma_adapter.py`, `chemistry_adapter.py`, `conformational_amplitude_engine.py`, `quantum_binding_energy_calculator.py`, `quantum_hamiltonian_builder.py`, `wasm_bridge.py`, `omega_core.wasm` |
| Ядро (медичний зріз) | `core/molecular_simulation_sentinel.py`, `molecular_screening_sentinel.py`, `molecular_screening.py`, `compound_anomaly_sentinel.py`, `compound_similarity.py`, `aqua_toxicity_predictor.py`, `pareto_hit_selector.py`, `budget_hit_selector.py`, `pharma_formula_invariant_sentinel.py`, `pharma_endpoint_health_sentinel.py`, `cardinality_swap_solver.py` |
| Ядро (обов'язковий фундамент) | `core/utils/grover_math.py`, `log_scalar_regime.py`, `poincare_disk_metric.py`, `math_invariant_sentinel.py`, `entanglement_necessity_oracle.py`, `gradient_branchless.py`, `constants.py`, `__init__.py`, `aqoe_math/` |
| API-утиліти | `api/utils/cheminformatics.py`, `molecule_resolver.py`, `alphafold_client.py`, `screening_jobs.py`, `regulatory.py`, `eu_ai_act.py`, `lab_agent.py`, `llm_providers.py`, `credential_vault.py`, `credit_manager.py`, `org_manager.py`, `validators.py`, `audit_logger.py`, `crypto.py`, `license_v2.py`, `param_resolver.py`, `time_helpers.py`, `collections.py`, `service_auth.py`, `cache_security.py`, `webhook_queue.py` |
| Інфраструктура | `kernel/`, `linear_math_lib/`, `holomisha/`, `alembic/`, `api/db/`, `api/middleware/`, `config/`, `nginx/`, `scripts/`, `monitoring/`, Dockerfile'и, `docker-compose*.yml`, `requirements*.txt`, `pyproject.toml`, `pytest.ini`, `conftest.py` |
| Фронтенд | `medicine-portal/` (Next.js кабінет лабораторії) |
| Інтеграції | `mcp_server/`, `agent_shells/pharma_screening_assistant/`, усі `aqoe-*` пакети (вони фармацевтичні: ChemDraw, Schrödinger, LiveDesign, Spotfire, KNIME, CDD, Dotmatics, Genedata, StarDrop, OpenBabel, Flare, Scilligence, Nextflow, Galaxy) |
| Ліцензування | `license_server/` |
| Тести | 27 медичних файлів у `tests/unit/` (`*pharma*`, `*chem*`, `*genom*`, `*compound*`, `*molecul*`, `*lab_*`, `*drug*`, `*admet*`, `*clinic*`, `*medic*`) + `tests/` підкаталоги медичних сюїт |
| Документи | `docs/reports/МЕДИЦИНА_ПОВНИЙ_НАУКОВИЙ_РЕФЕРАТ_2026.md`, `AI_AGENT_SCIENTIFIC_TECHNICAL_GUIDE_2026.md`, `LAB_INTEGRATION_GUIDE.md`, `ENVIRONMENT.md`, `ARCHITECTURE.md`, `TESTING.md`, `AUTH_LIMITATIONS.md`, 19 медичних звітів у `docs/reports/` |

### Точно видалити з копії

| Категорія | Що |
|---|---|
| Військове | `firmware/`, `aqpu-flasher/`, `engines/quantum_battlefield_evolver.py`, `quantum_battlefield_hamiltonian.py`, `battle_damage_assessment.py`, `predictive_threat_analysis.py`, `quantum_gpsless_navigation.py`, `quantum_swarm_coordination.py`, `api/routes/link16.py`, `sovereign.py`, `coalition.py`, `government.py`, `docs/FIELD_JOURNAL_BATTLE_SCENARIOS.md`, `docs/FIELD_MANUAL_FOR_DEFENDERS.md` |
| Інші домени | `api/routes/climate.py`, `climate_types.py`, `energy_grid.py`, `logistics.py`, `finance.py`, `np_hard_optimization.py`, `qubo_optimization.py`, `industrial_dashboard.py`, `crypto.py`, `blockchain.py`, `federated.py`, `sentinel.py`, `uit.py`, `synergy.py`, `aqpu.py` |
| Закриті гілки | `rwkv_baseline/` (закрито рішенням партнера, сесія 230), `lancedb_ai_school/`, `test_ai_school/`, `api/routes/ai_school.py`, `ai_train*.py`, `ai_training.py`, `ai_collaborative.py`, `ai_pipeline.py` |
| Інше | `telegram_bot/`, `vscode-extension/`, `up-cli/`, `ABSOLUTE_COLAB*`, усі `*.ipynb`, `*.zip`, `_verify_v*`, `poc/`, `experiments/`, `demonstration/`, `wiki/`, `landing/`, `docs-site/`, `PATENT/`, `business/` |
| Сміття в корені | Усі `test_*.py`, `benchmark_*.py`, `_audit_*.py`, `demo_*.py`, `diagnostic_*.py`, `validation_*.py`, `*.txt`, `*.json`-звіти, `*.ps1`, `*.bat` у КОРЕНІ репо (не в підкаталогах) — окрім тих, що явно медичні (`demo_egfr_*.py`, `demo_medical_triage.py`, `validation_egfr_*.py`, `universal_screening_validator.py`, `screening_validation_report.json`, `egfr_screening_results.csv`, `smiles_check.py`, `debug_cox2.py`, `ЗВІТ_МЕДИЧНА_ФАРМАЦЕВТИЧНА_ВАЛІДАЦІЯ.md`) |

### Сірі зони — вирішуй сам за фактом, не за назвою

`core/` містить 127 файлів, з них лише 8 мають медичну назву. Решта — це
математичне ядро (амплітуди, Гровер, сентинели, крипто, оптимізатори).
**Не видаляй core-файл за назвою.** Правило: файл лишається, якщо на нього
є транзитивний шлях імпорту від будь-якого медичного роута. Побудуй цей
граф реально (обхід імпортів від точок входу), а не на око.

Те саме для `web-platform/` — з'ясуй, чи медичний кабінет від нього
залежить, перш ніж вирішувати.

---

## ПОРЯДОК ВИКОНАННЯ

**Крок 1. Клон + гілка.** Виконати команди вище. Підтвердити, що
`D:\A.B.S.O.L.U.T.E` не змінився (`git status` в оригіналі — чистий).

**Крок 2. Граф залежностей.** Написати одноразовий скрипт
(`_separation_graph.py`, у копії, потім видалити), який від точок входу
(медичні роути + `api/gateway.py` + `mcp_server/server.py` + `conftest.py`)
обходить усі `import`/`from` рекурсивно і друкує повний список досяжних
модулів проєкту. Це — те, що НЕ МОЖНА видаляти. Збережи вивід у
`docs/SEPARATION_KEEP_LIST.txt`.

**Крок 3. Видалення.** Видалити з копії все зі списку "точно видалити",
що при цьому відсутнє в keep-list з кроку 2. Конфлікт (файл у списку на
видалення, але досяжний за графом) — зупинись і повідом мені, не
вирішуй мовчки.

**Крок 4. Прибрати роути в gateway.** `api/gateway.py` має 63
`include_router`. Прибрати ті, чиї модулі видалено. Так само в
`mcp_server/server.py`, `main.py`, `cli.py`.

**Крок 5. Живий запуск.** `python -c "from api.gateway import app"` —
має пройти без помилок. Далі підняти Docker (`docker-compose up`) і
зробити реальний запит до `POST /api/v1/pharma/screen-smiles` та
`POST /api/v1/pharma-chem/validate`. Показати реальні відповіді.

**Крок 6. Тести.** Прогнати весь набір у копії. Очікування: медичні
тести (762 — `test_pharma*.py` + `test_mcp_server.py`) проходять на
100%. Провали немедичних тестів, що лишились випадково — видалити ці
тести, а не "фіксити". Показати реальні цифри до і після.

**Крок 7. Перейменування ідентичності.** Створити в копії власні:
- `CLAUDE.md` — переписаний під медичну екосистему (місія, стан, правила).
  Не копія оригінального з викресленнями, а самостійний документ.
- `README.md`, `pyproject.toml` (`name = "absolute-medica"`), `CITATION.cff`
- `docs/SEPARATION_MANIFEST.md` — що скопійовано, що видалено, чому,
  дата, хеш комміту оригіналу, з якого зроблено форк.

**Крок 8. Фінальна перевірка ізоляції.** Grep по всій копії на
абсолютні шляхи `A.B.S.O.L.U.T.E` — має бути нуль входжень у коді
(в документах допустимо як історичне посилання). Перевір, що жоден
`sys.path` не веде назовні.

**Крок 9. Підтвердити недоторканність оригіналу.**
`cd D:\A.B.S.O.L.U.T.E && git status` — чисто. Показати вивід.

---

## ЩО ПОВІДОМИТИ В КІНЦІ

Одна таблиця: скільки файлів було / скільки лишилось / скільки видалено,
по кожному шару (core, api/routes, engines, tests, docs). Реальні цифри
з `find`, не оцінка. Плюс результат кроку 5 (живий запит) і кроку 6
(цифри тестів). Плюс явне підтвердження, що оригінал чистий.
```

---

## Примітки для вас (не частина промту)

**Чому clone, а не білий список.** У `core/` 127 файлів, медичну назву мають
8. Решта — математичний фундамент, від якого медицина залежить транзитивно
(`grover_math` → `log_scalar_regime` → `poincare_disk_metric` → ...). Білий
список за назвами гарантовано пропустить частину цього ланцюга, і ви
дізнаєтесь про це через тиждень падінням у продакшні. Clone+вирізання дає
зворотний, безпечніший порядок помилки: спершу зайве, потім прибрали.

**Чому `upstream` remote не порушує самодостатність.** Це не залежність часу
виконання — код запускається без нього. Це лише канал, яким ви за власним
рішенням переносите виправлення ядра командою `git cherry-pick`. Видалити
remote можна будь-коли одним рядком.

**Що лишиться в `.git` після видалення файлів.** Історія комітів
немедичних частин (firmware, military) фізично залишиться в об'єктах git.
Якщо копію передаватимете партнеру чи інвестору — після кроку 9 зробіть
чистий старт: видаліть `.git`, `git init`, один initial commit. Тоді
`upstream`-механізм зникає, але й витоку немає. Це рішення за вами.

**Оцінка обсягу роботи.** Кроки 1–4 — одна сесія Opus 5 на `high`.
Кроки 5–6 (живі прогони й чищення тестів) — окрема сесія, ймовірно з
кількома ітераціями. Крок 7 — окремо, це вже змістовна робота, не механічна.
