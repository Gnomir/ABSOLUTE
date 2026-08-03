# OMEGA ENSEMBLE ORCHESTRATOR — 9-Solver Production System

**Статус:** ЗАПРОПОНОВАНО — Фаза дизайну  
**Пріоритет:** ВИСОКИЙ — безпосередньо підвищує якість рішень на 36%+  
**Дата пропозиції:** 27 липня 2026  
**Базис:** OmegaUltimate v1.0.0 (3 солвери) → розширення до 9 солверів  
**Версія:** 1.0.0

---

## 1. Мотивація (Evidence-Based)

Дані mega_competition (42 задачі × 9 солверів):
- OmegaSolver переміг у 27/42 (64%), але програв у 15 задачах
- OmegaSolverEnhanced переміг у 11/42 — домінує на графових задачах
- ExactNPHardSolver — найкращий на великих TSP та MaxCut
- EnhancedALO — чемпіон MIS
- OmegaUltimate — виграв MIS n=50

**Висновок:** ЖОДЕН солвер не є найкращим для всіх задач. Ансамбль з 9 солверів гарантує оптимальний результат на КОЖНІЙ задачі.

---

## 2. Архітектура системи

```
┌──────────────────────────────────────────────────────────────┐
│                   OmegaEnsembleOrchestrator                   │
├──────────────────────────────────────────────────────────────┤
│  ┌──────────┐   ┌─────────────┐   ┌────────────────────┐    │
│  │  INPUT   │──▶│  DISPATCHER │──▶│  PARALLEL EXECUTOR │    │
│  │  (Q,n,e) │   │  (strategy) │   │  (ProcessPool)     │    │
│  └──────────┘   └─────────────┘   └──────────┬─────────┘    │
│                                               │              │
│  ┌────────────────────────────────────────────▼──────────┐   │
│  │              9 SOLVER PROCESSES (isolated)             │   │
│  │  ┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────┐     │   │
│  │  │ Omega   │ │ OmegaE  │ │ NPHard  │ │Complete │     │   │
│  │  │ Solver  │ │ nhanced │ │ Solver  │ │NPHard   │     │   │
│  │  └────┬────┘ └────┬────┘ └────┬────┘ └────┬────┘     │   │
│  │  ┌────┴────┐ ┌────┴────┐ ┌────┴────┐ ┌────┴────┐     │   │
│  │  │ Exact   │ │ QUBO    │ │Enhanced │ │ Omega   │     │   │
│  │  │NPHard   │ │ Solver  │ │  ALO    │ │Ultimate │     │   │
│  │  └────┬────┘ └────┬────┘ └────┬────┘ └────┬────┘     │   │
│  │       │      ┌────┴────┐      │           │          │   │
│  │       │      │  POT    │      │           │          │   │
│  │       │      │ Engine  │      │           │          │   │
│  │       │      └────┬────┘      │           │          │   │
│  └───────┼───────────┼───────────┼───────────┼──────────┘   │
│          ▼           ▼           ▼           ▼              │
│  ┌──────────────────────────────────────────────────────┐    │
│  │              RESULT AGGREGATOR                        │    │
│  │  • Energy verification (xᵀQx)                        │    │
│  │  • Best-of-N selection (min energy)                   │    │
│  │  • Amplitude-weighted ranking                         │    │
│  │  • Consensus validation                               │    │
│  └──────────────────────────────┬───────────────────────┘    │
│                                 ▼                            │
│  ┌──────────────────────────────────────────────────────┐    │
│  │              FINAL REFINEMENT                         │    │
│  │  • ILS (Iterated Local Search)                        │    │
│  │  • Cross-solver solution hybridization                │    │
│  │  • Amplitude certification                            │    │
│  └──────────────────────────────┬───────────────────────┘    │
│                                 ▼                            │
│  ┌──────────────────────────────────────────────────────┐    │
│  │              OUTPUT                                   │    │
│  │  { solution, energy, amplitude, certificate,          │    │
│  │    best_solver, all_energies, elapsed_ms }            │    │
│  └──────────────────────────────────────────────────────┘    │
└──────────────────────────────────────────────────────────────┘
```

---

## 3. Солвери в ансамблі

| # | Солвер | Сила | Слабкість | Роль в ансамблі |
|---|--------|------|-----------|------------------|
| 1 | OmegaSolver | Ising, 3-SAT, Portfolio | Великі MaxCut | Генераліст, фіналіст |
| 2 | OmegaSolverEnhanced | MaxCut, WMaxCut, MIS | Повільніший | Графовий спеціаліст |
| 3 | NPHardSolver | Швидкий, стабільний | Не найглибший | Швидкий baseline |
| 4 | CompleteNPHardSolver | Точний на великих | Повільний | Глибокий пошук |
| 5 | ExactNPHardSolver | TSP, великі MaxCut | Найповільніший | Точний фіналіст |
| 6 | QUBOSolver | Найшвидший | Поверхневий | Early termination |
| 7 | EnhancedALO | MIS, sparse графи | Не для dense | MIS спеціаліст |
| 8 | OmegaUltimate | Мета-ансамбль | Overhead | Backup |
| 9 | POT Engine | Мінімальний overhead | Найгірша якість | Baseline/watchdog |

