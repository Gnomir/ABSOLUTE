# Web Platform — Дорожня Мапа Доопрацювання

**Автор:** Mironov Mykhailo Viktorovych  
**Дата аудиту:** 2026-05-15  
**Стек:** Next.js 16.2.4 · React 19 · TypeScript strict · TailwindCSS 4  
**Загальний стан:** 29 / 36 сторінок — повністю робочі; 7 потребують доопрацювання

---

## Підсумок аудиту

### Що вже ПРАЦЮЄ (не чіпати)

| Категорія | Сторінки / компоненти |
|-----------|----------------------|
| Авторизація | `/login`, `/register`, `/2fa/verify`, `/verify-email` |
| Налаштування (4/5 tabs) | `/settings` → Profile, Preferences (UI), API & Keys, Security |
| Адмін (частково) | `/admin`, `/admin/users`, `/admin/licenses` |
| Індустрія (повністю) | `/pharma`, `/government`, `/defense`, `/military`, `/coalition`, `/energy`, `/ai-studio`, `/lab`, `/benchmark` |
| Інше | `/dashboard`, `/analytics`, `/billing`, `/onboarding`, `/docs`, `/compute` |
| Компоненти | `ModuleLayout`, `PipelineProgress`, `VerificationBadge`, `MiniChart`, `HistoryPanel`, `LicenseBanner`, `Sidebar` |

### Що ЗЛАМАНО / НЕПОВНО (план на сесії нижче)

| # | Сторінка / компонент | Критичність | Проблема |
|---|---------------------|-------------|---------|
| 1 | `/monitoring` | 🔴 КРИТИЧНО | Неправильний URL `/metrics` (має бути `/api/v1/metrics`); старий дизайн без dark mode |
| 2 | `/finance` | 🟠 ВИСОКА | API-виклики є, але result-панелі не відображають дані (відсутній `ResultPanel` / `useEffect` для оновлення UI) |
| 3 | `/logistics` | 🟠 ВИСОКА | Те саме — API є, але результати не рендеряться |
| 4 | `/chemistry` | 🟠 ВИСОКА | 6 операцій, API є, але `useEffect` для збереження результатів відсутній у деяких операціях |
| 5 | `/sovereign` | 🟠 ВИСОКА | 3 операції: assess/provision/ring — UI відсутня для результатів у декількох tabs |
| 6 | `/settings` Compute Engine tab | 🟡 СЕРЕДНЯ | Endpoint `GET /api/v1/engine-settings` існує на backend, але Settings tab не показує поточний стан правильно після зміни |
| 7 | `/uit` | 🟡 СЕРЕДНЯ | UIT Circuit Synthesis: форма є, API наполовину підключена, результати не повні |
| 8 | `/climate` | 🟡 СЕРЕДНЯ | Сторінка є, але статус API-підключення невідомий; потребує перевірки |
| 9 | `/tools` | 🟡 СЕРЕДНЯ | Poincaré/Ricci/Riemann калькулятори — UI є, backend wiring невизначений |
| 10 | `/federated` | 🟡 СЕРЕДНЯ | Federated node management — UI мінімальна, API майже відсутня |
| 11 | `app/api/settings/preferences` | 🟡 СЕРЕДНЯ | In-memory Map → скидається при перезапуску сервера |
| 12 | `/admin/settings` | 🟡 СЕРЕДНЯ | In-memory object → не зберігається; "Restart Engine" — TODO |
| 13 | `_dashboard-backup/` | 🔵 НИЗЬКА | 28 дублікатних сторінок, гальмують збірку |

---

## Детальний план по сесіях

> Правило: **одна задача = одна сесія**. Кожна сесія завершується: ✅ код, ✅ Docker rebuild, ✅ smoke test.

---

### СЕСІЯ 33 — `/monitoring` — Повний редизайн

**Мета:** Зробити Monitoring Dashboard реально робочим і красивим (як решта платформи).

**Конкретні задачі:**

1. **Виправити URL**: `fetch('/metrics')` → `apiClient.get('/metrics')` (baseURL = `/api/v1`)  
   Або якщо Prometheus метрики на порту 9090: додати proxy route в Next.js `app/api/metrics/route.ts`.

2. **Переписати дизайн** — зараз білий фон без dark mode, старий стиль (квітень 2026). Привести до стандарту решти сторінок:
   - Dark background (`bg-gray-900`, `dark:bg-zinc-900`)
   - `MiniChart` компоненти для візуалізації (SparkLine для rate, GaugeArc для utilization)
   - Живий `lastUpdate` таймер з pulse-анімацією
   - Alert-секція якщо `errorRate > 5%`
   
3. **Розширити метрики**: Поточна версія парсить 6 значень. Додати:
   - License validation rate
   - Redis hit rate
   - Circuit breaker status
   - Engine selection distribution (% Rust / WASM / Python)

