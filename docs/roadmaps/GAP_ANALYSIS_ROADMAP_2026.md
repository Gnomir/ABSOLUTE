# GAP ANALYSIS ROADMAP — Professional Workbench Modules
**A.B.S.O.L.U.T.E. Platform — CTO Technical Audit**  
**Дата аудиту:** 18 травня 2026  
**Автор:** Mironov Mykhailo Viktorovych  
**Мета:** Привести веб-модулі до рівня реальних лабораторних інструментів

---

## МЕТОДОЛОГІЯ

Кожен модуль порівнювався з галузевими еталонами:
- **Pharma:** Schrödinger Suite, MOE, AutoDock Vina, GraphPad Prism, ChEMBL/PubChem
- **Logistics:** SAP TM, FourKites, Manhattan WMS, GDP Guidelines (EU Dir. 2001/83/EC)
- **Finance:** Bloomberg Terminal, FactSet, MSCI RiskManager, Basel III/MiFID II

Шкала пріоритетів: 🔴 Critical (блокує реальних клієнтів) | 🟡 Important | 🟢 Enhancement

---

## МОДУЛЬ 1: PHARMA (v2.0.0)

### Знайдені gaps

| # | Проблема | Пріоритет | Еталон | Статус |
|---|---------|----------|--------|--------|
| P-1 | **SMILES прямий ввід** — форми приймають тільки слайдери MW/logP, не молекулярні структури | 🔴 Critical | PubChem, ChEMBL — SMILES/SDF/MOL2 | ⬜ ВІДКРИТО |
| P-2 | **pKa prediction** — відсутня іонізація при фізіологічному pH (7.4) | 🔴 Critical | Jaguar pKa, ACD/pKa, MoKa | ⬜ ВІДКРИТО |
| P-3 | **LogS (розчинність)** — aqueous solubility відсутня; критично для formulation | 🔴 Critical | ESOL (Delaney 2004), pkCSM | ⬜ ВІДКРИТО |
| P-4 | **Dose-Response curve (Hill equation)** — немає вкладки для обробки експериментальних IC50 даних | 🔴 Critical | GraphPad Prism, SciPy curve_fit | ⬜ ВІДКРИТО |
| P-5 | **Synthetic Accessibility (SA) Score** — Ertl & Schuffenhauer 2009 (0=easy, 10=hard) | 🟡 Important | RDKit SA, Schrödinger | ⬜ ВІДКРИТО |
| P-6 | **Tanimoto similarity coefficient** — структурна схожість по Morgans fingerprints | 🟡 Important | RDKit, OpenBabel | ⬜ ВІДКРИТО |
| P-7 | **Multi-target selectivity panel** — одночасна перевірка на 3–5 off-targets | 🟡 Important | Schrödinger SELECTIVITY | ⬜ ВІДКРИТО |
| P-8 | **Lipinski rule-of-five** відображається як `lipinski_compliant: true/false`, але без пояснення яке правило порушено | 🟢 Enhancement | ChEMBL, SwissADME | ⬜ ВІДКРИТО |

### Виконані у попередніх сесіях
- ✅ IC50/pIC50 (Cheng-Prusoff, сесія 43)
- ✅ QED score (Bickerton 2012, сесія 43)
- ✅ hERG risk classification (сесія 43)
- ✅ BCS/Caco-2/BBB classified ADMET (сесія 43)
- ✅ VRPTW time windows (логістика, сесія 43)

---

## МОДУЛЬ 2: LOGISTICS (v2.1.0)

### Знайдені gaps

| # | Проблема | Пріоритет | Еталон | Статус |
|---|---------|----------|--------|--------|
| L-1 | **Cold Chain Monitor** — відсутній моніторинг холодового ланцюга (фармацевтичні, харчові вантажі) | 🔴 Critical | GDP (EU Dir. 2001/83/EC), WHO TRS 961 | ⬜ ВІДКРИТО |
| L-2 | **CSRD Scope 3 emissions calculator** — директива ЄС 2022/2464; обов'язково для ринку ЄС | 🔴 Critical | GRI 305, DEFRA emission factors 2024 | ⬜ ВІДКРИТО |
| L-3 | **Warehouse Slotting Optimization** — ABC/XYZ аналіз + оптимізація розміщення SKU | 🟡 Important | Manhattan WMS, SAP EWM | ⬜ ВІДКРИТО |
| L-4 | **Dynamic Re-routing** — зміна маршруту при виникненні затримок в реальному часі | 🟡 Important | FourKites, project44 | ⬜ ВІДКРИТО |
| L-5 | **HS Code / Customs duty calculator** — митний код + ставка мита для cross-border | 🟢 Enhancement | SAP GTM, Descartes | ⬜ ВІДКРИТО |

