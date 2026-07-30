# Аудит Група E — Lab-інтеграції: cheminformatics адаптери + LAB_INTEGRATION_GUIDE

**Аудитор:** Claude Sonnet 4.6 | **Сесія:** 138 | **Дата:** 2026-06-03  
**Статус:** ✅ Готово

---

## 1. СТАН (що підтверджено коректним)

### 1.1 Перелік адаптерів (15 директорій) та тест-покриття

| Адаптер | Директорія | Runner | Клієнт | Тестів | CLAUDE.md |
|---------|-----------|--------|--------|--------|-----------|
| CDD Vault | `aqoe-cdd/` | `run_aqoe_cdd.py` ✅ | `aqoe_cdd.py` | 21 ✅ | 21 ✅ |
| ChemDraw + Dotmatics | `aqoe-chemdraw/` | `run_aqoe_cdot.py` ✅ | `aqoe_chemdraw.py` | 66 ✅ | 66 ✅ |
| Dotmatics Studies | `aqoe-dotmatics/` | `run_aqoe_dotmatics.py` ✅ | `aqoe_dotmatics.py` | 21 ✅ | 21 ✅ |
| Excel Add-in | `aqoe-excel/` | — (JS Add-in format) ℹ️ | `functions.js` | 35 ✅ | 35 ✅ |
| Cresset Flare | `aqoe-flare/` | `run_aqoe_flare.py` ✅ | `aqoe_flare.py` | 23 ✅ | 23 ✅ |
| Genedata Screener | `aqoe-genedata/` | `run_aqoe_genedata.py` ✅ | `aqoe_genedata.py` | 22 ✅ | 22 ✅ |
| KNIME Analytics | `aqoe-knime/` | — (KNIME ext format) ℹ️ | `knime_extension.py` | 26 ✅ | 26 ✅ |
| LiveDesign + Benchling | `aqoe-livedesign/` | `run_aqoe_pipeline.py` ✅ | `aqoe_livedesign.py` | 70 ✅ | 70 ✅ |
| Nextflow / Snakemake | `aqoe-nextflow/` | — (Nextflow format) ℹ️ | `scripts/aqoe_screen.py` | 39 ✅ | 39 ✅ |
| OpenBabel | `aqoe-openbabel/` | `run_aqoe_openbabel.py` ✅ | `aqoe_openbabel.py` | 21 ✅ | 21 ✅ |
| Pipeline Pilot | `aqoe-pp/` | — (PP Components) ℹ️ | `AQOE_Screen.py` | 61 ✅ | 61 ✅ |
| Schrödinger Suite | `aqoe-schrodinger/` | `run_aqoe_fep.sh` ⚠️ | `aqoe_maestro.py` | 61 ✅ | 61 ✅ |
| Scilligence ELN | `aqoe-scilligence/` | `run_aqoe_scilligence.py` ✅ | `aqoe_scilligence.py` | 23 ✅ | 22* ✅ |
| Spotfire + JMP | `aqoe-spotfire/` | `run_aqoe_analytics.py` ✅ | `aqoe_spotfire.py` | 57 ✅ | 57 ✅ |
| StarDrop + ActivityBase | `aqoe-stardrop/` | `run_aqoe_stardrop.py` ✅ | `aqoe_stardrop.py` | 34 ✅ | 34 ✅ |

*23 виявлено, 22 у CLAUDE.md — розбіжність 1 тест (незначна)

**Формат-паритет пояснення:**
- `aqoe-excel/`: Office Add-in — `manifest.xml` + `functions/functions.js` + `taskpane/` — правильний формат Excel COM-integrate ✅
- `aqoe-knime/`: KNIME Extension — `knime_extension.py` + `knime.yml` + `environment.yml` — правильний KNIME Extension API формат ✅
- `aqoe-nextflow/`: Nextflow Pipeline — `main.nf` + `Snakefile` + `scripts/aqoe_screen.py` + `nextflow.config` ✅
- `aqoe-pp/`: Pipeline Pilot Components — `AQOE_Screen.py`, `AQOE_ADMET.py`, `AQOE_Compute.py`, `AQOE_Health.py` — PP component format ✅

### 1.2 HTTP-клієнт: `aqoe_http.py` — присутній у 13/15 адаптерів

