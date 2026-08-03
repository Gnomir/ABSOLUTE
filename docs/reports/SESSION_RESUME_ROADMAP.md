# SESSION RESUME ROADMAP — A.B.S.O.L.U.T.E.
**Автор:** Mironov Mykhailo Viktorovych | **Дата:** 15 травня 2026 | **Сесія:** 30

> **Призначення:** Цей файл — точка входу для наступного агента або сесії.
> Тут зафіксовано повний стан платформи, що саме зроблено, що не завершено,
> і що потрібно зробити далі — з прикладами коду, шляхами файлів та підказками.

---

## 🚦 ПОТОЧНИЙ СТАН (після сесії 30)

### Що ПРАЦЮЄ і ПРОТЕСТОВАНО
```
✅ API (FastAPI, порт 8000)       — 206 routes, healthy, усі lab/* ендпоінти активні
✅ Web (Next.js 16, порт 3000)    — /lab page = 200, мобільний sidebar, LicenseBanner
✅ 6 Docker контейнерів            — api, web, holomisha, redis, postgres, pgbouncer
✅ 2832 unit тести                — 0 failed, 13 skipped
✅ 10 MCP інструментів            — підключені через `claude mcp add aqoe`
✅ LabAssistantAgent              — manual/semi_auto/auto, 56 тестів
✅ Lab UI (/lab)                  — Chat + Auto Pipeline + Capabilities tabs
✅ Mobile sidebar                 — hamburger menu, overlay, close on route change
✅ LicenseBanner                  — amber banner коли немає license_key в localStorage
```

### Що ЗЛАМАНО / ПОТРЕБУЄ УВАГИ
```
⚠️  rate_limiter.py ВИПРАВЛЕНО в сесії 30 — але docker rebuild потрібен після будь-яких
    змін в api/ (команда: cd D:/A.B.S.O.L.U.T.E && docker compose build api && docker compose up -d api)

⚠️  ANTHROPIC_API_KEY не встановлено в .env — LabAssistantAgent використовує rule-based fallback
    Якщо встановити ключ → агент отримає реальну мову Claude (додати в .env та rebuild)

⚠️  /lab/auto/run таймаут 30s у мережевих запитах — при slow PubChem відповідях 
    може повернути error. Не критично для dev.
```

### Тест-ключі (dev only!)
```
STARTER-TEST-KEY-001     → starter, 250 qubits
PROF-TEST-KEY-002        → professional, 500 qubits
ENTERPRISE-TEST-KEY-003  → enterprise, 750 qubits
UNLIMITED-TEST-KEY-DEV   → unlimited, 1020 qubits  ← використовувати для тестів
```

---

## 🔥 ПРІОРИТЕТ 1 — КРИТИЧНО (наступна сесія)

### P1-A: API Error Feedback + Retry Button у всіх модулях

**Проблема:** Коли API повертає помилку (502, 503, timeout, 422), користувач бачить
порожній екран або незрозуміле повідомлення без можливості retry.

**Де зробити:** Усі 12 модулів (pharma, logistics, finance, government, defense,
chemistry, climate, energy, military, sovereign, coalition, uit) + /lab

**Рішення — новий компонент `ErrorRetry.tsx`:**
```typescript
// Створити: web-platform/components/module/ErrorRetry.tsx
'use client';
import { AlertCircle, RefreshCw } from 'lucide-react';

interface Props {
  error: string;
  onRetry?: () => void;
  className?: string;
}

export function ErrorRetry({ error, onRetry, className = '' }: Props) {
  if (!error) return null;
  return (
    <div className={`flex items-start gap-3 bg-red-900/20 border border-red-700 
                     rounded-xl p-4 ${className}`}>
      <AlertCircle className="w-5 h-5 text-red-400 flex-shrink-0 mt-0.5" />
      <div className="flex-1 min-w-0">
        <p className="text-sm font-semibold text-red-300 mb-1">Request failed</p>
        <p className="text-xs text-red-400 break-words">{error}</p>
      </div>
      {onRetry && (
        <button
          onClick={onRetry}
          className="flex items-center gap-1.5 text-xs font-medium text-red-300 
                     hover:text-red-100 border border-red-700 hover:border-red-500 
                     px-3 py-1.5 rounded-lg transition-all flex-shrink-0"
        >
          <RefreshCw className="w-3.5 h-3.5" />
          Retry
        </button>
      )}
    </div>
  );
}
```