---

## МОДУЛЬ 3: FINANCE (v3.0.0)

### Знайдені gaps

| # | Проблема | Пріоритет | Еталон | Статус |
|---|---------|----------|--------|--------|
| F-1 | **Yield Curve Builder** — Nelson-Siegel-Svensson модель; відсутня для аналізу облігацій | 🔴 Critical | Bloomberg YAS, Reuters Eikon | ⬜ ВІДКРИТО |
| F-2 | **Portfolio Backtesting** — тестування стратегій на 1–5 роках, rolling Sharpe, max drawdown | 🔴 Critical | FactSet Analytics, MSCI | ⬜ ВІДКРИТО |
| F-3 | **ESG Scoring** — Environmental/Social/Governance рейтинг по MSCI ESG методології | 🟡 Important | MSCI ESG, Sustainalytics | ⬜ ВІДКРИТО |
| F-4 | **FX Forward/Option Pricer** — валютні деривативи (Garman-Kohlhagen модель) | 🟡 Important | Bloomberg FXO, ICE | ⬜ ВІДКРИТО |
| F-5 | **Interest Rate Swap Pricer** — IRS pricing, DV01, swap curve | 🟢 Enhancement | Bloomberg SWPM | ⬜ ВІДКРИТО |

---

## ПОРЯДОК ВИКОНАННЯ (по черзі)

### Сесія 45 — PHARMA GAPS (поточна)

```
[STEP 1] P-2 + P-3: pKa + LogS endpoints  ← РОЗПОЧАТО
  → POST /pharma/pka — Henderson-Hasselbalch іонізація
  → POST /pharma/solubility — ESOL Delaney 2004
  → Новий таб "Physicochemistry" у web-платформі

[STEP 2] P-1: SMILES input у Drug Screener
  → Валідація SMILES (regex)
  → SMILES → PubChem lookup → auto-fill MW/logP/HBD/HBA
  → Оновлення форми Drug Screener

[STEP 3] P-4: Dose-Response tab
  → POST /pharma/dose-response — Hill equation fit
  → Графік EC50/IC50 з 8-точкової серії розведень
  → Новий таб "Dose-Response"

[STEP 4] P-5: SA Score endpoint
  → Synthetic Accessibility у screen результатах
```

### Сесія 46 — FINANCE GAPS

```
[STEP 5] F-1: Yield Curve Builder
  → Nelson-Siegel-Svensson (4 params)
  → POST /finance/yield-curve
  → Новий таб у Finance module

[STEP 6] F-2: Portfolio Backtest
  → Rolling 1/3/5-year Sharpe + drawdown
  → POST /finance/backtest
  → Новий таб у Finance module
```

### Сесія 47 — LOGISTICS GAPS

```
[STEP 7] L-1: Cold Chain Monitor
  → GDP compliance scoring
  → POST /logistics/cold-chain
  → Новий таб у Logistics module

[STEP 8] L-2: CSRD Scope 3 Emissions
  → DEFRA 2024 emission factors
  → POST /logistics/emissions-report
  → Інтеграція з існуючим multimodal tab
```

### Сесія 48 — MEDIUM PRIORITY

```
[STEP 9]  P-5: SA Score
[STEP 10] P-6: Tanimoto similarity
[STEP 11] F-3: ESG Scoring
[STEP 12] L-3: Warehouse Slotting
```

---

## СТАНДАРТ ЯКОСТІ (для кожного gap fix)

1. **Backend:** новий endpoint або оновлення існуючого в `api/routes/`
2. **Математика:** кожна формула з посиланням на джерело (RFC/ISO/публікація)
3. **Тести:** мінімум 8 unit tests на новий endpoint
4. **Frontend:** новий таб або оновлення існуючого в `web-platform/app/(dashboard)/`
5. **Порівняння з еталоном:** вивід у форматі, сумісному з галузевим стандартом

---

*Документ оновлюється після кожного виконаного кроку.*
