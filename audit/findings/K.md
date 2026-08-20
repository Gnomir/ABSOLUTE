# Аудит Група K — Медична екосистема, продовження (живий журнал сесії)

**Аудитор:** Claude Sonnet 5 | **Дата:** 2026-08-20
**Статус:** 🔵 В РОБОТІ — цей файл оновлюється по ходу сесії, щоб роботу можна
було продовжити з точного місця (в т.ч. після розриву з'єднання).

Мета сесії (дослівно від партнера): "працюй не зупиняючись... інтегруй наш
унікальний інструмент для медичних регуляторів у сайт... роби усе що можеш".
Обсяг — лише медицина/фарма (`feedback_stay_in_scope`). Кожен знайдений баг
фікситься+деплоїться+перевіряється живо, не лише репортиться.

---

## Знайдено й виправлено

### K-01 — `screening_jobs`: історія запусків не читалась ✅ ЗРОБЛЕНО, задеплоєно, live-verified
Таблиця `screening_jobs` мала індекс `idx_screening_jobs_account (account_id,
created_at DESC)`, побудований під запит "мої минулі запуски" — жодного
ендпоінта, що його читав, не існувало.
- `api/utils/screening_jobs.py::list_jobs()` — нова функція
- `api/routes/pharma_library.py::GET /pharma/library/screen/jobs` — новий список-ендпоінт
- 6 нових тестів (81/81 у двох файлах проходять)
- Docker rebuild → deploy → живий цикл upload→job→з'явився в історії — підтверджено curl
- Коміт `0af1d3d`

### K-02 — Власна помилка в артефакті самовиправлена ✅
Артефакт "Медицина A.B.S.O.L.U.T.E." (claude.ai/code/artifact/e4b306e3-...)
спершу стверджував, що `pipeline_id` з `/pharma/discovery/screen` ніде не
персистується (grep шукав лише буквальну колонку в models.py/async_repo.py).
Живий тест (`POST /pharma/discovery/screen` → `GET /history/pharma`) показав:
персистується через `_persist_pharma_history()` → `module_results` →
`GET /history/{module}`, уже повний робочий фічесет (пагінація, delete, star).
Артефакт переопубліковано з чесним самовиправленням, "Фазу 2" знято.

### K-03 — Blockchain-анкоринг (реальний Polygon Amoy) відсутній на сайті ✅ КОД ГОТОВИЙ, деплой у процесі
Унікальний інструмент для регуляторів — `anchor_on_chain` опція на
`POST /pharma/discovery/screen` анкорує SHA-256 reproducibility_receipt
реальною транзакцією на Polygon Amoy (контракт
`0x49a2d660c6525a0Ac1DdB711D29dFFCCFd492d91`, chain 80002) — існував лише в
API, **нуль згадок у фронтенді** (`grep -rn anchor_on_chain|blockchain_anchor
medicine-portal/` = 0 збігів до цього фіксу).
- `medicine-portal/app/(dashboard)/discover/page.tsx`:
  - новий чекбокс "АНКОРУВАТИ В BLOCKCHAIN" поруч з EU AI Act сертифікатом
  - `blockchain_anchor` додано в тип `DiscoveryResponse`
  - новий панель-блок: посилання на `amoy.polygonscan.com/tx/{hash}` при успіху,
    чесна причина відмови при `anchored: false` (контракт недоступний/дублікат/помилка)
- **Статус:** код написано, `docker compose build web` запущено — див. нижче TODO.

### K-04 — Blockchain-анкоринг НІКОЛИ не міг спрацювати в задеплоєному API 🔴 КРИТИЧНО, фікс написано, деплой у процесі
Живо перевіряючи K-03 через реальний браузер, панель чесно показала:
"не заанкоровано — Receipt registry module unavailable: license_server
dependency not installed in this deployment." Розслідування (`docker exec
absolute-api python -c "from license_server.receipt_registry import ..."`)
виявило ДВА накладених кореневих багa:
1. `.dockerignore:181` виключав `license_server/` ЦІЛКОМ з Docker build
   context → `ModuleNotFoundError: No module named 'license_server'`.
2. Навіть якби (1) не було — `web3`/`eth-account` (потрібні
   `receipt_registry.py`, рядки 39-41) відсутні в `requirements.docker.txt`
   → `ModuleNotFoundError: No module named 'web3'`.

Це означає: заявлене в CLAUDE.md/AUTH_LIMITATIONS.md "живо перевірено
2026-08-19" анкорування Polygon Amoy реально відбувалось через прямий
запуск скрипта в `.venv` на хості (де `web3` встановлено), а НЕ через
реальний задеплоєний `absolute-api`, яким користується сайт. Жоден
користувач/регулятор через `localhost:3000` ніколи не міг реально
заанкорувати рецепт — фіча існувала лише "на папері" з точки зору
живого продукту.

**Фікс:**
- `.dockerignore` — замінено `license_server/` на `license_server/*` +
  `!license_server/__init__.py` + `!license_server/receipt_registry.py`
  (точковий re-include, без "protecting parent dir excluded" пастки
  Docker; `receipt_registry.py` імпортує лише `web3`/`eth_account`/stdlib,
  жодних інших `license_server.*` модулів — решта директорії (власний
  FastAPI-застосунок, роути) свідомо лишається поза api-образом)
- `requirements.docker.txt` — додано `web3>=7.0.0`, `eth-account>=0.13.0`
  (версії звірені з робочими в `.venv`: web3 7.16.0, eth_account 0.13.7)
- `docker compose build api` запущено (b2e4jw095) — TODO нижче: live-verify.

### K-05 — `tx_hash` повертався без префіксу `0x` (справжній web3-баг, замаскований хибним моком) ✅ ЗНАЙДЕНО й ВИПРАВЛЕНО, рестарт у процесі
Живо перевіряючи K-04 через реальну транзакцію на Polygon Amoy (curl,
`anchor_on_chain: true`) — реальна відповідь:
`tx_hash: "b06e68107ac016d391d58685d6bfe3c36b05ef506e3224dbc3b8a9629636d974"`
(64 hex-символи, БЕЗ `0x`) — непридатне напряму для посилання на
`amoy.polygonscan.com/tx/{hash}`, яке я щойно додав у K-03.
Корінь: `HexBytes.hex()` в установленій версії `web3`/`hexbytes` повертає
рядок без префіксу `0x` (живо підтверджено: `HexBytes(b'\x00'*32).hex()` →
рядок з 64 нулів, без `0x`). `license_server/receipt_registry.py::anchor_receipt()`
покладався саме на цю поведінку — `return receipt.transactionHash.hex()`.
**Той самий баг був у `tests/unit/test_receipt_registry.py` — мок явно
писав `hex=lambda: "0x" + "f" * 64`, тобто ЗАКЛАДАВ хибну поведінку в тест,
і той зелений тест не міг ніколи впіймати цей реальний баг** (той самий
клас проблеми, що й `feedback_empirical_verification_over_blame` в пам'яті).
Той самий патерн знайдено ще в 4 місцях `license_server/blockchain_registry.py`
(окремий, ще не задеплоєний license-verification контракт) — виправлено
одразу, для коректності до першого використання.
**Фікс:** обидва файли тепер явно перевіряють і додають `0x`, якщо відсутній.
Мок у тесті виправлено відповідати реальній поведінці `HexBytes.hex()`
(без `0x`) — тест і далі зелений, але тепер справді перевіряє логіку
префіксації, а не просто повторює вже готовий рядок. 20/20 тестів
`test_receipt_registry.py` проходять.

---

## Завершено цим заходом (K-01 … K-05)

- [x] K-01 — `screening_jobs` history endpoint. Коміт `0af1d3d`.
- [x] K-02 — самовиправлення хибної "Фази 2" в артефакті.
- [x] K-03 — blockchain-toggle на `/discover`. Live-verified через браузер.
- [x] K-04 — `.dockerignore` + `requirements.docker.txt` фікс. Live-verified:
      `docker exec absolute-api python -c "from license_server.receipt_registry
      import ReceiptAnchorRegistry"` — без помилки.
- [x] K-05 — `tx_hash` `0x`-префікс. Live-verified: реальна транзакція
      `0xc311faaf6640e547eed79c9c79d23a01c3cf2a51dfb6a58e0fa2f6df7d043832`
      на Polygon Amoy, підтверджено НЕЗАЛЕЖНО через WebFetch на
      `amoy.polygonscan.com` — status success, правильний контракт,
      timestamp 2026-08-20T08:38:05Z.
- [x] Усе закомічено разом: `6d1015f`.
- [x] Артефакт оновлено новою секцією 07 з посиланням на реальну tx.

### K-06 — Публічний "Live Accuracy" бейдж на сторінці логіну 🔵 код готовий, деплой у процесі
`GET /pharma-chem/validate/badge` (публічний, без авторизації, кеш 6г) існував
у API з 16.08.2026 з явним коментарем "Partner decision on whether to actually
surface this badge publicly is a separate, unmade business call" — 0 згадок
у фронтенді. Живий виклик показав **verdict: NEEDS_REVIEW, overall_score
48.7%**, одна властивість (HOMO-LUMO gap) з від'ємною кореляцією (r=-0.36).
Партнер прямо запитаний (AskUserQuestion) — обрав "Публікувати як є" (чесна
цифра, узгоджено з дисципліною розкриття проєкту, не лише коли вигідно).
- `medicine-portal/app/(auth)/login/page.tsx` — новий блок під формою логіну:
  verdict-пілюля (колір за verdict: mint/amber/red), overall_score, N,
  per-property Pearson r (кожен зі своїм кольором за силою кореляції), і
  дослівна методологічна примітка з API.
- **TODO:** дочекатись `docker compose build web` (bahkyj238), deploy,
  live-verify через curl/браузер що блок реально рендериться на `/login`
  з реальними живими цифрами (не hardcoded).

---

## Наступні кроки (якщо сесія перерветься — почни звідси)

- [ ] Продовжити пошук інших реальних, невикористаних backend-можливостей без
      фронтенд-презентації (та сама категорія бага, що й K-03) — перевірити
      `/reproducibility/verify-plate-layout` уже підключено (так, verifyPlateLayout
      в discover/page.tsx) — інші кандидати ще не перевірені:
      `/pharma-chem/validate/badge`, `/pharma/screen/selectivity*`,
      `/genomics/crispr-screen`, `/pharma-chem/protein-batch`.

---

_Оновлюй цей файл по ходу — не чекай кінця сесії._
