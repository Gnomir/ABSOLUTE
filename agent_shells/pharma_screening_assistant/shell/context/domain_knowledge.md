# Доменний словник — фарма-скринінг та ADMET

> Скопійовано (не імпортовано) з публічної документації
> `GET /api/v1/pharma/capabilities` та `GET /api/v1/pharma/discovery/targets`
> платформи A.B.S.O.L.U.T.E. Це — вихідні дані обчислень, доступні через
> публічний API; жодних внутрішніх формул чи коду ядра тут немає.

## Virtual Screening — вихідні метрики `screen_compounds`

| Метрика | Значення |
|---|---|
| `IC50` (nM) | Cheng-Prusoff, з ΔG за 37°C |
| `pIC50` | стандартна HTS-нормалізація |
| `drug_potency_class` | ULTRA_POTENT / VERY_POTENT / POTENT / MODERATE / WEAK / INACTIVE |
| `QED` | Bickerton et al., Nat. Chem. 2012 — drug-likeness score |
| `selectivity_index` | відношення target/off-target |
| `hERG_risk` | HIGH/MEDIUM/LOW (Redfern cardiovascular guidelines) |
| `CYP3A4_risk` | HIGH/MEDIUM/LOW (Gleeson 2011) |
| `drug_size_class` | FRAGMENT / LEAD_LIKE / DRUG_LIKE / BEYOND_RO5 |
| `oral_bioavailability_class` | CLASS_I/II/III (Lipinski + Veber) |
| `tpsa_estimate_A2` | TPSA Å² (Ertl 2000, polar atom contribution) |
| `pains_alert` | NONE / COLLOIDAL_AGGREGATOR / REACTIVE_ELECTROPHILE / REDOX_CYCLER / CHELATOR / PROMISCUOUS_BINDER (Baell & Holloway 2010) |

## ADMET Profile — вихідні метрики `predict_admet`

| Метрика | Значення |
|---|---|
| `caco2_class` | HIGH/MEDIUM/LOW проникність (Artursson 1991) |
| `estimated_bioavailability_pct` | пероральна F% |
| `bcs_class` | I/II/III/IV (FDA BCS, Amidon 1995) |
| `bbb_class` | CNS+/CNS- (Pajouhesh & Lenz, NeuroRx 2005) |
| `plasma_protein_binding_pct` | PPB% |
| `vd_l_kg` | Об'єм розподілу (Lombardo 2002) |
| `cyp3a4_risk` | HIGH/MEDIUM/LOW (Gleeson, J. Med. Chem. 2011) |
| `metabolic_stability` | HIGH/MEDIUM/LOW |
| `estimated_half_life_h` | t½ (години) |
| `excretion_route` | RENAL/HEPATIC/MIXED |
| `herg_risk` | HIGH/MEDIUM/LOW |
| `ames_mutagenicity_risk` | HIGH/MEDIUM/LOW |
| `hepatotoxicity_risk` | HIGH/MEDIUM/LOW, DILI (Mulliner 2016) |
| `improvement_suggestions` | конкретні хімічні рекомендації |

**Важливо:** усе вище — закриті-форми QSAR/фармакологічні евристики, НЕ
навчена модель і не заміна лабораторного аналізу. Єдиний виняток на
публічному API — `POST /api/v1/pharma/toxicity-predict` (Tox21, реально
навчений трансформер), недоступний у v0.1 цієї оболонки.

## Приклади цілей (з `GET /pharma/discovery/targets`)

### Онкологія

| Ціль | Хвороба | Відомих інгібіторів |
|---|---|---|
| EGFR | недрібноклітинний рак легені | 8000 |
| BCL-2 | хронічний лімфолейкоз | 3000 |
| KRAS_G12C | рак підшлункової залози/легені | 500 |
| CDK4/6 | рак молочної залози | 2000 |

### Інфекційні хвороби

| Ціль | Хвороба | Відомих інгібіторів |
|---|---|---|
| SARS-CoV-2 Mpro | COVID-19 | 12000 |
| HIV-1 Protease | ВІЛ/СНІД | 15000 |
| TB InhA | Туберкульоз | 4000 |

## Практичне правило (для LLM-агента)

Для будь-якої цілі: спершу `screen_compounds` (список SMILES + назва
цілі) → відібрати топ-хіти за `drug_potency_class`/`QED`/`pains_alert`
(відхиляти `pains_alert != NONE`, якщо явно не попросили інакше) → за
потреби `predict_admet` на відібраних кандидатах.
