# AI Act Evidence Compliance Layer

**Юридична межа:** `certify()` генерує compliance evidence, не
офіційний EU AI Act сертифікат — це право виключно Notified Bodies за
маршрутом Module B/D, стаття 43 + Annex VII.

**Технічний рівень (реалізовано кодом):** структура, що пакує РЕАЛЬНИЙ
вихід реальних інструментів платформи (RandomForest ADMET, AQUA Tox21,
Isolation Forest, Pareto-домінування, Polygon reproducibility receipt)
у JSON-LD-подібний evidence-документ.

**Бізнес/юридичний рівень (потребує партнера, не лише коду):**
публікація репозиторію/пакета як відкритого стандарту, контакт із
реальними Notified Bodies (TÜV, BSI, Kiwa, DEKRA) — реальні компанії,
платформа не ініціює контакт з ними автономно.

---

## `EvidencePackage` — структура доказовості

`certify()` (`api/utils/eu_ai_act.py`) має опційний вихідний формат —
структурований evidence-документ, що описує реальні компоненти
системи, які фактично брали участь у конкретному прогоні:

| Секція | Зміст | Джерело реальних даних |
|---|---|---|
| `@context`/`riskClass`/`conformsTo` | Лише реально пройдені перевірки — 12 Article 9 checks | `assess_article9()` |
| `AIComponent` | Реальні компоненти: RandomForest BBB/P-gp/hERG/DILI (held-out метрики з чекпойнтів), AQUA Tox21 transformer, `core/compound_anomaly_sentinel.py` (Isolation Forest), `core/pareto_hit_selector.py`, амплітудний оракул `cos²(2εθ)` | `core/*.py`, чекпойнти моделей |
| `ReproducibilityReceipt` | Пряме включення реального `compute_receipt()`-виходу (SHA-256) | `core/reproducibility_receipt.py` |
| `BlockchainAnchor` (опційно) | Реальний `tx_hash`/`contract_address`, коли `anchor_on_chain=true` | `_try_anchor_receipt()` |

**Свідомо відсутні секції:** без `QMSDocumentation`/SOP-колекції
(платформа не має формальних SOP-документів як текстових артефактів),
без `WetLabTestSuite` (немає реального мокрого лабораторного циклу),
без `PersonnelQualification` (не для SaaS-платформи) — не заповнюються
плейсхолдерами.

Живий виклик `/pharma/discovery/screen` з `certify=true`+
`anchor_on_chain=true` дає реальний `EvidencePackage` з реальним
`receipt_hash` + реальним `tx_hash` на Polygon Amoy.

---

## `gap_analyzer` — Annex IV gap-аналіз

**Регуляторна межа (важливо не плутати):** Annex VII — процедура
оцінки відповідності на основі системи управління якістю + оцінки
технічної документації (маршрут Notified Body). Чек-лист "що має
містити технічна документація" (Article 11(1)) — це **Annex IV**, 9
секцій (опис системи/призначення, елементи розробки, моніторинг/
функціонування/контроль, оцінка ризиків, зміни протягом життєвого
циклу, стандарти застосовані, декларація відповідності, план
пост-маркетингового моніторингу, за потреби — інформація про GPAI-
компоненти).

`GET /compliance/article9/gap-analysis/{assessment_id}` дає чек-лист
"що є / чого бракує" проти Annex IV на реальній інвентаризації коду —
для кожної секції статус `"covered"`/`"partial"`/
`"requires_manufacturer_input"` з конкретним `evidence`/`gap` (жодна
секція не позначається "not_applicable" мовчки).

---

## `self_assessment_autopilot` — шаблон Декларації відповідності

**Регуляторна межа:** Декларація відповідності (Declaration of
Conformity, Annex V) видається за маршрутом внутрішнього контролю
(Annex VI, self-assessment route) — НЕ Annex VII, який належить
винятково Notified Body-маршруту.

`generate_declaration_of_conformity_template()` (`eu_ai_act.py`)
заповнює усі 8 пунктів Annex V реальними даними (system_id, provider
identity, статус відповідності з живого assessment, стандарти з живого
сертифіката); поля юридичного характеру (responsibility statement,
GDPR-застосовність, підпис) — чесно `null` з тегом
`requires_manufacturer_input`. Підключено як опційне поле
`include_declaration_template` на `POST /compliance/article9/certify`.

---

## Публікація як відкритого стандарту та контакт з Notified Bodies

Обидва — бізнес/юридичний рівень, не автоматичне продовження технічної
роботи:

- Публічний GitHub-репозиторій + PyPI-пакет `aqoe-evidence` — потребує
  окремого підтвердження партнера.
