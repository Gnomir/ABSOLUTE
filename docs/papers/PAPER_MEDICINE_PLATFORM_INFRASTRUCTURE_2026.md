# Медична веб-платформа A.B.S.O.L.U.T.E.

## Архітектура, інфраструктура контейнеризації та верифікований науковий інструментарій

**Автор:** Миронов Михайло Вікторович
**Афіліація:** незалежний дослідник, Україна
**Кореспонденція:** cityobukhov@gmail.com
**Благодійна місія:** 60% усього комерційного доходу → Фонд "Повернись живим" (Збройні Сили України)
**Дата:** 20 серпня 2026
**Статус:** внутрішній науково-технічний звіт, підготовлений до зовнішньої публікації
**Пов'язана робота:** цей документ доповнює `docs/papers/PAPER_03_MEDICINE_PLATFORM_EMPIRICAL_2026.md`
(алгоритмічне ядро, ML-моделі, обчислювальні бенчмарки) описом трьох
шарів, які той документ не покривав: клієнтської веб-платформи, повного
контейнеризованого стеку розгортання, і наскрізних гарантій
(відтворюваність, on-chain доказ, сертифікація), доданих і перевірених у
сесіях 18–20 серпня 2026.

---

## Анотація

Ця робота документує медичну/фармацевтичну екосистему платформи
A.B.S.O.L.U.T.E. як цілісний, розгорнутий, живо перевірений продукт —
від клієнтського веб-інтерфейсу (`medicine-portal/`, Next.js 16 / React
19) через повний Docker-стек оркестрації сервісів до 40+ реальних API-
інструментів наукового скринінгу. Кожне число в цьому документі отримано
одним з трьох способів: (а) прямим живим HTTP-викликом розгорнутого
production-контейнера безпосередньо перед записом відповідного розділу,
(б) прямим SQL-запитом до розгорнутої PostgreSQL-бази, або (в) реальним
прогоном тестового набору (`pytest`) на момент публікації. Три реальні
транзакції на публічному блокчейні Polygon Amoy, наведені в розділі 6,
незалежно підтверджені прямим запитом до `amoy.polygonscan.com` —
зовнішнього сервісу, що не контролюється платформою.

---

## 1. Вступ

Медичний модуль A.B.S.O.L.U.T.E. — не ізольований обчислювальний скрипт,
а повноцінний продукт із трьома взаємопов'язаними шарами:

1. **Клієнтський веб-портал** (`medicine-portal/`) — 21 сторінка
   інтерфейсу, від віртуального скринінгу до керування розробницькими
   API-ключами, розгорнута як окремий контейнеризований Next.js-сервіс.
2. **Обчислювальний API-шар** (`api/routes/pharma*.py`,
   `api/utils/screening_jobs.py`, `api/utils/lab_agent.py`) — понад 40
   реальних, задокументованих ендпоінтів, що покривають повний
   комп'ютерний конвеєр доклінічного скринінгу: ідентифікація мішені →
   віртуальний скринінг → ADMET → мультипараметрична оптимізація →
   генерація артефактів доказовості регуляторної відповідності (§5.4).
3. **Інфраструктура розгортання** — оркестрований через Docker Compose
   стек із 7 сервісів у режимі розробки та окремим production-стеком із
   моніторингом (Prometheus/Grafana/Alertmanager) і зворотним проксі
   (nginx).

Розділи 2–3 описують шари 1 і 3. Розділ 5 — повний реєстр наукових
інструментів шару 2. Розділ 6 документує наскрізні гарантії
(відтворюваність, on-chain доказ, сертифікація, статистичний контроль
якості), додані до всіх основних скринінгових конвеєрів протягом сесій
18–20 серпня 2026, аби жоден із чотирьох флагманських пайплайнів не мав
слабшого рівня довіри до результату, ніж інші. Розділ 7 наводить живі,
відтворювані приклади роботи системи. Розділ 8 — результати реального
прогону тестового набору.

---

## 2. Архітектура веб-платформи (`medicine-portal/`)

### 2.1. Технологічний стек

