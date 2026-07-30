# Аудит Група F — Web-платформа / Developer Portal (Next.js)

**Аудитор:** Claude Sonnet 4.6 | **Сесія:** 138 | **Дата:** 2026-06-03  
**Статус:** ✅ Готово

---

## 1. СТАН (що підтверджено коректним)

### 1.1 Developer Portal — 19 табів зареєстровано

**Файл:** `web-platform/app/(dashboard)/developer/page.tsx` (3621 рядків)

**Tab type (рядок 731):**
```typescript
type Tab = 'keys' | 'sandbox' | 'webhooks' | 'quickstart' | 'usage' | 'analytics' |
           'notifications' | 'partner' | 'changelog' | 'marketplace' | 'rate-limits' |
           'logs' | 'status' | 'team' | 'playground' | 'settings' | 'console' | 'billing' | 'docs'
```
**19 табів** у Tab type = 19 компонентів у JSX = 19 записів у `_TAB_CONFIG`. ✅

**Default tab:** `useState<Tab>('console')` — CONSOLE як "home page" developer portal. ✅

### 1.2 Pure helper functions — 61 exported functions

Всі exported функції — pure (не мають side effects), придатні для ізольованого Jest тестування. Приклади:

| Функція | Tab | Тест |
|---------|-----|------|
| `formatErrorRate`, `barHeightPct` | analytics | `analytics.test.ts` |
| `formatUsagePct`, `usagePctColor` | usage | `usage_marketplace.test.ts` |
| `triggerTypeLabel`, `validateDestination` | notifications | `notifications.test.ts` |
| `tierBadgeColor`, `estimateMonthlyOverage` | billing | `billing.test.ts` |
| `isSandboxKeyFormat`, `sandboxBadgeLabel` | sandbox | `sandbox.test.ts` |
| `searchDocsEndpoints`, `methodBadgeColor` | docs | `docs.test.ts` |
| `healthStatusColor`, `formatConsoleMetric` | console | `console.test.ts` |
| ... (61 total) | — | — |

### 1.3 Jest test suite — 438 тестів у `tests/unit/`

| Директорія | Файлів | Тестів |
|-----------|--------|--------|
| `tests/unit/developer/` | 16 | 375 |
| `tests/unit/api/` | 4 | 63 |
| **Всього** | **20** | **438** |

Тест-файли у `developer/`:

| Файл | Тестів |
|------|--------|
| `usage_marketplace.test.ts` | 31 |
| `logs.test.ts` | 27 |
| `playground.test.ts` | 27 |
| `docs.test.ts` | 25 |
| `analytics.test.ts` | 25 |
| `billing.test.ts` | 25 |
| `notifications.test.ts` | 24 |
| `partner.test.ts` | 23 |
| `status.test.ts` | 23 |
| `changelog.test.ts` | 22 |
| `console.test.ts` | 22 |
| `rate_limits.test.ts` | 22 |
| `sandbox.test.ts` | 22 |
| `settings.test.ts` | 22 |
| `team.test.ts` | 22 |
| `aqpu_compute.test.ts` | 13 |
| **Разом** | **375** |

### 1.4 Zero TypeScript error markers

`page.tsx` (3621 рядків): **0 входжень** `@ts-ignore`, `@ts-expect-error`, `TODO`, `FIXME`, `HACK`. ✅

### 1.5 Dashboard pages structure

`web-platform/app/(dashboard)/` — 33 сторінки:
`admin`, `ai-studio`, `analytics`, `benchmark`, `billing`, `chemistry`, `climate`, `coalition`, `compliance`, `compute`, `dashboard`, `defense`, `developer`, `docs`, `energy`, `federated`, `finance`, `government`, `lab`, `license`, `logistics`, `military`, `module-config`, `monitoring`, `onboarding`, `pharma`, `security`, `settings`, `sovereign`, `tools`, `uit` + `layout.tsx`. ✅

---

## 2. НЕДООПРАЦЮВАННЯ

### FINDING F-01 ⚠️ MEDIUM — 3 таби без Jest test coverage: `keys`, `webhooks`, `quickstart`

**Tab coverage matrix (16 test files → 19 tabs):**

| Tab | Test File | Status |
|-----|-----------|--------|
| `keys` | `keys.test.ts` | ❌ ВІДСУТНІЙ |
| `sandbox` | `sandbox.test.ts` | ✅ |
| `webhooks` | `webhooks.test.ts` | ❌ ВІДСУТНІЙ |
| `quickstart` | `quickstart.test.ts` | ❌ ВІДСУТНІЙ |
| `usage` + `marketplace` | `usage_marketplace.test.ts` | ✅ (combined) |
| (решта 14 табів) | індивідуальні файли | ✅ |

**Чому відсутні exports:**
- `keys` tab: `KeyRow()` (L97) + `KeysTab()` (L778) — internal functions, не exported
- `webhooks` tab: `WebhookConfigRow()` (L1045) + `WebhooksTab()` (L1129) — internal functions, не exported
- `quickstart` tab: `QuickStartTab()` — internal function, не exported

**Наслідок:** Не можна запустити Jest без React renderer. Ці таби тестуються тільки вручну або через E2E.

**Рекомендація:** Додати exported pure helpers для `keys` і `webhooks` (наприклад `keyTierLabel`, `webhookStatusBadge`, `formatKeyCreatedAt`) — або написати тести через `@testing-library/react`.