**Використання в модулях:**
```typescript
// У кожному модулі — замінити блок помилки:
// РАНІШЕ:
{screenPipeline.state.error && (
  <div className="text-red-400">{screenPipeline.state.error}</div>
)}

// ТЕПЕР:
import { ErrorRetry } from '@/components/module/ErrorRetry';
<ErrorRetry 
  error={screenPipeline.state.error} 
  onRetry={() => { screenPipeline.reset(); runScreen(); }}
/>
```

**Файли для оновлення (у кожному):**
```
web-platform/app/(dashboard)/pharma/page.tsx      — screenPipeline + foldPipeline + vqePipeline
web-platform/app/(dashboard)/logistics/page.tsx   — routePipeline + fleetPipeline
web-platform/app/(dashboard)/finance/page.tsx     — portPipeline + fraudPipeline
web-platform/app/(dashboard)/government/page.tsx  — budgetPipeline + auditPipeline
web-platform/app/(dashboard)/defense/page.tsx     — threatPipeline + intelPipeline
web-platform/app/(dashboard)/chemistry/page.tsx   — vqePipeline + bondPipeline
web-platform/app/(dashboard)/lab/page.tsx         — error + sessionError (вже є, але без retry)
```

**ВАЖЛИВО:** Після змін — `docker compose build web && docker compose up -d web`

---

### P1-B: "Upgrade to Professional" Prompt

**Проблема:** Коли ліцензія не дозволяє операцію (tier занадто низький),
повертається HTTP 403 з `{"detail": "Insufficient tier: starter < professional"}`.
Зараз користувач бачить просто помилку. Потрібен UI-prompt з кнопкою upgrade.

**Рішення — новий компонент `UpgradePrompt.tsx`:**
```typescript
// Створити: web-platform/components/module/UpgradePrompt.tsx
'use client';
import { Lock, ArrowRight, Zap } from 'lucide-react';
import Link from 'next/link';

interface Props {
  requiredTier: string;
  currentTier?: string;
  featureName: string;
}

export function UpgradePrompt({ requiredTier, currentTier, featureName }: Props) {
  return (
    <div className="flex flex-col items-center gap-4 py-10 px-6 text-center 
                    bg-gradient-to-b from-amber-950/20 to-transparent 
                    border border-amber-700/30 rounded-xl">
      <div className="w-14 h-14 rounded-full bg-amber-500/10 border border-amber-500/30 
                      flex items-center justify-center">
        <Lock className="w-6 h-6 text-amber-400" />
      </div>
      <div>
        <p className="text-base font-bold text-gray-100 mb-1">{featureName}</p>
        <p className="text-sm text-gray-400">
          Requires <span className="text-amber-300 font-semibold capitalize">{requiredTier}</span> tier
          {currentTier && <> · You have <span className="text-gray-300 capitalize">{currentTier}</span></>}
        </p>
      </div>
      <div className="flex gap-3">
        <Link
          href="/billing"
          className="flex items-center gap-2 px-5 py-2.5 bg-amber-500 hover:bg-amber-400 
                     text-amber-950 font-bold text-sm rounded-lg transition-all"
        >
          <Zap className="w-4 h-4" />
          Upgrade Now
        </Link>
        <Link
          href="/license"
          className="flex items-center gap-2 px-5 py-2.5 border border-gray-600 
                     text-gray-300 hover:border-gray-400 text-sm rounded-lg transition-all"
        >
          Enter License Key <ArrowRight className="w-4 h-4" />
        </Link>
      </div>
      <p className="text-xs text-gray-600">
        Publication Pack €49 · Professional $299/mo · Enterprise $999/mo
      </p>
    </div>
  );
}
```

**Логіка вилову 403 помилки (додати в usePipeline.ts або локально в кожному модулі):**
```typescript
// В функції run() модуля:
async function runScreen() {
  try {
    await screenPipeline.run(() => apiClient.post('/pharma/screen', params).then(r => r.data), opts);
  } catch (err: any) {
    if (err?.response?.status === 403) {
      setUpgradeNeeded({ required: err.response.data.required_tier ?? 'professional' });
    }
  }
}
// У JSX:
{upgradeNeeded && <UpgradePrompt requiredTier={upgradeNeeded.required} featureName="Drug Screening" />}
```