4. **Auto-refresh**: замість `setInterval(30s)` → використати `useSWR` або власний `usePolling` hook з візуальним індикатором.

**Backend endpoint:** `GET /api/v1/metrics` → Prometheus text format (вже є)  
**Складність:** Середня (редизайн + URL fix)  
**Оцінка часу:** 1 сесія

---

### СЕСІЯ 34 — `/finance` — Підключення результатів

**Мета:** Finance модуль повністю робочий end-to-end.

**Конкретні задачі:**

1. **Fraud Detection result panel** — Backend повертає:
   ```typescript
   { fraud_detected, fraud_rate_pct, avg_confidence, high_risk_count, transactions_analyzed, quantum_engine, computation_time_ms }
   ```
   Перевірити що `useEffect([state.phase])` правильно оновлює `fraudResult` state.
   
2. **Portfolio result panel** — Backend повертає `sharpe_ratio`, `expected_return`, `risk_score`, `optimal_allocation`. Відобразити DonutChart по алокаціях.

3. **Risk Assessment result panel** — Backend повертає `var_95`, `cvar_99`, `risk_score`, `risk_category`. Відобразити GaugeArc.

4. **CompetitiveEdge footer** — "vs Bloomberg Terminal ($25K/seat/yr): O(1) real-time vs batch overnight"

5. **Analytics tab** — SparkLine по history items (compute_ms)

6. **Error handling** — якщо бекенд повертає `422 Validation Error` (наприклад n_transactions поза межами) — показати user-friendly повідомлення.

**Backend endpoints:** `/finance/fraud`, `/finance/portfolio`, `/finance/risk` — всі зареєстровані  
**Складність:** Середня  
**Оцінка часу:** 1 сесія

---

### СЕСІЯ 35 — `/logistics` — Підключення результатів

**Мета:** Logistics модуль повністю робочий end-to-end.

**Конкретні задачі:**

1. **Route Optimization result** — Backend повертає `total_distance_km`, `total_duration_h`, `route_quality_score`, `time_saved_pct`, `waypoints_count`. Відобразити:
   - Статистичні картки
   - BarChart по waypoints
   - "vs SAP TM" competitive edge

2. **Fleet Optimization result** — Backend повертає `vehicles_optimized`, `total_cost_saved`, `fuel_efficiency_gain`, `delivery_success_rate`.

3. **Demand Forecast result** — Backend повертає `forecast_accuracy_pct`, `predicted_demand`, `confidence_interval`.

4. **MapPin quick templates** — Швидкі шаблони для тестування (Kyiv → Lviv → Odessa, EU distribution, etc.)

5. **Analytics tab** — GaugeArc для `route_quality_score`, SparkLine для history

6. **History tab** — переконатись що `useHistory` зберігає logistics results

**Backend endpoints:** `/logistics/route`, `/logistics/fleet`, `/logistics/forecast` — всі зареєстровані  
**Складність:** Середня  
**Оцінка часу:** 1 сесія

---

### СЕСІЯ 36 — `/chemistry` — 6 операцій end-to-end

**Мета:** Всі 6 операцій Chemistry модуля працюють та відображають результати.

**Конкретні задачі:**

1. **VQE result** — `ground_state_energy_hartree`, `iterations`, `converged` → красива картка
2. **Bond Analysis result** — `bond_length_angstrom`, `dissociation_energy_kcal` → з порівнянням до DB
3. **Reaction Kinetics result** — `activation_energy_kcal`, `rate_constant`, `half_life_s` → Arrhenius table
4. **Protein Folding result** — `alpha_helix_pct`, `beta_sheet_pct`, `confidence` → Donut chart
5. **Reaction ΔH result** — `delta_h_kcal`, `delta_h_kj`, `exothermic` → кольорові картки (red=exothermic, blue=endothermic)
6. **Mol. Properties result** — `mean_electronegativity`, `en_difference`, `polarity_index` → таблиця
7. **Download button** — вже реалізований через `handleDownload()`, перевірити що всі поля включені
8. **CompetitiveEdge** — "vs Schrödinger ($50K/yr): 42ms vs 1-2 days"

**Особливість:** Операції VQE та Bond вже мають повний `ResultPanel`. Потрібно перевірити Kinetics, Folding, Reaction, MolProps.  
**Backend endpoint:** `POST /api/v1/chemistry` з полем `operation`  
**Складність:** Висока (6 різних result shapes)  
**Оцінка часу:** 1 сесія

---

### СЕСІЯ 37 — `/sovereign` — 3 операції + Sovereign Kit UI

**Мета:** Sovereign Kit сторінка повністю функціональна та виглядає на рівні Defense.

**Конкретні задачі:**