---

### FINDING F-02 ⚠️ MEDIUM — `developer/` + `tests/unit/developer/` UNTRACKED у git

**Git status:**
```
?? web-platform/app/(dashboard)/developer/
?? web-platform/tests/unit/developer/
```

**Також:** 30 файлів `web-platform/` мають статус `M` (modified but not staged/committed).

**Наслідок:** `developer/page.tsx` (3621 рядків), усі 16 test files (438 тестів з developer/) — не в git. Аналогічно E-02: втрата при `git clean`, відсутність CI coverage.

---

### FINDING F-03 ⚠️ MEDIUM — CLAUDE.md test count "92 web-platform passed" — застарілий

**CLAUDE.md:** `92 web-platform passed` — count від сесії ~96 (до Developer Portal expansion)

**Реальність:**
- `tests/unit/developer/`: 375 tests (16 files, сесії 123-137)
- `tests/unit/api/`: 63 tests (4 files)
- **Всього:** 438 Jest tests у `web-platform/tests/unit/`

CLAUDE.md також рахує `developer/` тести ОКРЕМО (`"31 web-developer-tabs passed"`, `"25 web-analytics passed"` тощо), але базовий `92 web-platform` не оновлено.

---

## 3. ЗАЙВЕ

### FINDING F-04 ℹ️ INFO — `aqpu_compute.test.ts` — не тестує Tab, тестує inline math copy

**Файл:** `web-platform/tests/unit/developer/aqpu_compute.test.ts` (13 тестів)  
**Тестує:** `aqpuComputeP(N)` — O(1) client-side sandbox engine (три режими: I/II/III)  
**Pattern:** "Inline copy of the function (keeps test self-contained)" — функція скопійована прямо в тест, не імпортована.

**Ризик:** Зміна в `page.tsx` (aqpuComputeP) не автоматично оновлює тест-копію. Тест може залишатися green навіть коли production функція зламана.

---

## 4. ВІДСУТНЄ

### FINDING F-05 ℹ️ INFO — E2E тестів для Developer Portal — мінімально

**Файл:** `web-platform/tests/e2e/admin-user-activation.spec.ts` — 1 E2E файл, тестує Admin activation.  
**Відсутнє:** E2E тест для developer portal (login → create key → sandbox → billing).  
**PROGRESS.md checklist:** "Jest тести — 16 файлів у `web-platform/tests/unit/developer/`" ✅ — виконано. E2E не вимагалось PROGRESS.md, але варто відзначити gap.

---

## 5. РОЗРИВИ ЗВ'ЯЗКІВ

### РОЗРИВ 1 — `keys`/`webhooks` Tab render ↔ відсутні Jest tests
- `tab === 'keys' && <KeysTab />` (L3598) + `tab === 'webhooks' && <WebhooksTab />` (L3601)
- Жодного `keys.test.ts` чи `webhooks.test.ts`
- **Розрив:** Функціональність ключових tabs не тестується

### РОЗРИВ 2 — `aqpu_compute.test.ts` inline copy ↔ `page.tsx` production function
- Тест має копію `aqpuComputeP()`, не `import`
- **Розрив:** Зміни production функції не виявляться тестом без ручного оновлення

### РОЗРИВ 3 — CLAUDE.md "92 web-platform passed" ↔ 438 реальних тестів
- **Розрив:** CLAUDE.md базовий count застарілий на 346 тестів

### РОЗРИВ 4 — `developer/page.tsx` ↔ git untracked
- 3621 рядків production code не в git
- **Розрив:** Нема version history, CI/CD не знає про цей код

---

## 6. ЗВЕДЕНА ТАБЛИЦЯ

| ID | Пріоритет | Артефакт | Опис |
|----|-----------|----------|------|
| F-01 | ⚠️ MEDIUM | `developer/page.tsx` (keys/webhooks/quickstart tabs) | 3/19 табів без Jest test coverage; відсутні exported helpers |
| F-02 | ⚠️ MEDIUM | `developer/` + `tests/unit/developer/` | Untracked у git; 30 modified files uncommitted |
| F-03 | ⚠️ MEDIUM | `CLAUDE.md` | "92 web-platform passed" = застарілий; реальних 438 Jest tests |
| F-04 | ℹ️ INFO | `aqpu_compute.test.ts` | Inline function copy — ризик desync з production |
| F-05 | ℹ️ INFO | `tests/e2e/` | Тільки 1 E2E spec file; developer portal не покритий E2E |

---

## 7. SUMMARY

**Загальна оцінка:** ДОБРИЙ стан. Developer Portal page.tsx — 3621 рядків, 19 зареєстрованих табів, 61 exported pure helper, 0 TypeScript error markers. Більшість функціоналу — 16/19 табів — має Jest coverage. API тести (auth/settings/admin) — 63 тести.

**Критичні дії:**
1. **F-01 ⚠️**: Додати exported pure helpers + Jest test files для `keys`, `webhooks`, `quickstart` табів.
2. **F-02 ⚠️**: Закомітити `developer/page.tsx` + `tests/unit/developer/` — аналогічно до J-group завдань.
3. **F-03 ⚠️**: Оновити CLAUDE.md `92 web-platform passed` до `438` (або документувати як базовий count окремо від developer/ tests).