---

### P1-C: Onboarding Wizard — повний перезапис

**Поточний стан:** `/onboarding/page.tsx` показує SDK guide + license setup.
Це статична сторінка, не інтерактивний wizard.

**Що потрібно:** 5-крокова інтерактивна послідовність:

```
Крок 1: Вітання     → "Ласкаво просимо до A.B.S.O.L.U.T.E."
         Форма: ім'я, роль (researcher/engineer/business), інститут/компанія

Крок 2: License     → Введіть ключ або "get trial key" → POST /auth/register-trial
         Підказка: показати тест-ключ для demo режиму

Крок 3: Live Demo   → Запустити один AQOE compute прямо в wizard
         endpoint: POST /optimize {"engine":"general","qubit_count":100,"locations":[[0.5,0.5]]}
         Показати результат: amplitude + engine + computation_time_ms

Крок 4: Choose Path → Яка задача цікавить? (drug/logistics/finance/defense/lab)
         Redirect до відповідного модуля + пояснення

Крок 5: Done        → Кнопка "Відкрити Dashboard" → /dashboard
```

**Файл:** `web-platform/app/(dashboard)/onboarding/page.tsx` — повний перезапис

```typescript
// Приклад структури:
const STEPS = ['welcome', 'license', 'demo', 'path', 'done'] as const;
type Step = typeof STEPS[number];

export default function OnboardingPage() {
  const [step, setStep] = useState<Step>('welcome');
  const [formData, setFormData] = useState({ name: '', role: 'researcher', org: '' });
  const [licenseKey, setLicenseKey] = useState('');
  const [demoResult, setDemoResult] = useState<DemoResult | null>(null);
  
  const progress = (STEPS.indexOf(step) / (STEPS.length - 1)) * 100;
  
  return (
    <div className="max-w-2xl mx-auto py-10">
      {/* Progress bar */}
      <div className="w-full h-1 bg-gray-800 rounded-full mb-8">
        <div className="h-1 bg-violet-500 rounded-full transition-all duration-500" 
             style={{ width: `${progress}%` }} />
      </div>
      {step === 'welcome' && <WelcomeStep onNext={(data) => { setFormData(data); setStep('license'); }} />}
      {step === 'license' && <LicenseStep onNext={(key) => { setLicenseKey(key); setStep('demo'); }} />}
      {step === 'demo'    && <DemoStep   onNext={(res) => { setDemoResult(res); setStep('path'); }} />}
      {step === 'path'    && <PathStep   onNext={() => setStep('done')} />}
      {step === 'done'    && <DoneStep   />}
    </div>
  );
}
```

---

## 📋 ПРІОРИТЕТ 2 — ВАЖЛИВО (2-3 сесії)

### P2-A: Quick Start Templates на ВСІХ модулях

**Стан:** Pharma має templates. Logistics, Finance, Government, Defense, Chemistry — НЕ мають.

**Патерн:** (вже реалізовано в pharma, повторити у всіх)
```typescript
// Приклад для logistics/page.tsx:
const ROUTE_TEMPLATES = [
  { label: 'Kyiv → Kharkiv', locations: [{lat:50.45,lon:30.52},{lat:50.00,lon:36.23}] },
  { label: 'Supply chain 5 cities', locations: UKRAINE_CITIES_5 },
  { label: 'EU logistics 10 nodes', locations: EU_LOGISTICS_10 },
];

// У RouteTab JSX:
<div className="flex flex-wrap gap-2 mb-4">
  {ROUTE_TEMPLATES.map(t => (
    <button key={t.label} onClick={() => setLocations(t.locations)}
      className="text-xs px-3 py-1.5 rounded-full border border-gray-700 
                 text-gray-400 hover:border-amber-500 hover:text-amber-300 transition-all">
      {t.label}
    </button>
  ))}
</div>
```

**Файли:** logistics, finance, government, defense, chemistry, climate, energy, military pages.

---

### P2-B: Usage Quota Notification (80% Warning)

**Де:** `web-platform/components/LicenseBanner.tsx` або окремий `QuotaBanner.tsx`