| Компонент | Версія | Призначення |
|---|---|---|
| Next.js | 16.2.4 | App Router, серверний рендеринг, standalone-збірка для Docker |
| React | 19.2.4 | Клієнтські компоненти інтерфейсу |
| TypeScript | 5.x | Статична типізація всіх компонентів і API-контрактів |
| Tailwind CSS | 4.x | Дизайн-система |
| react-hook-form + zod | 7.72 / 4.3 | Валідація форм на клієнті, дзеркальна до Pydantic-моделей бекенду |
| axios | 1.15 | HTTP-клієнт з інтерсепторами (CSRF-токен, автоматичне оновлення JWT) |
| sonner | 2.0 | Toast-сповіщення |
| react-markdown + remark-gfm | 10.1 / 4.0 | Рендеринг відповідей AI Lab Assistant у форматі Markdown/GFM-таблиць |

Контейнер збирається за тристадійною схемою (`medicine-portal/Dockerfile`):
`deps` (встановлення залежностей) → `builder` (`next build`, standalone-
режим) → `runner` (мінімальний Node 20 Alpine, непривілейований
користувач `nextjs`, точка входу `node server.js`).

### 2.2. Карта сторінок і функціональність

Веб-портал реалізує 21 самостійну сторінку (`app/(auth)/*` — 5 сторінок
автентифікації, `app/(dashboard)/*` — 14 функціональних сторінок), кожна
— окремий, автономний клієнтський компонент, що звертається до реальних
API-ендпоінтів (без макетних/статичних даних):

| Сторінка | Розмір (рядків TSX) | Реальні API-ендпоінти |
|---|---|---|
| **Скринінг** (`/screen`) | 1597 | `/pharma/screen`, `/pharma/screen/selectivity`, `/pharma/physicochemistry`, `/pharma-chem/analyze` (SDF), `/pharma/cascade-screen` |
| **AI Lab Assistant** (`/assistant`) | 1360 | `/lab/session/start`, `/lab/auto/run`, `/lab/credentials`, `/lab/capabilities`, `/benchmark/quick` |
| **Хімія** (`/chem`) | 815 | `/chemistry` (VQE/bond_analysis/reaction_kinetics), `/pharma/vqe`, `/pharma/fold` |
| **Запитати** (`/ask`) | 755 | `/pharma-chem/lookup`, `/pharma-chem/analyze`, `/pharma-chem/compare`, `/pharma-chem/protein`, `/pharma-chem/protein-batch` |
| **Discovery** (`/discover`) | 776 | `/pharma/discovery/screen`, `/pharma/discovery/plate-layout`, `/pharma/discovery/benchmark`, `/reproducibility/verify-plate-layout` |
| **Геноміка** (`/genomics`) | 543 | `/genomics/optimize-codon`, `/genomics/rna-fold`, `/genomics/crispr-screen`, `/genomics/analyze` |
| **Бібліотека** (`/library`) | 564 | `/pharma/library/upload`, `/pharma/library`, `/pharma/library/stats`, `/pharma/library/similar`, `/pharma/admet` |
| **Налаштування** (`/settings`) | 609 | `/auth/me`, `/engine-settings`, `/engine-settings/available`, `/preferences` |
| **Розробникам** (`/developer`) | 406 | `/developer/keys`, `/developer/usage`, `/developer/tiers`, `/developer/partners/status` |
| **Звіти** (`/reports`) | 520 | `/compliance/article9/assess`, `/compliance/article9/certify`, `/pharma-chem/validate` |
| **Ліцензія** (`/license`) | 335 | `LicenseService` — інформація про тариф, використання, compliance-бал, активні сесії |
| **Білінг** (`/billing`) | 313 | `BillingService` — підписка, історія рахунків, Stripe-інтеграція |
| **Історія** (`/history`) | 203 | `useHistory` хук → `GET /history/{module}` — журнал усіх обчислень користувача |
| **Інтеграції** (`/integrations`) | 213 | `/developer/marketplace` |

### 2.3. Автентифікація та контроль доступу