Всі Python-based адаптери (крім Excel і PP) мають `aqoe_http.py` — спільний тонкий HTTP-клієнт, що викликає реальний AQOE API. Приклад (з `aqoe-nextflow/scripts/aqoe_screen.py` рядок 78):
```python
client = AqoeHttpClient(base_url=base_url, api_key=api_key, http_fn=http_fn)
```
API endpoint connect перевірено на `http://localhost:8000` + ENV `AQOE_BASE_URL`, `AQOE_API_KEY`. ✅

### 1.3 LAB_INTEGRATION_GUIDE.md — загальна структура

- **40 H2-секцій** (Overview + §1–§39 пронумеровані; номери 38/39 — зворотній порядок, але розділи існують)
- **4934 рядки** — значний обсяг документації
- Sections §7–§20 + §22–§33: здебільшого відповідають 9-елементному шаблону ✅
- Sections §38–§39 (Sandbox Mode, DOCS tab): відповідають ✅

---

## 2. НЕДООПРАЦЮВАННЯ

### FINDING E-01 🔴 HIGH — `test_pharma_sdf.py` відсутній на диску; 27 тестів нездійсненні

**CLAUDE.md:** `27 pharma-sdf passed`  
**Перевірка:**
```powershell
Test-Path "E:\A.B.S.O.L.U.T.E\aqoe-knime\tests\unit\test_pharma_sdf.py"
# → False
Test-Path "E:\A.B.S.O.L.U.T.E\aqoe-knime\tests\unit"
# → False
```
**Симптом:** `__pycache__\test_pharma_sdf.cpython-311-pytest-9.0.2.pyc` існує у `aqoe-knime\tests\unit\__pycache__` — підтверджує що файл колись існував.  
**Наслідок:** 27 тестів зі зведеного count CLAUDE.md не можуть запуститися — source `.py` відсутній. Загальний test count завищений на 27.

---

### FINDING E-02 🔴 HIGH — Всі 15 lab adapter директорії + 21 SDK директорії — UNTRACKED у git

**Git status:**
```
?? aqoe-cdd/
?? aqoe-chemdraw/
?? aqoe-dotmatics/
?? aqoe-excel/
?? aqoe-flare/
?? aqoe-genedata/
?? aqoe-knime/
?? aqoe-livedesign/
?? aqoe-nextflow/
?? aqoe-openbabel/
?? aqoe-pp/
?? aqoe-schrodinger/
?? aqoe-scilligence/
?? aqoe-spotfire/
?? aqoe-stardrop/
... (також aqoe-sdk-*/aqoe-openapi/aqoe-postman)
```
**Підтверджено через:** `git -C "E:\A.B.S.O.L.U.T.E" status --short` — всі директорії адаптерів `??` (untracked).

**Наслідок:**
- `git clone` репозиторію НЕ включить жодного lab adapter або SDK
- Всі тести адаптерів не виконуються в CI/CD (якщо CI читає з git)
- Ризик втрати даних при `git clean -fd`
- Немає git history для будь-якого SDK/adapter файлу

**Примітка:** Можливо навмисне рішення (адаптери як окремі packages для публікації на PyPI/npm), але без `.gitignore` запису або документації — ризиковий стан. Детальніше буде в Group J (Наскрізне).

---

### FINDING E-03 ⚠️ MEDIUM — §34-37 у LAB_INTEGRATION_GUIDE — "stub" розділи (9–16 рядків, відсутні обов'язкові елементи)

| Секція | Рядків | Відсутні елементи |
|--------|--------|-------------------|
| §34 Data Formats Reference | 12 | Troubleshooting, Вступ/intro, Системні вимоги, Файли, Quickstart, Інтерпретація, Продуктивність |
| §35 Regulatory Compliance | 16 | Troubleshooting, Вступ/intro, Файли, Quickstart, Інтерпретація, Вхідні дані, Продуктивність |
| §36 Troubleshooting | 15 | Вступ/intro, Системні вимоги, Файли, Quickstart, Інтерпретація, Вихідні дані, Продуктивність |
| §37 Support | 9 | Усі 9 елементів відсутні |