**Логіка:** Fetch `/api/v1/license/usage` → якщо `used_pct >= 80` → показати banner

```typescript
// web-platform/components/QuotaBanner.tsx
'use client';
import { useState, useEffect } from 'react';
import { AlertTriangle, ArrowRight } from 'lucide-react';
import Link from 'next/link';
import apiClient from '@/lib/api-client';

export function QuotaBanner() {
  const [quota, setQuota] = useState<{ used: number; total: number } | null>(null);

  useEffect(() => {
    apiClient.get('/license/usage')
      .then(r => {
        const d = r.data;
        if (d.qubits_used !== undefined && d.qubit_limit !== undefined) {
          setQuota({ used: d.qubits_used, total: d.qubit_limit });
        }
      })
      .catch(() => {});
  }, []);

  if (!quota) return null;
  const pct = (quota.used / quota.total) * 100;
  if (pct < 80) return null;

  return (
    <div className="w-full bg-orange-950/80 border-b border-orange-700/60 
                    px-4 py-2 flex items-center justify-between gap-4">
      <div className="flex items-center gap-2">
        <AlertTriangle className="w-4 h-4 text-orange-400 flex-shrink-0" />
        <p className="text-sm text-orange-200">
          <span className="font-bold">{pct.toFixed(0)}% quota used</span>
          {' '}— {quota.used.toLocaleString()} / {quota.total.toLocaleString()} qubits
        </p>
      </div>
      <Link href="/billing" 
            className="text-xs font-bold text-orange-900 bg-orange-400 
                       hover:bg-orange-300 px-3 py-1.5 rounded-lg transition-colors">
        Upgrade <ArrowRight className="w-3 h-3 inline ml-1" />
      </Link>
    </div>
  );
}
```

**Підключення:** Додати `<QuotaBanner />` у `layout.tsx` після `<LicenseBanner />`.

---

### P2-C: Lab Page — History Tab

**Стан:** Lab Chat не зберігає сесії в PostgreSQL history.

**Що треба:** Після завершення сесії або auto/run — зберегти у /history через `useHistory`:
```typescript
// В lab/page.tsx — AutoTab:
import { useHistory } from '@/hooks/useHistory';
// ...
const history = useHistory('lab');

// Після успішного auto pipeline:
if (result.status === 'completed') {
  await history.save({
    operation: 'auto_pipeline',
    label: goal.slice(0, 80),
    result: { steps_completed: result.steps_completed, report_preview: result.report?.slice(0, 200) },
    cert_id: result.certificate_id,
    verified: !!result.certificate_id,
  });
}
```

**Також:** Додати History tab у ModuleLayout:
```typescript
// В lab/page.tsx:
<ModuleLayout
  ...
  historyModule="lab"   // ← додати це поле
  tabs={[...existingTabs]}
/>
```

---

### P2-D: Dashboard Home — Live Stats

**Стан:** `/dashboard/page.tsx` — перевірити що показує. Потрібні live stats:
- Загальна кількість compute jobs
- Останній benchmark результат (Rust/WASM ops/sec)
- Активні сесії Lab Assistant
- Остання EU AI Act сертифікація

**API endpoints:**
```
GET /api/v1/compute/jobs?limit=1000      → total count
GET /api/v1/benchmark/specs              → engine metrics (public)
GET /api/v1/benchmark/history?limit=1   → last run
GET /api/v1/compliance/domains           → certification count
```

---

### P2-E: Lab Page — Session History Persistence

**Проблема:** Сесії Lab Chat зберігаються тільки в пам'яті (`_SESSIONS: Dict`).
При перезапуску API — всі сесії втрачаються.

**Рішення:** Зберігати сесії в Redis з TTL 24h:
```python
# api/utils/lab_agent.py — функції get_session/create_session
from core.redis_cache import get_cache

def _session_key(session_id: str) -> str:
    return f"lab_session:{session_id}"

def create_session(mode: AgentMode, user_level: UserLevel) -> AgentSession:
    session = AgentSession(mode=mode, user_level=user_level)
    _SESSIONS[session.session_id] = session  # keep in-memory
    # Persist to Redis
    try:
        cache = get_cache()
        cache.set(_session_key(session.session_id), 
                  json.dumps(session.to_dict()), ttl=86400)
    except Exception:
        pass
    return session
```