1. **Threat Assessment result** — `threat_level`, `threat_score`, `lattice_determinant`, `eu_ai_act_certified`:
   - Колір рівня загрози (red/orange/yellow/green)
   - Lattice det = "4D Lattice Sovereign Proof"

2. **Kit Provisioning result** — `kit_id`, `components: {puf_enabled, aqpu_initialized, spi_ring_nodes, coalition_agents}`, `provisioning_time_ms`, `sha256_proof`:
   - Checklist компонентів
   - SHA-256 proof display (truncated + copy button)

3. **SPI Ring Simulation result** — `ring_size`, `mission_type`, consensus_achieved`, `certainty`:
   - Topology visualization (простий SVG кільця нод)

4. **Sovereign Mode badge** — `sovereign_mode: true` → prominent amber/red badge
   
5. **Competitive edge** — "vs Palantir Gotham ($1M+/yr): air-gap sovereign, $5 chip"

6. **NATO/ЗСУ styling** — акцент на military/defense кольорах (slate + red + amber)

**Backend endpoints:** `/sovereign/assess`, `/sovereign/kit/provision`, `/sovereign/ring/simulate`  
**Складність:** Середня-висока  
**Оцінка часу:** 1 сесія

---

### СЕСІЯ 38 — `/settings` Compute Engine tab + preferences persistence

**Мета:** Compute Engine tab повністю синхронізований з backend; preferences зберігаються.

**Конкретні задачі:**

1. **Compute Engine tab** — endpoint `GET /api/v1/engine-settings` існує:
   - Завантажити поточний режим при монтуванні
   - `PUT /api/v1/engine-settings` для збереження
   - Показати поточний active engine + mode override
   - Override priority chain (header > pref > tier > poincaré) — пояснювальна секція
   - Кнопка Reset to Auto

2. **Preferences persistence** — `app/api/settings/preferences/route.ts` використовує `Map<userId, prefs>`:
   - Замінити на API calls до backend: `GET /api/v1/auth/me` (profile) + `GET /api/v1/settings/preferences`
   - Якщо endpoint `/settings/preferences` не існує — додати до backend (в `/api/routes/settings.py`)
   - Або зберігати в localStorage + синхронізувати при вході

**Складність:** Середня  
**Оцінка часу:** 1 сесія

---

### СЕСІЯ 39 — `/uit` — UIT Circuit Synthesis

**Мета:** UIT модуль повністю функціональний.

**Конкретні задачі:**

1. **Аудит поточного стану** — перевірити які саме виклики є/відсутні
2. **Підключити** `POST /api/v1/uit/synthesize`:
   - Параметри: domain, target_property, constraints (list), iterations
   - Результат: `optimized_params`, `gradient_norm`, `convergence_iterations`, `eu_ai_act_certified`
3. **Benchmark tab** — `POST /api/v1/uit/benchmark`: показати speedup vs traditional
4. **Capabilities tab** — `GET /api/v1/uit/capabilities`
5. **5 domains** в UI: pharma, materials, chemical, defense, energy
6. **Result display** — Convergence chart (SparkLine по iteration), G_q formula display

**Backend endpoint:** `POST /api/v1/uit/synthesize` (вже реалізовано в `api/routes/uit.py`)  
**Складність:** Середня  
**Оцінка часу:** 1 сесія

---

### СЕСІЯ 40 — `/climate` та `/tools` — Audit & Fix

**Мета:** Climate prediction + Math Tools повністю функціональні.

**Climate page задачі:**

1. Аудит: `GET/POST /api/v1/climate/*` → які endpoints існують?
2. Підключити real API або задокументувати як coming soon
3. Привести до стандарту dark UI

**Tools page задачі:**

1. Poincaré disk calculator — `POST /api/v1/optimize` з малою кількістю qubits → відобразити R(N), zone, quality
2. Ricci curvature + Riemann tensor — якщо немає backend endpoint → pure TypeScript math (ці обчислення прості)
3. Привести до стандарту

**Складність:** Низька-середня  
**Оцінка часу:** 1 сесія (обидві сторінки)

---

### СЕСІЯ 41 — `/federated` — Federated Network

**Мета:** Federated AQPU Network управляється через веб-інтерфейс.

**Конкретні задачі:**

1. Аудит backend: `api/routes/federated_network.py` — `GET /federated/nodes`, `POST /federated/nodes/register`, `POST /federated/compute`, `GET /federated/topology`, `GET /federated/stats`
2. Node list + status table
3. Register new node form
4. Topology visualization (SVG граф)
5. Network stats (total computations, consensus rate)

**Складність:** Середня  
**Оцінка часу:** 1 сесія

---

### СЕСІЯ 42 — Admin Panel доопрацювання

**Мета:** Admin panel повністю функціональна.

**Конкретні задачі:**

1. **Admin Settings** — замінити in-memory object на `GET/PUT /api/v1/admin/settings` (backend вже має endpoint)
2. **Restart Engine button** — `POST /api/v1/admin/restart-engine` або просто reload через health check
3. **CSV Export** (Revenue page) — download as Blob
4. **Admin Jobs** — перевірити API wiring
5. **Admin Charity** — 60% allocation display
6. **Admin AI Training stats** — `GET /api/v1/admin/ai/statistics`

**Складність:** Середня  
**Оцінка часу:** 1 сесія

---

### СЕСІЯ 43 — Cleanup + TypeScript Fixes

**Мета:** Чиста кодова база, нуль TS помилок у production коді.

**Конкретні задачі:**

1. **Видалити `_dashboard-backup/`** — 28 дублікатних файлів, гальмують збірку
2. **TypeScript** — виправити помилки в `tests/unit/api/*.test.ts` (`unknown` type casts, `role` prop)
3. **`process.env.NODE_ENV`** — мутація в тестах (використати `jest.replaceProperty` або `vi.stubEnv`)
4. **`app/api/admin/settings`** — замінити in-memory `Map` на proper storage
5. **Race condition** в `api-client.ts` `_isRedirecting` — mutex pattern
6. **Docker build** — перевірити що без `_dashboard-backup` збірка швидша

**Складність:** Низька-середня  
**Оцінка часу:** 1 сесія

---

## Зведена таблиця сесій

| Сесія | Сторінка | Тип роботи | Пріоритет |
|-------|---------|------------|-----------|
| 33 | `/monitoring` | Редизайн + URL fix | ✅ DONE (2026-05-16) |
| 34 | `/finance` | Result display wiring | ✅ DONE (2026-05-16) |
| 35 | `/logistics` | Result display wiring | ✅ DONE (2026-05-16) |
| 36 | `/chemistry` | 6 ops result display | ✅ DONE (2026-05-16) |
| 37 | `/sovereign` | 3 ops + Sovereign Kit UI | 🟠 ВИСОКА |
| 38 | `/settings` Compute Engine + preferences | Persistence fix | 🟡 СЕРЕДНЯ |
| 39 | `/uit` | Full wiring | 🟡 СЕРЕДНЯ |
| 40 | `/climate` + `/tools` | Audit + fix | 🟡 СЕРЕДНЯ |
| 41 | `/federated` | Network management UI | 🟡 СЕРЕДНЯ |
| 42 | Admin panel | Complete admin | 🟡 СЕРЕДНЯ |
| 43 | Cleanup + TypeScript | Code quality | 🔵 НИЗЬКА |

**Загалом: 11 сесій** для повної відповідності стандартам.

---

## Технічний стандарт для кожної сторінки

Кожна індустріальна сторінка повинна мати:

```
✅ ModuleLayout wrapper (title, subtitle, accentColor, icon, badge, stats, tabs)
✅ PipelineProgress (Compute → Verify → Certify) при запуску
✅ VerificationBadge (certainty%, transport, cert_id)
✅ Result panel з усіма полями з backend response
✅ Analytics tab (MiniChart: SparkLine/BarChart/GaugeArc)
✅ History tab (useHistory hook)
✅ Quick Templates tab (3-5 preset inputs)
✅ Competitive Edge footer (vs конкурент + ціна)
✅ Error state (user-friendly message + retry button)
✅ Download button (JSON/TXT report)
✅ Dark mode (всі class= з dark: variants)
✅ ARIA roles (aria-live, aria-label, role="status")
```

---

## Перевірочний список перед Docker push

```bash
# TypeScript compile check:
cd web-platform && npx tsc --noEmit

# Build test:
npm run build

# Smoke test (після rebuild):
curl http://localhost:3000/finance → HTTP 200
curl http://localhost:3000/monitoring → HTTP 200

# API wiring test:
POST /api/v1/finance/fraud → response має поля fraud_rate_pct, quantum_engine
POST /api/v1/logistics/route → response має total_distance_km, route_quality_score
POST /api/v1/chemistry → response має amplitude, quantum_engine
```

---

## Примітки до реалізації

- **apiClient baseURL** = `/api/v1` — всі виклики без префіксу `api/v1`
- **usePipeline hook** — не чіпати, він правильний і перевірений
- **useHistory hook** — `module` параметр має збігатись з backend (`chemistry`, `finance`, тощо)
- **New components** — не створювати нові компоненти якщо є готові (`MiniChart`, `PipelineProgress`)
- **Dark mode** — використовувати `dark:` TailwindCSS variants, не CSS variables
- **AGENTS.md** попереджає: Next.js 16 має breaking changes — читати `node_modules/next/dist/docs/` перед змінами в routing

---

*RealityForge Ω-7 MAXIMA — A.B.S.O.L.U.T.E. Web Platform*  
*Аудит: 2026-05-15 | Статус: план затверджено, реалізація починається з сесії 33*