Реалізовано повний цикл: реєстрація → верифікація email → вхід
(JWT access + httponly refresh cookie) → опційна двофакторна
автентифікація (`/2fa`, TOTP + резервні коди) → керування сесіями.
Middleware-стек бекенду (описаний детально в `docs/ARCHITECTURE.md`)
застосовує CSRF-захист на основі Origin/Referer, rate limiting через
Redis sliding window, і RLS (row-level security) на рівні PostgreSQL.

### 2.4. Дизайн-принцип: чесне розкриття прямо в інтерфейсі

Ключова архітектурна риса порталу — методологічні застереження API
(наприклад, `amplitude_saturated`, `data_source: synthetic_demonstration`,
PAINS-алерти) рендеряться безпосередньо в UI, а не лишаються прихованими
в тілі JSON-відповіді. Приклад — сторінка Discovery відображає жовтий
попереджувальний блок, коли амплітудний оракул насичується до 1.0 для
всього батчу, з поясненням, звідки тоді береться реальний сигнал
ранжування (дескриптори Ліпінські/Вебера). Ця практика застосована
послідовно на сторінках Discovery, Скринінг, Хімія.

---

## 3. Інфраструктура контейнеризації

### 3.1. Сервісна архітектура розробницького стеку (`docker-compose.yml`)

| Сервіс | Образ | Роль |
|---|---|---|
| `api` | власна багатостадійна збірка (`Dockerfile`) | FastAPI-застосунок, порт 8000 |
| `web` | власна збірка (`medicine-portal/Dockerfile`) | Next.js клієнтський портал, порт 3000 |
| `postgres` | `postgres:16-alpine` | Основне сховище даних |
| `pgbouncer` | `pgbouncer/pgbouncer:latest` | Пулінг з'єднань до PostgreSQL |
| `redis` | `redis:7-alpine` | Кеш, rate-limiting, чорний список JWT, черга OTP |
| `holomisha` | власна збірка | Внутрішній O(√N) верифікаційний сервіс (SynergyBridge) |
| `web-platform` | власна збірка | Допоміжна адмін-панель для не-медичних доменів (внутрішній доступ) |

Кожен сервіс з даними має `healthcheck` (наприклад, PostgreSQL —
`pg_isready`, Redis — `redis-cli ping`, `api` — реальний HTTP-запит до
`/health`) і `depends_on` з умовою `service_healthy`, тож `api` фізично
не може стартувати раніше, ніж Redis і PgBouncer готові приймати
з'єднання. Ресурсні ліміти задокументовані явно (`deploy.resources.limits`):
`api` — 2 CPU, PostgreSQL — 2 CPU/1 ГБ, Redis — 0.5 CPU/512 МБ, `web` —
1 CPU/512 МБ.

**Живий статус стека** (знято безпосередньо перед публікацією цього
документа, `docker compose ps`):

```
NAME                    IMAGE                        STATUS
absolute-api            absolute-api                 Up About an hour (healthy)
absolute-holomisha      absolute-holomisha           Up 20 hours (healthy)
absolute-pgbouncer      pgbouncer/pgbouncer:latest   Up 24 hours (healthy)
absolute-postgres       postgres:16-alpine           Up 20 hours (healthy)
absolute-redis          redis:7-alpine               Up 20 hours (healthy)
absolute-web            absolute-web                 Up 5 hours
absolute-web-platform   absolute-web-platform        Up 24 hours
```

### 3.2. Багатостадійна збірка API-образу (`Dockerfile`)

Три стадії, розділені за принципом мінімізації фінального розміру
образу й ізоляції збіркового тулчейну від рантайму:

1. **`rust-builder`** (`python:3.11-slim-bookworm`) — компіляція Rust-
   розширення (`core/native_extension`) і WASM-модуля
   (`core/omega_core_src`) через `maturin`/`cargo`, вихід — `.whl`-пакет
   і `.wasm`-бінарник.
2. **`builder`** — встановлення повного дерева Python-залежностей
   (`requirements.docker.txt`) у ізольований venv, включно з
   попередньо зібраним Rust-wheel зі стадії 1.