**§37 Support — 9 рядків** = повний stub: лише email-адреса + посилання.  
**CLAUDE.md правило:** "Заборонено: Stub-розділи ("outputs a CSV" без прикладу CSV)". Ці розділи — саме stub.

---

### FINDING E-04 ⚠️ MEDIUM — §1-6 "старого" формату — не оновлені до 9-елементного шаблону

Sections §1–§6 написані до введення правила LAB_INTEGRATION_GUIDE (до сесії 112):

| Секція | Відсутні елементи |
|--------|-------------------|
| §1 Getting Your API Key | 9/9 (не є integration section — тільки key setup) |
| §2 KNIME Integration | Продуктивність, Troubleshooting, Інтерпретація, Вихідні дані |
| §3 SDF File Upload | Продуктивність, Quickstart, Troubleshooting, Системні вимоги, Інтерпретація |
| §4 Python / Jupyter | Продуктивність, Troubleshooting, Системні вимоги, Файли, Інтерпретація |
| §5 Excel Add-in | Вступ/intro, Інтерпретація |
| §6 Pipeline Pilot | Troubleshooting, Інтерпретація |

**Відмітка:** §5 Excel (135 рядків) та §6 Pipeline Pilot (340 рядків) — суттєвий контент, лише 1-2 елементи відсутні. §1-4 — суттєвіший gap.

---

### FINDING E-05 ⚠️ MEDIUM — §38 і §39 пронумеровані зворотньо в файлі

**`docs/LAB_INTEGRATION_GUIDE.md`:**
- Рядок **4662**: `## 39. Developer Portal — Sandbox Mode (Isolator)`
- Рядок **4792**: `## 38. Developer Portal — API Documentation (DOCS tab)`

§39 з'являється ПЕРЕД §38 у файлі — порушення послідовної нумерації. Розділ §38 (DOCS tab, сесія 136) був доданий після §39 (Sandbox, сесія 137), але з меншим номером.

---

### FINDING E-06 ⚠️ MEDIUM — §16-20 відсутній елемент "Таблиця інтерпретації" (Інтерпретація)

Секції §16–§20 + деякі Developer Portal секції відсутній елемент "таблиця інтерпретації":

| Секція | Відсутній елемент |
|--------|-------------------|
| §16 OpenBabel Format Conversion | Інтерпретація |
| §18 CDD Vault | Інтерпретація |
| §19 Scilligence ELN | Інтерпретація |
| §20 Cresset Flare | Інтерпретація |
| §32 Console (Dashboard Overview) | Вхідні дані |
| §33 Billing | Вихідні дані, Вхідні дані |

**Примітка для §32/§33:** "Вхідні дані" для Developer Portal UI-секцій — концептуально не SMILES/CSV, тому відсутність цього елементу для UI tabs частково виправдана. §16-20 — повноцінні pipeline секції, відсутність інтерпретаційної таблиці — реальний gap.

---

## 3. ЗАЙВЕ

### FINDING E-07 ℹ️ INFO — `aqoe-chemdraw/` містить дублікат `aqoe_dotmatics.py`

**Файли:**
- `aqoe-chemdraw/aqoe_dotmatics.py` — копія з session 117 ("ChemDraw + Dotmatics")
- `aqoe-dotmatics/aqoe_dotmatics.py` — оригінальний файл адаптера

**Наслідок:** Зміни у `aqoe-dotmatics/aqoe_dotmatics.py` не відображаються в `aqoe-chemdraw/`. Два файли з часом розійдуться.

---

### FINDING E-08 ℹ️ INFO — `aqoe-schrodinger` runner — shell scripts (`.sh`), не Python runner

**Файли:** `run_aqoe_fep.sh`, `run_aqoe_glide.sh` — bash scripts замість `run_aqoe_*.py`  
**Всі інші адаптери** (11/15): `run_aqoe_*.py`  
**Пояснення:** Schrödinger Maestro/Glide CLI вимагає shell інтеграції. Технічно виправдано. Але порушує Python runner format-паритет.

---

## 4. ВІДСУТНЄ

### FINDING E-09 ℹ️ INFO — `pharma-sdf/` як окрема директорія — відсутня