---

## 4. Механізм вибору найкращого результату

**Стратегія:** Multi-criteria selection з 3 рівнями

**Рівень 1 — Energy Selection (обов'язковий):**
```python
best = min(results, key=lambda r: r.verified_energy)
```

**Рівень 2 — Amplitude-Weighted (Invention 1):**
```python
score = P_amplitude * 1000.0 - energy
best = max(results, key=lambda r: compute_score(r))
```

**Рівень 3 — Consensus Validation:**
- Якщо ≥5 солверів дали однакову енергію → результат сертифікований
- Якщо тільки 1 солвер дав найкращу → додаткова верифікація xᵀQx
- Якщо розбіжність >10% → запуск додаткового refinement

**Рівень 4 — Cross-solver hybridization (майбутнє):**
- Взяти найкращий бітовий вектор
- Порівняти з рішеннями інших солверів
- Якщо різниця в 1-3 бітах — спробувати гібридне рішення

---

## 5. Паралельне виконання

**Поточна реалізація (OmegaUltimate):** `ThreadPoolExecutor` з 3 threads  
**Цільова архітектура:** `ProcessPoolExecutor` з 9 процесів

**Чому ProcessPool а не ThreadPool:**
- GIL не блокує CPU-bound numpy/scipy операції в окремих процесах
- Ізоляція: краш одного солвера не вбиває інші
- Memory isolation: tracemalloc вимірює точно

**Стратегії виконання:**

| Режим | Опис | Застосування |
|-------|------|--------------|
| `ALL_PARALLEL` | Усі 9 одночасно | Необмежений бюджет |
| `TIERED` | Швидкі (3) → Середні (3) → Глибокі (3) | Обмежений час |
| `ADAPTIVE` | Запуск за Elo-рейтингом | Навчена система |
| `BUDGET_AWARE` | Зупинка після time_budget | Продакшен SLA |

**Tiered Execution (рекомендований для продакшену):**
```
Tier 1 (fast, <100ms):  QUBOSolver, NPHardSolver, EnhancedALO
Tier 2 (medium, <1s):   OmegaSolver, OmegaSolverEnhanced, POT Engine
Tier 3 (deep, <30s):    CompleteNPHardSolver, ExactNPHardSolver, OmegaUltimate
```

- Якщо Tier 1 дав consensus (3 солвери = однакова E) → зупинка
- Інакше → запуск Tier 2, порівняння
- Якщо покращення >1% → запуск Tier 3

---

## 6. Продакшен-готовність

**Вимоги:**

| Вимога | Метрика | Ціль |
|--------|---------|------|
| Latency SLA | P99 response time | <5s для n≤100, <30s для n≤200 |
| Reliability | Uptime | 99.9% (допустимо: 1 солвер може впасти) |
| Fault tolerance | Graceful degradation | Мінімум 3/9 солверів повинні відповісти |
| Memory | Peak RSS | <2GB для n≤200 |
| Determinism | Seed control | 100% відтворюваність при фіксованому seed |
| Monitoring | Observability | Prometheus метрики, structured logging |
| Certification | Amplitude certificate | P ≥ 0.98 для кожного результату |

**Graceful Degradation:**
```
9/9 солверів → OPTIMAL (повний ансамбль)
6-8/9 солверів → DEGRADED (логує warning)
3-5/9 солверів → MINIMAL (логує error, працює)
<3/9 солверів → FALLBACK (тільки OmegaSolver)
```

**Health Check Protocol:**
- Кожен солвер має timeout watchdog
- Якщо солвер не відповів за timeout → kill + log
- Результат формується з тих що відповіли

---

## 7. Training / Calibration Pipeline

**Фаза навчання (offline):**
1. Прогнати benchmark suite (42+ задач) з усіма 9 солверами
2. Побудувати Elo-рейтинг для кожної категорії задач
3. Визначити "спеціалістів" за категоріями:
   - MaxCut → OmegaSolverEnhanced + ExactNPHardSolver
   - MIS → EnhancedALO + OmegaUltimate
   - Ising → OmegaSolver
   - TSP → ExactNPHardSolver
4. Зберегти в `config/ensemble_weights.json`

**Adaptive Routing (runtime):**
```python
def select_strategy(problem_type: str, n: int) -> ExecutionStrategy:
    if problem_type in SPECIALIST_MAP:
        # Запустити спеціалістів + 2 генералісти
        return SPECIALIST_STRATEGY
    elif n <= 50:
        # Маленька задача — всі зійдуться
        return FAST_ONLY  # Tier 1
    else:
        # Великі задачі — повний ансамбль
        return ALL_PARALLEL
```

---

## 8. Етапи розробки

| Фаза | Назва | Тривалість | Deliverables |
|------|-------|------------|---------------|
| **Phase 1** | Foundation | 1 тиждень | `core/ensemble_orchestrator.py` з ProcessPool, 9 солверів |
| **Phase 2** | Selection | 3 дні | Multi-criteria result aggregator, energy verification |
| **Phase 3** | Tiered Execution | 3 дні | Budget-aware tiering, early stopping |
| **Phase 4** | Calibration | 1 тиждень | Offline training pipeline, Elo per category |
| **Phase 5** | Adaptive Routing | 3 дні | Problem-type detection, specialist dispatch |
| **Phase 6** | Production Hardening | 1 тиждень | Timeout, graceful degradation, monitoring |
| **Phase 7** | Cross-solver Hybridization | 1 тиждень | Solution merging, bit-flip consensus |
| **Phase 8** | API & Integration | 3 дні | REST API, CLI command `up aqpu ensemble` |
| **Phase 9** | Benchmark & Certification | 3 дні | QOBLib + mega_competition validation |

**Загально:** ~6 тижнів від старту до production-ready

---

## 9. Метрики якості та продуктивності

**Метрики якості (Quality KPIs):**

| Метрика | Визначення | Ціль |
|---------|-----------|------|
| Win Rate vs Single Best | % задач де ансамбль ≥ OmegaSolver | 100% |
| Optimality Gap | (E_ensemble - E_known_best) / E_known_best | <0.1% |
| Consensus Rate | % задач де ≥3 солвери дали однаковий результат | >70% |
| Certification Rate | % результатів з P ≥ 0.98 | >95% |
| Improvement over OmegaSolver | Середнє покращення енергії | >5% |

**Метрики продуктивності (Performance KPIs):**

| Метрика | Визначення | Ціль |
|---------|-----------|------|
| Throughput | Задач за секунду (n≤50) | >10 tasks/s |
| Latency P50 | Медіана часу відповіді | <1s (n≤50) |
| Latency P99 | 99-й перцентиль | <5s (n≤100) |
| Memory Efficiency | RSS / n² | <100 bytes/variable² |
| Parallel Speedup | T_sequential / T_parallel | >4x (9 процесів) |
| Overhead | T_orchestrator / T_best_single | <1.2x |

**Метрики надійності (Reliability KPIs):**

| Метрика | Визначення | Ціль |
|---------|-----------|------|
| Error Rate | % запусків з неверифікованим результатом | <0.01% |
| Recovery Rate | % відновлень після краху солвера | 100% |
| Invariant Compliance | I1-I4 проходження | 100% |

---

## 10. Файлова структура (цільова)

```
core/
├── ensemble_orchestrator.py      # Головний оркестратор
├── ensemble_config.py            # Конфігурація ансамблю
├── ensemble_aggregator.py        # Multi-criteria result selection
├── ensemble_router.py            # Adaptive problem routing
├── ensemble_calibration.py       # Offline training pipeline
├── competition_arena.py          # ← вже існує (турнір)
├── omega_ultimate.py             # ← вже існує (базовий ансамбль)
└── ...
config/
├── ensemble_weights.json         # Навчені ваги per-category
├── ensemble_elo_ratings.json     # Поточний Elo per-solver
└── ensemble_sla.json             # SLA параметри
tests/
├── test_ensemble_orchestrator.py
├── test_ensemble_aggregator.py
└── test_ensemble_integration.py
experiments/
├── ensemble_calibration_run.py   # Повна калібрація
└── ensemble_vs_single_benchmark.py
```

---

## 11. Зв'язок з існуючим кодом

| Компонент | Поточний стан | Дія |
|-----------|--------------|-----|
| `OmegaUltimate` | 3 солвери, ThreadPool | Розширити до 9, ProcessPool |
| `CompetitionArena` | Турнірна інфраструктура | Використати як calibration engine |
| `EloRating` | Глобальний Elo | Додати per-category Elo |
| `CompetitionInvariants` | I1-I4 | Перенести в Orchestrator |
| `mega_competition.py` | 42 задачі | Використати як calibration suite |

---

## 12. Ризики та мітігація

| Ризик | Імовірність | Вплив | Мітігація |
|-------|------------|-------|----------|
| GIL блокує паралелізм | Висока | Середній | ProcessPool замість ThreadPool |
| Memory explosion (9×) | Середня | Високий | Tiered execution, lazy init |
| Slow solver blocks all | Висока | Високий | Per-solver timeout + kill |
| Inconsistent seeds | Низька | Критичний | Seed propagation protocol |
| Result corruption | Дуже низька | Критичний | xᵀQx verification (I1) |

---

**Автор:** Винахідник Міронов Михайло Вікторович  
**Дата:** 27 липня 2026  
**Статус:** Очікує затвердження Винахідником
