# ENGINEERING_GUIDE.md — Практичне керівництво (розробка + DevOps)

Один порядок дій для кожного агента й розробника. Без варіантів:
кожна задача проходить ті самі 8 кроків у тій самій послідовності.
Правила, на яких він стоїть, — `docs/RULES.md` (П1–П6).

Усі команди — з кореня `D:\A.B.S.O.L.U.T.E`, у Git Bash.

---

## Крок 0. Середовище (на початку кожної сесії)

```bash
export PYTHONIOENCODING=utf-8 TEST_MODE=true
PY=.venv/Scripts/python.exe          # тільки цей інтерпретатор
git status --short && git branch --show-current
docker ps --format '{{.Names}} {{.Status}}'
```

Чужі незакомічені зміни не чіпати. Лише медицина/фарма (`CLAUDE.md`).

## Крок 1. Факти, а не припущення

```bash
grep -rn "<ключове слово задачі>" core api engines medicine-portal/app --include=*.py --include=*.ts*
grep -n "<ключове слово>" docs/ISSUES_JOURNAL.md audit/findings/K.md
```

Читати реальний код і запускати його. Докстрінг, назва файлу чи стара
нотатка — не доказ.

## Крок 2. Корінь і клас

Записати три рядки (у журнал, крок 7):

```
Клас:    <яка категорія проблеми>
Корінь:  <чому це взагалі стало можливим>
Зона:    <усі місця того ж класу — результат grep по всьому дереву>
```

## Крок 3. Запобіжник — спершу тест

Написати тест, що **падає** на поточному коді й ловить увесь клас, а не
один випадок. Запустити — переконатись, що червоний.

```bash
$PY -m pytest tests/unit/test_<тема>.py -q --tb=short
```

Тут же — базовий прогін повного набору (команда 5.3), вивід зберегти:
це еталон «що падало до мене».

## Крок 4. Фікс механізму, потім усієї зони

Виправити те, що породжує проблему, потім кожне місце зі списку «Зона».
Без латок `if error: return`. Формула ядра й файли з
`core/CORE_FREEZE_CERTIFICATE.md` — лише з дозволу Винахідника.

## Крок 5. Перевірка — завжди однаковий набір

```bash
# 5.1 тест-запобіжник і суміжні тести — зелені
$PY -m pytest tests/unit/test_<тема>.py -q --tb=short

# 5.2 ядро не зрушило (секунди; запускати завжди)
$PY scripts/verify_core_freeze.py && $PY scripts/verify_paper_spec.py && \
  $PY scripts/verify_paper09_tables.py && $PY scripts/run_i8_consensus.py

# 5.3 повний юніт-набір (preflight — ISS-105: без Docker 2 год прогону марні)
$PY scripts/test_preflight.py && $PY -m pytest tests/unit/ tests/performance/test_speed.py \
  --ignore=tests/unit/test_quantum_autograd.py --ignore=tests/unit/test_aqinn.py -q --tb=line

# 5.4 живий сервіс (перезбирати той, що змінювався: api / web / holomisha)
docker compose up -d --build api
curl -s localhost:8000/health

# 5.5 фронтенд
cd medicine-portal && npx tsc --noEmit && npm test && cd ..
```

Падіння, яких немає в базовому прогоні з кроку 3, — твоя регресія:
повернутись до кроку 4. Падіння з базового прогону — запис у журнал
(крок 7), не ігнор.

Готовність фіксується за 4 рівнями (`WORK_DISCIPLINE.md`): ядро · API ·
SDK/CLI · UI. Писати, які саме перевірено.

## Крок 6. Числа — тільки з умовами

Будь-яка цифра продуктивності в коді, звіті чи коміті — з рядком умов:

```
AC/батарея · режим Windows · P/E-ядро · пакет N · режим q≤53 / q>53
```

Еталон Rust 1.21B / WASM ~135M / Python ~24M відтворюється лише на AC +
«Найкраща продуктивність» + P-ядро. Упалий чи обірваний запуск —
FAILED/TIMEOUT з причиною, не результат.

## Крок 7. Журнал

Кожна знахідка (виправлена чи ні) — запис у `docs/ISSUES_JOURNAL.md`
(медицина — ще й `audit/findings/K.md`):

```
### <✅ FIXED | 🔴 OPEN | 🟡 OPEN | ℹ️ INFO> — ISS-<наступний номер>
**Назва:** <що>
**Де:** <файл:рядок / функція>
**Відтворення:** <точна команда і що вона показує>
**Корінь / клас:** <з кроку 2>
**Ризик:** <рівень + на що впливає>
**Статус / верифікація:** <тест-запобіжник, числа до/після>
```

## Крок 8. Коміт

```bash
git diff --stat -- <свої файли>
git add <свої файли>                 # ніколи git add -A
git commit -m "<fix|feat|docs>(<scope>): <що і чому>"
```

Коміт — лише на прохання Винахідника; push — лише на окреме пряме
прохання. Один коміт = одна задача (фікс + тест + журнал разом).

---

## DevOps: стандартні операції

| Операція | Команда |
|---|---|
| Перезбірка Rust (.pyd) | `cd core/native_extension && VIRTUAL_ENV="D:\A.B.S.O.L.U.T.E\.venv" ../../.venv/Scripts/python.exe -m maturin develop --release --target x86_64-pc-windows-msvc && cp ../../.venv/Lib/site-packages/omega_core_native/omega_core_native.cp311-win_amd64.pyd ../../omega_core_native.pyd` |
| Перезбірка WASM | `cd core/omega_core_src && cargo build --target wasm32-unknown-unknown --release && cp target/wasm32-unknown-unknown/release/omega_core.wasm ../omega_core.wasm` |
| Після перезбірки ядра | Крок 5.2 + зняти виходи до/після й порівняти побітово; після дозволу Винахідника — `$PY scripts/verify_core_freeze.py --update --reason "<хто дозволив, ISS-id>" --sync` (оновлює маніфест і всі копії бінарників; ручне копіювання `.pyd`/`.wasm` заборонене) |
| Перезапуск сервісу | `docker compose up -d --build <api\|web\|holomisha>` |
| Порт не відповідає після `wsl --shutdown` | `docker restart <container>` |
| Docker «500 Internal Server Error» | `~/.wslconfig`: `memory=6GB`, `swap=2GB` → `wsl --shutdown` |
| Місце на диску | `docker builder prune -f` |
| Запобіжники перед комітом (ISS-104) | одноразово `git config core.hooksPath scripts/hooks`; вручну `bash scripts/hooks/pre-commit --all` (~30 с: freeze, paper spec, I8, реєстр журналу, AST-запобіжники). Не замінює крок 5.3 |
| Перед деплоєм | `$PY scripts/check_production_ready.py` + блокери в `docs/ROADMAP_PHASES.md` |

Контейнери: `absolute-api` :8000 · `absolute-web` (medicine-portal) :3000 ·
`absolute-web-platform` :3001 · `holomisha-api` :18001 · Postgres :5432 ·
Redis :6379.

---

## Заборонено завжди

- `git add -A`, `--force`, `--no-verify`, `reset --hard` без прохання.
- Друкувати чи змінювати секрети (`.env`, `*.key`), `UNLIMITED-TEST-KEY-DEV`.
- Абсолютні шляхи в коді (`D:\…`, `C:\Users\…`) — лише відносні від `__file__`.
- «verified»/«target»/«claimed» поряд зі свіжим виміром без звірки.
- Субагенти. Зміни поза медициною/фармою й поза цим репозиторієм.