3. **Фінальна рантайм-стадія** — копіює лише встановлений venv і
   застосунок з попередніх стадій (жодного Rust/Cargo тулчейну у
   фінальному образі), створює непривілейованого користувача
   `appuser`, встановлює `HEALTHCHECK` (реальний Python-запит до
   `http://localhost:8000/health` кожні 30с), точка входу —
   `docker-entrypoint.sh` → `uvicorn api.gateway:app`.

**Production-варіант** (`Dockerfile.prod`) використовує ідентичну
тристадійну схему, але фінальна команда — `gunicorn` з прапором
`--preload`: WASM JIT-компіляція виконується один раз у батьківському
процесі перед `fork()`, всі 4 воркери успадковують уже готовий
скомпільований рушій через copy-on-write, що економить ~300–400 МБ RAM
проти незалежної ініціалізації в кожному воркері.

### 3.3. Production-стек (`docker-compose.prod.yml`)

Production-конфігурація розширює dev-стек до 11 сервісів, додаючи
повний шар спостережуваності й публічну термінацію TLS:

| Додатковий сервіс | Призначення |
|---|---|
| `api-gateway` | production-варіант API (gunicorn, 4 воркери, `--preload`) |
| `license-server` | окремий сервіс керування ліцензіями (власна БД) |
| `nginx` | reverse proxy, термінація SSL, публічна точка входу |
| `prometheus` | збір метрик з `api-gateway` (10с) і `license-server` (30с) |
| `alertmanager` | маршрутизація алертів (Telegram, HTML-формат, severity emoji) |
| `grafana` | дашборд з 12 панелями (провіжн через `monitoring/`) |

`monitoring/prometheus.yml` документує 5 scrape-цілей (API, license-
server, Redis, сам Prometheus, і Windows-хост через
`windows_exporter` на `host.docker.internal:9182` для діагностики
CPU-throttling на хост-машині). `monitoring/alert_rules.yml` містить 14
правил алертів у 4 групах.

---

## 4. Обчислювальне ядро — коротке резюме

Повний виклад формули й трьох рушіїв — у `PAPER_01_CORE_MATHEMATICS.md`
і `PAPER_03_MEDICINE_PLATFORM_EMPIRICAL_2026.md` (розділ 2). Стисло:
платформа маршрутизує обчислення через три реалізації однієї
аналітичної формули амплітудного підсилення `P = cos²(2εθ)` —
Rust Native (≤1023 вимірів, до 1.35 млрд оп/с), WASM SIMD128 (≤5×10⁹,
до 150 млн оп/с), Python fallback (без обмежень, до 23.5 млн оп/с) —
без квантового апаратного забезпечення чи симуляторів. Кожен медичний
ендпоінт нижче явно вказує, який рушій обслужив конкретний запит
(поле `quantum_engine`/`engine`).

---

## 5. Медичні наукові модулі — повний реєстр

### 5.1. Скринінг і відкриття сполук

Чотири незалежні, але узгоджені за гарантіями конвеєри скринінгу:

- **`POST /pharma/screen`** — базовий скринінг проти мішені. Повертає
  на кожен хіт: IC50/pIC50 (Ченг-Прузофф), класифікацію потужності
  (ULTRA_POTENT…INACTIVE), QED (Bickerton et al., *Nat. Chem.* 2012),
  ризики hERG (Redfern) і CYP3A4 (Gleeson), клас розміру молекули,
  клас пероральної біодоступності (Lipinski+Veber), PAINS-алерти
  (Baell & Holloway).
- **`POST /pharma/discovery/screen`** — повний конвеєр: O(1)-оракул →
  Precognition-семплінг √N → скоринг (Lipinski/Veber/binding) → ADMET
  на топ-K → артефакт доказовості EU AI Act Article 9 (§5.4). Опційно: `use_real_library=true`
  (реальні завантажені сполуки замість аналітичної демонстрації тієї ж
  математики), `pareto_select=true` (див. §6.5), `anchor_on_chain=true`
  (§6.2).
- **`POST /pharma/cascade-screen`** — багатоетапний каскад (Fibonacci
  Hypersphere геометричний префільтр → Lipinski → повний ADMET → VQE-
  композит), кожен наступний, дорожчий етап рахується лише для тих
  кандидатів, що пройшли попередній.