CLAUDE.md лічить "27 pharma-sdf passed" окремо від "26 aqoe-knime passed". Директорія `pharma-sdf/` не існує — тести розміщені в `aqoe-knime/tests/unit/test_pharma_sdf.py`, але source файл відсутній (E-01).

---

## 5. РОЗРИВИ ЗВ'ЯЗКІВ

### РОЗРИВ 1 — `test_pharma_sdf.py` ↔ CLAUDE.md test count
- CLAUDE.md: "27 pharma-sdf passed"
- Диск: source file відсутній
- **Розрив:** 27 тестів у CLAUDE.md count "призрачні" — pass тільки при наявності файлу

### РОЗРИВ 2 — Lab adapter файли ↔ git repository
- 15 adapter directories + 21 SDK directories = `??` (untracked)
- **Розрив:** Git history не зберігає ці файли; CI/CD не може їх тестувати з git checkout

### РОЗРИВ 3 — §38/§39 нумерація ↔ послідовна нумерація
- §38 DOCS tab (сесія 136) добавлено після §39 Sandbox (сесія 137), але з меншим номером
- **Розрив:** Читач що шукає "розділ 39" знайде Sandbox перед DOCS у файлі

### РОЗРИВ 4 — Старі секції §1-6 ↔ 9-елементне правило
- Правило введено в сесії ~112
- §1-6 писалися до цього правила і не оновлювались
- **Розрив:** 6 секцій порушують CLAUDE.md правило LAB_INTEGRATION_GUIDE

---

## 6. ЗВЕДЕНА ТАБЛИЦЯ

| ID | Пріоритет | Артефакт | Опис |
|----|-----------|----------|------|
| E-01 | 🔴 HIGH | `aqoe-knime/tests/unit/test_pharma_sdf.py` | Source відсутній; 27 тестів з CLAUDE.md недіючі |
| E-02 | 🔴 HIGH | `aqoe-*/` (15 dirs), `aqoe-sdk-*/` (21 dirs) | Всі untracked у git — не в репо, CI/CD їх не бачить |
| E-03 | ⚠️ MEDIUM | `docs/LAB_INTEGRATION_GUIDE.md §34-37` | 4 stub-розділи (9–16 рядків); відсутні 7-9/9 обов'язкових елементів |
| E-04 | ⚠️ MEDIUM | `docs/LAB_INTEGRATION_GUIDE.md §1-6` | Старий формат: відсутні 2-5/9 обов'язкових елементів |
| E-05 | ⚠️ MEDIUM | `docs/LAB_INTEGRATION_GUIDE.md` рядки 4662/4792 | §38 і §39 пронумеровані у зворотньому порядку у файлі |
| E-06 | ⚠️ MEDIUM | `docs/LAB_INTEGRATION_GUIDE.md §16-20` | Відсутня "Таблиця інтерпретації" у §16/§18/§19/§20 |
| E-07 | ℹ️ INFO | `aqoe-chemdraw/aqoe_dotmatics.py` | Дублікат файлу з `aqoe-dotmatics/` |
| E-08 | ℹ️ INFO | `aqoe-schrodinger/run_aqoe_fep.sh` | Shell runner замість Python `run_aqoe_*.py` |
| E-09 | ℹ️ INFO | `pharma-sdf/` | Директорія відсутня; пов'язана з E-01 |

---

## 7. SUMMARY

**Загальна оцінка:** ЗАДОВІЛЬНИЙ стан для адаптерного шару. 15 адаптерів присутні, всі мають ≥20 тестів, HTTP-клієнт підключений до реального API. Архітектурно-специфічні формати (KNIME extension, Nextflow, Excel Add-in, PP Components) — коректні.

**Критичні дії:**
1. **E-01 🔴**: Відновити `aqoe-knime/tests/unit/test_pharma_sdf.py` — 27 тестів з CLAUDE.md test count недіючі.
2. **E-02 🔴**: Закомітити всі 15 adapter + 21 SDK директорій у git (або явно задокументувати у `.gitignore` + README чому вони не в репо). Детально — Group J.
3. **E-03 ⚠️**: Розширити §34-37 до повноцінних розділів (або видалити §37 Support з нумерації і злити з §36 Troubleshooting).
4. **E-05 ⚠️**: Виправити порядок §38/§39 у файлі.