Потрібно додати `to_dict()` / `from_dict()` до `AgentSession`.

---

## 🗺 ПРІОРИТЕТ 3 — СТРАТЕГІЧНЕ (наступні 2-4 тижні)

### P3-A: Перші Клієнти — НАН України та КПІ

**Дія користувача:**
```
Листи: obukhivua@gmail.com → відповідальним особам

НАН України (Відділення хімії):
  Контакт: https://www.nas.gov.ua/UA/Pages/default.aspx
  Пропозиція: Lab-Trial (90 днів безкоштовно) + Publication Pack €49

КПІ (Кафедра хімічної технології):
  Контакт: https://chmtech.kpi.ua
  Пропозиція: Студентський план + демо сесія
```

**Технічна підготовка (агент може зробити):**
- Листи-шаблони готові? Якщо ні — агент генерує PDF/Word брошуру
- Створити demo ключ з терміном дії 90 днів: `python scripts/create_trial_key.py`
- Перевірити `/api/v1/demo/sovereign-kit` endpoint (Defense Demo Package)

---

### P3-B: MCP Server — Реєстрація на modelcontextprotocol.io

**Дія користувача:** Зайти на https://modelcontextprotocol.io/registry та зареєструвати сервер.

**Підготовка (агент може зробити):**
```bash
# Перевірити mcp_server/server.py — чи є правильний manifest
# Поточні 10 інструментів:
# aqoe_compute, pubchem_search, pubchem_similar, pharma_screen,
# vqe_calculate, optimize_logistics, optimize_finance, 
# certify_result, holomisha_verify, aqoe_benchmark

# Тест-запуск:
$env:TEST_MODE="true"
python mcp_server/server.py
# Очікуємо: 10 tools registered, stdio transport ready
```

**README для registry (якщо не існує):**
```markdown
# AQOE MCP Server — A.B.S.O.L.U.T.E.
Quantum-classical O(1) computing tools for Claude Code.
- `aqoe_compute` — amplitude computation (363M ops/sec)
- `pubchem_search` — search 115M compounds
- `pharma_screen` — drug screening 1M compounds in 42ms
- `certify_result` — EU AI Act Article 9 SHA-256 certificate
```

---

### P3-C: Publication Pack — PDF Generator

**Що потрібно:** Коли auto_pipeline завершується → генерувати PDF звіт.

**Бекенд:**
```python
# api/routes/lab_assistant.py — POST /lab/report/pdf
from reportlab.pdfgen import canvas  # або fpdf2
# Input: certificate_id + report markdown
# Output: PDF файл з:
#   - Заголовок: "AQOE Research Report"
#   - Metadata: дата, рівень впевненості, двигун
#   - Тіло: report (markdown → plain text)
#   - Footer: EU AI Act certificate hash + QR код

@router.post("/lab/report/pdf")
async def generate_pdf_report(cert_id: str, report: str):
    # Повертає StreamingResponse з application/pdf
    pass
```

**Фронтенд (в AutoTab lab/page.tsx):**
```typescript
// Додати кнопку Download PDF після result
{result?.certificate_id && (
  <button onClick={() => downloadPDF(result.certificate_id, result.report)}
    className="flex items-center gap-2 px-4 py-2 border border-gray-600 
               text-gray-300 hover:border-emerald-500 hover:text-emerald-300 
               text-sm rounded-lg transition-all">
    <Download className="w-4 h-4" />
    Download PDF Report (Publication Pack)
  </button>
)}
```

---

### P3-D: Blockchain NFT Certificates (Polygon)

**Стан:** Код готовий у `api/routes/blockchain.py`. Потрібні credentials.

**Дія користувача:**
```
1. Зареєструватись на https://polygon.technology
2. Отримати POLYGON_RPC_URL (Alchemy або Infura)
3. Отримати POLYGON_PRIVATE_KEY (wallet)
4. Задеплоїти LICENSE_REGISTRY_CONTRACT (Solidity)
5. Додати в .env та rebuild
```

**Перевірка готовності:**
```bash
python -c "from api.routes.blockchain import router; print('OK')"
# Якщо OK — код готовий, потрібні тільки credentials
```

---

## 🛠 ТЕХНІЧНІ ДОВГИ (виправити при нагоді)