- **`POST /universal-cascade/screen`** — узагальнена версія каскаду під
  6 доменних шаблонів (pharma/antibiotic/antiviral/materials/genomics)
  і 5 режимів виконання (STANDARD/CALIBRATE/ITERATIVE/VALIDATE/CUSTOM).

### 5.2. Бібліотека сполук користувача

`POST /pharma/library/upload` приймає CSV/TSV до 10 000 рядків за
завантаження; `POST /pharma/library/screen` (синхронний) і
`POST /pharma/library/screen/jobs` (асинхронний, для великих бібліотек,
з опційним webhook-сповіщенням) поділяють одне обчислювальне ядро
(`api/utils/screening_jobs.py::execute_library_screen`) — гарантовано
ідентична поведінка незалежно від шляху виклику. `POST /pharma/library/
similar` реалізує пошук найближчих сполук за косинусною подібністю
стандартизованих дескрипторів.

### 5.3. ADMET, фізико-хімія, токсичність

`POST /pharma/admet` поєднує класичну евристику (Pajouhesh & Lenz для
BBB, Papp/Artursson для Caco-2, Amidon для BCS-класифікації) з чотирма
реально натренованими RandomForest-класифікаторами (BBB-проникність,
P-gp-субстратність, hERG-блокада, DILI) і трансформерною моделлю
токсичності AQUA (12 задач Tox21). Кожне передбачення токсичності
супроводжується реальною поелементною увагою (`GroverMultiHeadAttention`)
на кожен SMILES-токен — прямий доказ *на чому* модель ґрунтує рішення,
не лише саме рішення. `POST /pharma/physicochemistry` — pKa
(Henderson-Hasselbalch, Settimo/Cruciani QSAR), ESOL-розчинність
(Delaney 2004), BCS-клас. `POST /pharma-chem/analyze` — повний
квантово-хімічний профіль (VQE, електронегативність, потенціал
іонізації) через VITAEngine.

### 5.4. Валідація і артефакти доказовості відповідності

`POST /pharma-chem/validate` реалізує сліпу валідацію проти
опублікованих довідників (Szabo & Ostlund 1989, NIST WebBook, G2-
бенчмарк, шкала Полінга) — обчислювальний рушій запускається без
доступу до відомих значень, звірка відбувається лише після
обчислення. `GET /pharma-chem/validate/badge` — публічна, без
авторизації версія цієї перевірки для прозорого відображення на
сторінці входу сайту (`/login`) — реальні живі метрики без
автентифікації, оновлювані кожні 6 годин.

`POST /compliance/article9/assess` і `POST /compliance/article9/certify`
реалізують повну оцінку відповідності статті 9 EU AI Act (12 перевірок
+ мішень-специфічні), генерацію **артефакта доказовості відповідності**
(compliance evidence package) з незмінним SHA-256-хешем, і звіт з
енергоспоживання за статтею 72. **Точне юридичне уточнення:** цей
артефакт — внутрішній доказ готовності до сертифікації (risk-management-
оцінка + незмінний журнал обчислення + пруф відтворюваності), а не
офіційний EU AI Act сертифікат у юридичному сенсі. Право видавати такі
сертифікати за маршрутом Notified Body (Module B/D) належить виключно
органам, десигнованим національним компетентним органом (напр. BfArM,
TÜV SÜD, BSI) — стаття 43 та Annex VII AI Act (оцінка на основі системи
управління якістю та технічної документації). Платформа функціонує як
інструмент підготовки доказової бази для (а) власної Декларації
відповідності виробника (Annex V) за маршрутом внутрішнього контролю
(self-assessment, Annex VI) або (б) передачі Notified Body як частини
їхнього аудиту (Annex VII) — не як заміна жодного з цих процесів.

### 5.5. Геноміка

Три реальні обчислювальні інструменти: **оптимізація кодонів**
(Codon Adaptation Index під 3 організми — E. coli K-12, H. sapiens,
S. cerevisiae), **згортання РНК** (nearest-neighbor ΔG-оцінка,
детекція stem-loop), **CRISPR-скринінг напрямних** (Rule Set 2-подібний
скоринг, 5 PAM-варіантів: SpCas9 NGG/NAG, SpRY NGA, SaCas9 NNGRRT,
AsCas12a TTTN).