- Документація "як Notified Body приймає наш формат" — може писатись
  технічно, але без підтвердженого факту прийняття жодним реальним NB
  лишається позначена як пропозиція, не факт.
- Контакт із TÜV SÜD/BSI/Kiwa/DEKRA — рішення й дія партнера (юридичний
  представник, ділові перемовини).

**Свідомо поза межами:** жодного посилання на вигадані моделі
(`GFlowNet`, `ChemBERTa-2-77M`, `AWS p4d.24xlarge`) як на реальні
компоненти платформи; жодного твердження "наш evidence-формат
прийнятий NB X" без реального підтвердженого факту.

---

## Pre-Compliance Dry Run Toolkit — допоміжні сервіси для фарма/біотех/MedTech

Допоміжні (не сертифікаційні) сервіси за EU AI Act/GxP/GDPR:

| Сервіс | Мета | Реалізація |
|---|---|---|
| Pipeline Drift & Contract Audit | Статичний скан клієнтського пайплайна на дрейф контракту | `POST /compliance/pipeline-drift/scan` — узагальнення `core/integration_contract_sentinel.py` |
| "Повний пакет" ендпоінт | Один виклик `assess → gap-analysis → evidence package → declaration template` замість чотирьох окремих | `POST /compliance/article9/full-package` |
| Data Provenance Check | Структурований чек-лист на тексті Article 10(2)-(4) (10 пунктів) | `assess_data_governance()` + `POST /compliance/data-provenance/check` — структурна самоатестація, без ML |
| Human-in-the-Loop Readiness | Чек-лист на тексті Article 14(4)-(5) (6 пунктів) — "Sign-off Gates" | `assess_human_oversight()` + `POST /compliance/human-oversight/check` |
| Data Bias / Structural Imbalance Pre-Check | Клієнтський SMILES-список → розподіл дескрипторів + scaffold-дублікати/концентрація, кількісний звіт, не вердикт | `core/compound_anomaly_sentinel.py` (Isolation Forest) + Bemis-Murcko scaffold через RDKit — `POST /compliance/data-bias/check` |
| Uncertainty Quantification | Per-prediction невизначеність через дисперсію `estimators_` ансамблю + `tree_vote_agreement_pct`/`confidence_band` | `POST /compliance/uncertainty-quantification/check` |
| ALCOA+ Audit Trail Pre-Check (GxP / 21 CFR Part 11) | Клієнтський семпл лог-формату → перевірка 4 структурно-верифіковних ALCOA+ маркерів (attributable/timestamp/action/append-only), без виконання коду | `POST /compliance/audit-trail/check` |
| GDPR Article 9 — Genomic/Clinical Data Sanitizer | Клієнтський текст (FASTA header/CSV) → скан на 6 обґрунтованих regex-патернів відомих залишкових ідентифікаторів (MRN/ім'я — лише з явною міткою) | `POST /compliance/genomic-sanitizer/check` — явний, неодноразовий disclaimer "known-pattern-only, не гарантія деідентифікації" |
| Representation-Invariance Robustness Check | RDKit SMILES enumeration (Bjerrum 2017) — НЕ повноцінна adversarial-атака (bioisosteric-заміни + search лишаються окремим незакритим напрямом) | Explicit "NOT an adversarial attack test" disclaimer |
| Global-Importance Atom Highlighting | RDKit `GetBitInfoMap` + `feature_importances_`, без нових залежностей (справжній SHAP лишається окремим незакритим напрямом) | Чесне розкриття fingerprint hash-колізій/descriptor-залишку |

---

## SDK-доступність `/compliance/*`

Усі 17 реальних ендпоінтів `/compliance/*` доступні через
`ComplianceModule` — 1:1 з реальними Pydantic-моделями
`api/routes/compliance.py`:

- `sdk-python/absolute_sdk/modules.py`
- `sdk-js` + усі 20 `aqoe-sdk-*` (ts/rs/bash/ps/go/ruby/php/lua/r/
  julia/c/cpp/dart/dotnet/java/kotlin/scala/swift/matlab) — 17 методів
  кожен, з живим mock-transport покриттям.

**Відома неконсистентність:** `human-oversight/check`/
`data-provenance/check` повертають camelCase-поля
(`articleReference`), решта `/compliance/*` — snake_case.

**MATLAB:** обмежений відомим лімітом Octave (немає типу `string`, вже
використаного конструктором базового класу), що блокує runtime-виконання
— парсинг усього файлу та `jsonencode`/`jsondecode` перевірені окремо.