### TD-1: ANTHROPIC_API_KEY не встановлено
```
Стан: LabAssistantAgent використовує rule-based fallback
Рішення: Додати ANTHROPIC_API_KEY= в .env → rebuild api
Ефект: Реальні відповіді Claude замість шаблонних
```

### TD-2: /lab/auto/run timeout занадто короткий
```python
# api/routes/lab_assistant.py — рядок ~90:
# ЗАРАЗ: timeout=30s (implicit)
# ТРЕБА: timeout=60s для PubChem + AlphaFold + AQOE pipeline

@router.post("/lab/auto/run")
async def run_auto_pipeline(request: AutoRunRequest, ...):
    # Додати asyncio.wait_for з 60s таймаутом
    result = await asyncio.wait_for(
        auto_pipeline(request.goal, request.user_level),
        timeout=60.0
    )
```

### TD-3: Stale .pyc після змін
```powershell
# Якщо тести ведуть себе дивно або зависають:
Get-ChildItem -Recurse -Filter "__pycache__" | Remove-Item -Recurse -Force
Get-ChildItem -Recurse -Filter "*.pyc" | Remove-Item -Force
```

### TD-4: Holomisha в Docker — CERTAINTY може бути 0.0
```
Якщо POST /synergy/verify-architecture повертає certainty=0.0:
1. Перевірити: docker compose logs holomisha --tail=20
2. Якщо "HMAC token invalid" — перевірити INTER_SERVICE_SECRET в .env
3. Reload: docker compose restart holomisha api
```

### TD-5: Web TypeError в existing modules
```
Деякі модулі (military, sovereign) можуть мати TypeScript помилки
після змін у Sidebar (onClose prop).

Перевірити:
cd D:/A.B.S.O.L.U.T.E/web-platform
npx tsc --noEmit 2>&1 | head -50

Типові помилки:
- "Property X does not exist on type Y" → додати в interface
- "Type A is not assignable to type B" → додати type assertion або cast
```

---

## 📁 КРИТИЧНО ВАЖЛИВІ ФАЙЛИ (завжди читати першим)

```
CLAUDE.md                          ← головний контекст + стан всіх сесій
DIRECTOR_HANDBOOK.md               ← щоденні команди + архітектура + endpoints
SESSION_RESUME_ROADMAP.md          ← ЦЕЙ ФАЙЛ — точка входу

api/utils/lab_agent.py             ← LabAssistantAgent (3 режими, 6 prompts, tool defs)
api/routes/lab_assistant.py        ← 7 HTTP endpoints /lab/*
api/middleware/rate_limiter.py     ← виправлений _init_backend() (сесія 30)
web-platform/app/(dashboard)/lab/page.tsx ← Lab UI (Chat + Auto + Capabilities)
web-platform/components/Sidebar.tsx       ← навігація (з Lab entry)
web-platform/app/(dashboard)/layout.tsx   ← mobile sidebar + LicenseBanner
web-platform/components/LicenseBanner.tsx ← новий компонент (сесія 30)
mcp_server/server.py               ← MCP (10 інструментів)
mcp_server/_api.py                 ← HTTP bridge → localhost:8000
```

---

## ⚡ КОМАНДИ ВІДНОВЛЕННЯ СИСТЕМИ

```powershell
# 1. Перевірка стану
docker compose ps
curl http://localhost:8000/health

# 2. API не стартує після змін в api/
$env:PYTHONIOENCODING="utf-8"
cd D:/A.B.S.O.L.U.T.E
docker compose build api && docker compose up -d api
sleep 10
docker compose logs api --tail=20

# 3. Web не стартує після змін в web-platform/
docker compose build web && docker compose up -d web

# 4. Запустити тести (перевірити що нічого не зламано)
$env:TEST_MODE="true"; $env:PYTHONIOENCODING="utf-8"
python -m pytest tests/unit/test_lab_assistant.py tests/unit/test_pharma_lookup.py `
  tests/unit/test_alphafold_client.py tests/unit/test_pharma_chem.py `
  tests/unit/test_synergy_bridge.py tests/unit/test_compliance.py `
  tests/unit/test_industry_modules.py tests/unit/test_benchmark.py `
  --tb=short -q

# 5. Перевірка /lab endpoints вручну
curl -H "X-License-Key: UNLIMITED-TEST-KEY-DEV" \
     http://localhost:8000/api/v1/lab/capabilities
     
# 6. MCP сервер (перевірити підключення)
claude mcp list   # Очікуємо: ✓ Connected — aqoe
```