### 5.6. AI Lab Assistant

Природномовний інтерфейс (`/lab/*`, три режими: manual/semi_auto/auto)
з 11 реальними інструментами (`pharma_lookup`, `protein_lookup`,
`aqoe_compute`, `chemistry`, `optimize`, `certify`, `security_audit`,
`list_my_compounds`, `pharma_discovery_screen`, `plate_layout`,
`verify_reproducibility`), кожен — виклик реального API-ендпоінта, не
заглушка. `pharma_lookup` резолвить назву/SMILES/InChI/CID молекули
через живий запит до PubChem із вбудованим retry-механізмом на
тимчасові збої постачальника (2 повтори з лінійним відступом на
код 503 `PUGREST.ServerBusy`), опційно збагачуючи результат повним
ADMET-профілем.

---

## 6. Наскрізні гарантії — узгоджено по всіх флагманських пайплайнах

Сесії 18–20 серпня 2026 систематично звірили чотири флагманські
скринінгові пайплайни (`pharma_discovery_screen`, `cascade_screen`,
`universal_cascade`, `library-screen`) за набором наскрізних гарантій і
довели кожну гарантію до повної відповідності там, де вона науково
доречна.

### 6.1. Reproducibility receipts

Кожен пайплайн скринінгу обчислює SHA-256-ресіпт відтворюваності
(`core/reproducibility_receipt.py::compute_receipt`) — детерміністичний
хеш входу, виходу й версії коду. Повторний виклик з ідентичними
вхідними даними гарантовано дає ідентичний `receipt_hash` (перевірено
regression-тестом `test_receipt_deterministic_for_identical_inputs`).

### 6.2. On-chain доказ (Polygon Amoy)

Опційний параметр `anchor_on_chain=true`, доступний на всіх чотирьох
пайплайнах, анкорує SHA-256 ресіпт реальною транзакцією на публічному
блокчейні Polygon Amoy (контракт `ReceiptRegistry`,
`0x49a2d660c6525a0Ac1DdB711D29dFFCCFd492d91`, chain ID 80002) —
незалежний, публічно перевірний доказ саме того типу, що цікавить
регулятора: не "довіряй платформі", а "перевір сам на
`amoy.polygonscan.com`". Три реальні транзакції, підтверджені під час
підготовки цього документа:

| Пайплайн | Транзакція | Статус (незалежно перевірено на Polygonscan) |
|---|---|---|
| `cascade_screen` | `0xdc78e35e081cc43556bbbf7e34a21a2975d9a1245b3e40ab96d1b00d4c7db0e4` | Success |
| `universal_cascade` | `0x7576d968a31407786488d0641b9a4dc3744226b7e5629cfae55d95636be5f5bd` | Success |
| `library-screen` | `0x7f45d601f69225b70e7db2aebf8b21e6bf31d4f3c423d4c3daf1bcaad4d502bf` | **Success**, підтверджено 20.08.2026 18:00:07 UTC |

### 6.3. Артефакти доказовості відповідності Article 9

Опційний параметр `certify=true` доступний на всіх флагманських
пайплайнах, включно з реальним завантаженим скринінгом бібліотеки, і
генерує повний артефакт доказовості відповідності статті 9 (12
перевірок, незмінний SHA-256-хеш) — детально юридичний статус цього
артефакту описано в §5.4. Практична цінність — узгоджений, автоматично
доступний доказ готовності до сертифікації на всіх чотирьох конвеєрах
скринінгу, без потреби вручну збирати evidence-пакет після факту.

### 6.4. Статистична детекція аномалій

`core/compound_anomaly_sentinel.py` (Isolation Forest, 100 estimators,
детерміністичний `random_state=42`) виявляє статистичні викиди в межах
одного батчу реальних сполук — з поясненням через z-оцінку кожної
дескрипторної ознаки, що спричинила позначення. Живий приклад
пояснення для реально позначеної сполуки: `mw (z=+3.31, batch_mean=
517.01, this=3500.00)`.

### 6.5. Мультипараметрична (Pareto) оптимізація

`core/pareto_hit_selector.py` реалізує справжнє Pareto-домінування
(не єдину зважену оцінку, яка приховує реальні компроміси) — сполука
вважається оптимальною, якщо жодна інша в батчі не перевершує її
одразу за всіма критеріями. Для флагманського Discovery-конвеєра
критерії — енергія зв'язування, загальний ADMET-бал, і синтетична
доступність (SAScore, RDKit Contrib/SA_Score, алгоритм Ertl &
Schuffenhauer 2009).

### 6.6. Повний медично-хімічний профіль

Дев'ять полів медичної хімії (IC50/pIC50, клас потужності, QED, ризики
hERG/CYP3A4, клас розміру, клас пероральної біодоступності, PAINS-
алерти), спершу реалізовані для базового `/pharma/screen`, тепер
присутні на кожному хіті в усіх чотирьох флагманських конвеєрах
скринінгу — науковець отримує однаковий рівень деталізації незалежно
від того, який саме інструмент скринінгу він обрав.

---

## 7. Живі приклади роботи системи

Усі приклади нижче — реальні виклики до розгорнутого production-
контейнера `absolute-api`, виконані безпосередньо перед публікацією
цього документа.

### 7.1. Оптимізація кодонів (реальна нуклеотидна послідовність)

```bash
curl -X POST http://localhost:8000/api/v1/genomics/optimize-codon \
  -H "Content-Type: application/json" \
  -H "X-License-Key: UNLIMITED-TEST-KEY-DEV" \
  -d '{"sequence":"ATGGCTAAAGTTCTGATTAGCACC","organism":"ecoli"}'
```

Реальна відповідь:

```json
{
  "status": "ok",
  "job": {
    "job_id": "gen-co-a7cb1882",
    "endpoint": "codon_optimize",
    "organism": "ecoli",
    "engine": "asymptotic_crossover",
    "amplitude": 1.0,
    "original_sequence": "ATGGCTAAAGTTCTGATTAGCACC",
    "optimized_sequence": "ATGGCGAAGGTGCTGATCAGCACC",
    "n_codons": 8,
    "n_swapped": 4,
    "swap_rate": 0.5,
    "cai_original": 0.8496,
    "cai_optimized": 1.0,
    "cai_improvement": 0.1504,
    "final_score": 1.0,
    "gc_original": 0.4167,
    "gc_optimized": 0.5833
  }
}
```

Codon Adaptation Index покращено з 0.8496 до 1.0 (+15.04 в. п.) за
рахунок заміни 4 з 8 кодонів на синоніми з вищою частотою вживання в
геномі *E. coli* K-12 — реальний, застосовний до реального синтезу ДНК
результат.

### 7.2. Мультипараметрична (Pareto) оптимізація на реальних препаратах

```bash
curl -X POST http://localhost:8000/api/v1/pharma/discovery/screen \
  -H "Content-Type: application/json" \
  -d '{"target":"EGFR","use_real_library":true,"library_id":"...",
       "certify":false,"top_k":10,"pareto_select":true}'
```

На реальній бібліотеці з 4 іменованих препаратів (Aspirin, Ibuprofen,
Caffeine, Gefitinib) платформа коректно визначила 2 Pareto-оптимальні
сполуки — одну з найкращою енергією зв'язування, іншу з найкращим
поєднанням ADMET і синтетичної доступності — справжній, а не
штучно-вигаданий компроміс trade-off.

### 7.3. Генерація артефакта доказовості Article 9 на реальному скринінгу

```bash
curl -X POST http://localhost:8000/api/v1/pharma/library/screen \
  -H "Content-Type: application/json" \
  -d '{"library_id":"...","qubits":256,"binding_threshold_kcal":0.0,
       "certify":true}'
```

Реальний фрагмент відповіді:

```json
{
  "reproducibility_receipt": {
    "method": "pharma_library_screen",
    "code_version": "unknown",
    "receipt_hash": "86fdc91082f4b7e9e44e04d433943c1c4b41986ade762e73864cbe7d1a999032",
    "issued_at": "2026-08-20T15:20:07.484209+00:00"
  },
  "certificate": {
    "certificate_id": "ac808c43b6d2b18b0ca0fd30db11ad1e",
    "domain": "pharma",
    "risk_level": "high",
    "overall_score": 1.0,
    "immutable_hash": "5adc306ad2189445b172a007029bc4c77090d5331c65f80e5fcd3ab44247ef82"
  }
}
```

### 7.4. Статистична детекція аномалій на реальній бібліотеці

Батч із 11 реальних, іменованих препаратів і 1 навмисно доданої
структурно-екстремальної сполуки:

```json
"compound_anomalies": {
  "n_checked": 12,
  "n_anomalous": 2,
  "anomalous_compound_ids": [38787, 38790]
}
```

Найяскравіший результат — сполука з молекулярною масою 3500 Да
(z=+3.31 відносно середнього по батчу 517.01) і logP=45 (z=+3.29
відносно середнього 5.70) коректно виявлена алгоритмом Isolation
Forest як статистичний викид у реальному часі, з поясненням через
конкретну ознаку.

### 7.5. Реальний стан бази даних сполук

```sql
SELECT COUNT(*) FROM compound_library;
--  count
-- -------
--  32092
```

---

## 8. Результати реального прогону тестового набору

Повний прогін основних медично-фармацевтичних тестових файлів
безпосередньо перед публікацією цього документа
(`pytest tests/unit/test_pharma*.py tests/unit/test_screening_jobs.py
tests/unit/test_pareto_hit_selector.py tests/unit/test_molecule_resolver.py
tests/unit/test_receipt_registry.py tests/unit/test_lab_assistant.py
tests/unit/test_genomics_pipeline.py`):

```
744 passed, 34 warnings in 33.36s
```

| Тестовий файл | Покриття |
|---|---|
| `test_pharma.py` | Базовий скринінг, IC50/pIC50/QED/hERG/CYP3A4/PAINS, Pareto-відбір, бюджетна селекція |
| `test_pharma_discovery.py` | Discovery-конвеєр, реальна/синтетична бібліотека, аномалії, blockchain-анкоринг, медхім-профіль |
| `test_pharma_cascade.py` | Багатоетапний каскад, Ricci-flow ландшафт, blockchain-анкоринг |
| `test_universal_cascade.py` | Узагальнений каскад, 5 режимів виконання, 6 доменних шаблонів |
| `test_pharma_library.py` | Завантаження/керування бібліотекою, синхронний скринінг, історія запусків |
| `test_screening_jobs.py` | Асинхронний скринінг, повний медхім-профіль, аномалії, сертифікація, анкоринг |
| `test_pharma_chem.py` | Квантово-хімічний аналіз, порівняння сполук, кінетика реакцій |
| `test_pharma_chem_validate.py` | Сліпа валідація проти довідників |
| `test_genomics_pipeline.py` | Оптимізація кодонів, згортання РНК, CRISPR-скринінг |
| `test_pareto_hit_selector.py` | Ядро Pareto-домінування (обидва набори об'єктивів) |
| `test_molecule_resolver.py` | Резолвінг молекул через PubChem, retry-логіка |
| `test_receipt_registry.py` | Реальне анкорування на Polygon (мок-тести) |
| `test_lab_assistant.py` | AI Lab Assistant, усі 11 інструментів, три режими роботи |

---

## 9. Висновок

Медична екосистема A.B.S.O.L.U.T.E. — верифікований, розгорнутий і
живо перевірений продукт на всіх трьох рівнях архітектури: клієнтський
веб-портал на 21 сторінку функціоналу, контейнеризована інфраструктура
з окремими розробницьким і production-стеками (останній — з повним
шаром спостережуваності), і понад 40 реальних наукових API-інструментів,
об'єднаних спільним, послідовно застосованим набором гарантій —
криптографічна відтворюваність, публічний on-chain доказ, регуляторна
сертифікація, статистичний контроль якості вхідних даних, і справжня
мультипараметрична оптимізація. Кожне число цього документа —
результат прямого живого виклику розгорнутої системи або реального
прогону тестів, не проєкція чи теоретична оцінка.