---

## 🎯 НАСТУПНІ 3 КОНКРЕТНІ ЗАДАЧІ (черговість виконання)

### ЗАДАЧА 1 (1 сесія) — ErrorRetry компонент у всіх модулях
```
1. Створити: web-platform/components/module/ErrorRetry.tsx (код вище)
2. Оновити: pharma, logistics, finance, government, defense, chemistry
3. Оновити: lab/page.tsx (ChatTab і AutoTab)
4. Rebuild web: docker compose build web && docker compose up -d web
5. Smoke test: навмисно ввести неправильний ключ → побачити error + retry кнопку
```

### ЗАДАЧА 2 (1 сесія) — Onboarding Wizard (5 кроків)
```
1. Перезаписати: web-platform/app/(dashboard)/onboarding/page.tsx
2. Структура: welcome → license → demo → path → done
3. Demo крок: POST /optimize {"engine":"general","qubit_count":100,...} → показати результат
4. Path крок: вибір з 6 варіантів → redirect відповідного модуля
5. Rebuild + test: http://localhost:3000/onboarding
```

### ЗАДАЧА 3 (1 сесія) — QuotaBanner + Lab History Tab
```
1. Створити: web-platform/components/QuotaBanner.tsx (код вище)
2. Підключити: layout.tsx після LicenseBanner
3. Додати historyModule="lab" в ModuleLayout у lab/page.tsx
4. Додати збереження в history після auto_pipeline
5. Rebuild + smoke test
```

---

## 📊 МЕТРИКИ ГОТОВНОСТІ ПЛАТФОРМИ

| Компонент | Готовність | Примітка |
|-----------|-----------|---------|
| API + всі endpoints | ✅ 100% | 206 routes, healthy |
| Web — pharma, logistics, finance | ✅ 95% | потрібен retry button |
| Web — /lab | ✅ 90% | потрібен history tab |
| Web — government, defense, chemistry | ✅ 85% | потрібен retry + templates |
| Web — climate, energy, military | ✅ 75% | перевірити completeness |
| Web — sovereign, coalition | ✅ 70% | перевірити |
| Web — onboarding | ⚠️ 40% | потрібен повний перезапис |
| Mobile UX | ✅ 85% | hamburger done; tablet layout OK |
| MCP server | ✅ 100% | 10 tools, registered user scope |
| Docker infra | ✅ 100% | 6 containers healthy |
| Tests | ✅ 100% | 2832 passed |
| Перші клієнти | ⏳ 0% | user action needed |
| Publication Pack PDF | ⏳ 0% | P3-C above |
| Blockchain NFT | ⏳ 0% | needs user credentials |

**Загальна готовність MVP: ~85%**

---

## 💡 ІДЕЇ ДЛЯ МАЙБУТНІХ СЕСІЙ (low priority але цінні)

1. **Dark/Light mode toggle** — в header layout.tsx; `next-themes` вже в package.json
2. **Search across modules** — глобальний пошук в header (Ctrl+K shortcut)
3. **Notification center** — bell icon в header, список подій (jobs completed, certs issued)
4. **Lab Chat export** — кнопка "Export conversation as Markdown"  
5. **Molecule 3D viewer** — інтеграція з `3Dmol.js` або `NGL viewer` для AlphaFold структур
6. **SMILES structure renderer** — `rdkit-js` або `@rdkit/rdkit` для SMILES → 2D зображення
7. **Real-time SSE for auto_pipeline** — замість polling, stream кроки виконання
8. **Keyboard shortcuts** — Ctrl+Enter у всіх input формах (вже є в /lab chat)
9. **Copy to clipboard** — всі certificate IDs, JSON results
10. **Share result** — унікальний URL для кожного сертифіката (pub: /cert/{id})

---

*Документ оновлено: 15 травня 2026, сесія 30*  
*Автор: Mironov Mykhailo Viktorovych | obukhivua@gmail.com*  
*Classification: INTERNAL — не публікувати без дозволу*
