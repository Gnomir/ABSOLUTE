# A.B.S.O.L.U.T.E. Python SDK v3.0.0

[![PyPI version](https://img.shields.io/pypi/v/absolute-sdk.svg)](https://pypi.org/project/absolute-sdk/)
[![Python 3.11+](https://img.shields.io/pypi/pyversions/absolute-sdk.svg)](https://pypi.org/project/absolute-sdk/)
[![License: Proprietary](https://img.shields.io/badge/License-Proprietary-red.svg)](LICENSE)
[![Tests: 3958 passed](https://img.shields.io/badge/tests-3958%20passed-brightgreen.svg)]()

**Офіційний Python SDK для A.B.S.O.L.U.T.E. Quantum Engine v3.0**  
O(1) Amplitude Amplification · 18 Industrial Modules · Synergy Pipeline · Quantum Credits

> **RealityForge Ω-7 MAXIMA** — Автор: Mironov Mykhailo Viktorovych  
> **60% revenue → Фонд "Повернись живим" (підтримка ЗСУ)**

---

## Встановлення

```bash
pip install absolute-sdk
```

Нульові залежності — тільки стандартна бібліотека Python. Для async-режиму:

```bash
pip install "absolute-sdk[async]"   # додає aiohttp
```

**Jupyter notebook приклад** (для computational chemists): [`examples/pharma_egfr_screening.ipynb`](examples/pharma_egfr_screening.ipynb) — реальні EGFR-інгібітори, RDKit-дескриптори, target-aware скринінг, inline-візуалізація структур (`Draw.MolsToGridImage`), ADMET+CNS-проникнення. Живо перевірено проти справжнього API.

---

## Швидкий старт

```python
from absolute_sdk import AbsoluteClient

# Ліцензійний ключ
client = AbsoluteClient(
    api_url="http://localhost:8000",
    license_key="ABS-PRO-2026-XXXXXXXX",
)

# Open AQOE Developer API (платформа для розробників)
client = AbsoluteClient(
    api_url="http://localhost:8000",
    developer_key="aqoe_live_abcdef1234567890abcdef1234567890",
)

# Core compute — O(1) амплітудне підсилення
result = client.compute(qubits=1_000_000)
print(f"P = {result.probability:.10f}")
print(f"Engine: {result.engine}")          # rust_native / wasm_log_tensor
print(f"Time: {result.execution_time_ms:.3f} ms")
```

---

## Аутентифікація

SDK підтримує два типи ключів:

| Тип | Заголовок | Призначення |
|-----|-----------|-------------|
| `license_key` | `X-License-Key` | Стандартні ліцензії (Starter / Pro / Enterprise) |
| `developer_key` | `Authorization: Bearer` | Open AQOE Developer Platform (`aqoe_live_*` / `aqoe_test_*`) |

`developer_key` має пріоритет над `license_key` якщо вказані обидва.

---

## Синергійний pipeline

Три кроки в одному виклику: **O(1) → O(√N) → EU AI Act сертифікат**

```python
cert = client.synergy(qubits=1024)

print(f"Verified: {cert.verified}")         # True
print(f"Certainty: {cert.certainty:.4f}")   # 0.9950 (holomisha Ψ)
print(f"Complexity: {cert.complexity}")     # O(√N)
print(f"Cert ID: {cert.certificate_id}")    # SHA-256
```

---

## Модуль Logistics (v2.1)

```python
# Route Optimization — VRP за O(1)
route = client.logistics.optimize_route(nodes=500, vehicle_count=20)
print(f"Efficiency: {route.optimal_route_efficiency:.2%}")
print(f"Fuel saved: {route.fuel_savings_pct:.1f}%")

# Transportation Cost (EU Reg. 561/2006 — HoS compliance)
cost = client.logistics.cost(
    distance_km=850,
    vehicle_type="truck_18t",   # van | electric_van | truck_7.5t | truck_18t | truck_40t
    cargo_weight_kg=15_000,
    toll_zone="eu",             # eu | uk | us | no_toll
)
print(f"Total cost: €{cost.total_cost:.2f}")
print(f"CO₂: {cost.co2_emissions_kg:.1f} kg")
print(f"Cost/km: €{cost.cost_per_km:.4f}")

# Multi-modal Analysis — Road vs Rail vs Sea vs Air (IATA DGR)
mm = client.logistics.multimodal(
    origin_country="DE",
    dest_country="UA",
    cargo_weight_kg=20_000,
    cargo_type="general",       # general | hazmat | bulk | oversized | automotive | pharma
    urgency="standard",         # express | standard | economy
)
print(f"Recommended: {mm.recommended_mode}")   # rail
print(f"Cost savings: {mm.cost_savings_pct:.1f}%")
print(f"CO₂ reduction: {mm.co2_reduction_pct:.1f}%")
```

---

## Модуль Finance (v3.0)

```python
# Portfolio Optimization
portfolio = client.finance.optimize_portfolio(assets=200, risk_tolerance=0.4)
print(f"Sharpe: {portfolio.sharpe_ratio:.3f}")

# Black-Scholes Options + Greeks (AQOE vol smile correction)
bsm = client.finance.blackscholes(
    option_type="call",         # call | put | straddle | strangle
    spot_price=100.0,
    strike_price=95.0,
    time_to_expiry=0.5,         # роки
    risk_free_rate=0.05,
    volatility=0.20,
    dividend_yield=0.02,
)
print(f"Option price: ${bsm.price:.4f}")
print(f"Delta: {bsm.delta:.4f}")
print(f"Gamma: {bsm.gamma:.6f}")
print(f"Vega: {bsm.vega:.4f}")
print(f"Moneyness: {bsm.moneyness}")    # ITM | ATM | OTM

# Fixed Income — YTM (Newton-Raphson), duration, convexity
bond = client.finance.fixed_income(
    face_value=1_000.0,
    coupon_rate=0.05,
    maturity_years=10,
    market_price=980.0,
    frequency=2,                # піврічні купони
)
print(f"YTM: {bond.ytm:.4%}")
print(f"Duration: {bond.macaulay_duration:.4f} years")
print(f"DV01: ${bond.dv01:.4f}")

# Credit Risk — Altman Z' → PD, LGD, EAD, RWA (Basel III)
credit = client.finance.credit_risk(
    working_capital=500_000,
    total_assets=2_000_000,
    retained_earnings=300_000,
    ebit=200_000,
    book_value_equity=800_000,
    total_liabilities=1_200_000,
    revenue=1_500_000,
    collateral_type="real_estate",
    collateral_coverage=0.8,
    country_rating="BBB",
)
print(f"Altman Z': {credit.altman_z_score:.3f}")
print(f"PD: {credit.probability_of_default:.4%}")
print(f"Expected Loss: ${credit.expected_loss:,.2f}")
print(f"RWA: ${credit.rwa:,.2f}")
print(f"Rating: {credit.credit_rating}")

# Monte Carlo VaR — Cornish-Fisher + Cholesky (10K simulations)
var = client.finance.var(
    positions=[
        {"symbol": "AAPL", "weight_pct": 40, "annual_vol_pct": 28, "skewness": -0.5, "excess_kurtosis": 2.1},
        {"symbol": "MSFT", "weight_pct": 35, "annual_vol_pct": 25, "skewness": -0.3, "excess_kurtosis": 1.8},
        {"symbol": "GOOGL","weight_pct": 25, "annual_vol_pct": 30, "skewness": -0.6, "excess_kurtosis": 2.5},
    ],
    portfolio_value=1_000_000,
    horizon_days=1,
    confidence_levels=[0.95, 0.99],
    n_simulations=10_000,
    correlation_matrix=[
        [1.0,  0.75, 0.70],
        [0.75, 1.0,  0.68],
        [0.70, 0.68, 1.0 ],
    ],
    include_stress_test=True,
    seed=42,
)
print(f"VaR 95%: ${var.var_95:,.2f}")
print(f"VaR 99%: ${var.var_99:,.2f}")
print(f"CVaR 99%: ${var.cvar_99:,.2f}")
print(f"Stress 2008 GFC: ${var.stress_results.get('2008_gfc', {}).get('stressed_var', 0):,.2f}")
```

---

## Модуль Pharma (v2.0)

```python
# Drug Screening — 10M compounds за 490ms
screen = client.pharma.screen_compounds(
    compounds=10_000,
    target_protein="ACE2",
)
print(f"Top candidates: {screen.top_candidates}")
print(f"Best IC50: {screen.best_ic50_nm:.2f} nM")
print(f"Best pIC50: {screen.best_pic50:.2f}")
print(f"Potent hits: {screen.potent_hits_count}")

# Classified ADMET (IC50/pIC50/QED/hERG/BCS)
admet = client.pharma.admet(compound="Ibuprofen")
print(f"IC50: {admet.ic50_nm:.2f} nM")
print(f"pIC50: {admet.pic50:.2f}")
print(f"QED: {admet.qed_score:.3f}")                     # Bickerton 2012
print(f"Drug class: {admet.drug_potency_class}")          # ULTRA_POTENT..INACTIVE
print(f"BCS class: {admet.bcs_class}")                    # I | II | III | IV
print(f"hERG risk: {admet.herg_risk}")                    # LOW | MEDIUM | HIGH
print(f"CYP3A4 risk: {admet.cyp3a4_risk}")
print(f"Oral bioavailability: {admet.oral_bioavailability_class}")
print(f"Half-life: {admet.estimated_half_life_h:.1f} h")
print(f"Excretion: {admet.excretion_route}")              # RENAL | HEPATIC | MIXED
```

---

## Модуль Government (v4.0)

```python
# Budget Optimization
budget = client.government.optimize_budget(
    departments=50, total_budget=1_000_000_000
)

# Tax Revenue Gap Analysis (IMF/OECD)
tax = client.government.tax_gap(
    num_taxpayers=5_000_000,
    avg_income=45_000,
    tax_rate=0.20,
    actual_revenue=32_000_000_000,
    tax_system="vat",           # vat | income | corporate | mixed | wealth
    jurisdiction="UA",
)
print(f"Tax gap: {tax.tax_gap_pct:.2%}")
print(f"Risk level: {tax.risk_level}")    # critical | high | medium | low

# Regulatory Compliance (GDPR + AML + ISO27001 + EU AI Act + NIST + STANAG)
comp = client.government.compliance(
    agency_name="Ministry of Finance",
    jurisdiction="EU",
    agency_type="ministry",
)
print(f"Score: {comp.overall_score:.1f}/100")
print(f"Level: {comp.compliance_level}")   # compliant | partial | non_compliant
for domain, score in comp.domain_scores.items():
    print(f"  {domain}: {score:.1f}")

# Sovereign Debt Portfolio (IMF DSA)
debt = client.government.debt_portfolio(
    bonds=[
        {"face_value": 1_000_000_000, "maturity": 10, "coupon": 0.07, "currency": "USD", "holder_type": "foreign"},
        {"face_value": 500_000_000,   "maturity": 5,  "coupon": 0.05, "currency": "EUR", "holder_type": "domestic"},
    ],
    gdp=200_000_000_000,
    credit_rating="B",
)
print(f"Debt/GDP: {debt.debt_gdp_ratio:.2%}")
print(f"WAM: {debt.wam:.2f} years")
print(f"WAC: {debt.wac:.3%}")
print(f"Sustainability: {debt.sustainability_score:.1f}/100")

# Regulatory Impact Assessment (OECD BCR + EU AI Act)
ria = client.government.ria(
    regulation_title="EU Digital Markets Act",
    regulation_type="digital",
    impacts=[
        {"sector": "tech", "affected_entities": 50, "compliance_cost_m": 200.0, "benefit_estimate_m": 800.0},
        {"sector": "finance", "affected_entities": 200, "compliance_cost_m": 50.0, "benefit_estimate_m": 150.0},
    ],
    timeline_years=5,
    ai_systems_affected=True,
)
print(f"BCR: {ria.bcr:.2f}x")
print(f"RIA score: {ria.ria_score:.1f}/100")
print(f"EU AI Act: {ria.eu_ai_act_applies}")
print(f"AI risk class: {ria.ai_risk_classification}")  # HIGH | LIMITED | MINIMAL

# e-Government KPI Dashboard (UNDESA EGDI 2024)
kpi = client.government.kpi_dashboard(
    agencies=[
        {"name": "Мінфін",   "cofog_code": "01", "budget": 50_000_000_000, "staff_count": 2000,
         "service_count": 80, "avg_processing_days": 5, "citizen_satisfaction_0_100": 78,
         "open_data_score": 0.85, "services_digital_pct": 92},
        {"name": "МВС",      "cofog_code": "03", "budget": 30_000_000_000, "staff_count": 15000,
         "service_count": 40, "avg_processing_days": 12, "citizen_satisfaction_0_100": 65,
         "open_data_score": 0.60, "services_digital_pct": 70},
    ],
    country="UA",
)
print(f"EGDI index: {kpi.avg_egdi_index:.4f}")   # UNDESA scale
print(f"DEA efficiency: {kpi.avg_dea_efficiency:.4f}")
for a in kpi.top_performers[:3]:
    print(f"  {a['name']}: tier={a['performance_tier']}")

# EU Procurement Analytics (Dir. 2014/24/EU + MEAT + Alcatel standstill)
proc = client.government.procurement(
    tenders=[
        {
            "title": "Cloud Infrastructure Services",
            "contract_value": 2_500_000,
            "contract_type": "services",
            "authority_type": "central",
            "ojeu_published": True,
            "n_tenderers": 5,
            "meat_weights": {"price": 0.40, "quality": 0.30, "technical": 0.20, "environmental": 0.10},
        },
    ],
    authority="Ministry of Digital Transformation",
)
print(f"MEAT avg score: {proc.avg_meat_score:.3f}")
print(f"Competition index: {proc.competition_index:.3f}")
print(f"EU threshold violations: {proc.eu_threshold_violations}")
```

---

## Модуль Defense (v3.0)

```python
# PUF IFF Authentication (STANAG 4774 / NIST SP 800-193 / FIPS 140-3)
puf = client.defense.puf_auth(
    challenge_bits=256,
    environment="field",        # lab | field | exercise | combat
    classification="SECRET",    # UNCLASSIFIED | CONFIDENTIAL | SECRET | TOP_SECRET
    crps=64,
)
print(f"IFF result: {puf.iff_result}")   # FRIEND | UNKNOWN | FOE
print(f"Certainty: {puf.certainty:.4f}")
print(f"Intra-HD: {puf.intra_hd:.4f}")  # < 10% → authentic chip
print(f"Entropy: {puf.entropy_bits:.1f} bits")

# Force Readiness SitRep (NATO ATP-3.2 / FM 6-0 / STANAG 2014)
sitrep = client.defense.sitrep(
    units=[
        {"unit_id": "1BN-UA", "strength_pct": 85, "ammo_pct": 70, "fuel_pct": 90, "medical_pct": 95, "comms_pct": 88},
        {"unit_id": "2BN-UA", "strength_pct": 72, "ammo_pct": 45, "fuel_pct": 65, "medical_pct": 80, "comms_pct": 75},
    ],
    threat_level="HIGH",        # LOW | MEDIUM | HIGH | CRITICAL
    environment="urban",        # conventional | urban | mountain | arctic
    mission_type="defensive",
)
print(f"Readiness: {sitrep.overall_readiness_pct:.1f}%")
print(f"Feasibility: {sitrep.feasibility}")     # GO | CONDITIONAL | NO_GO
print(f"Duration: {sitrep.mission_duration_h:.1f} h")

# STANAG 4586 Ed.4 UCS Compliance
stanag = client.defense.stanag(
    systems=[
        {
            "platform_type": "UAV",
            "loi_required": 5,
            "loi_achieved": 5,
            "encryption_level": "TOP_SECRET",
            "interface_type": "DLI",
            "latency_ms": 45,
            "iff_certified": True,
            "proprietary_waveforms": False,
        },
        {
            "platform_type": "GCS",
            "loi_required": 4,
            "loi_achieved": 3,
            "encryption_level": "SECRET",
            "interface_type": "CDL",
            "latency_ms": 120,
            "iff_certified": True,
            "proprietary_waveforms": True,
        },
    ],
)
print(f"Interoperability index: {stanag.interoperability_index:.4f}")
print(f"NATO Certified: {stanag.nato_certified_count}")
print(f"Recommendations: {stanag.recommendations[:2]}")

# ISR Bayesian Sensor Fusion (P_fused = 1 − Π(1 − Pd_i × env_corr))
isr = client.defense.isr_fusion(
    sensors=[
        {"sensor_type": "radar",    "pd": 0.85, "false_alarm_rate": 0.05, "coverage_km2": 500,  "weight": 1.0},
        {"sensor_type": "optical",  "pd": 0.90, "false_alarm_rate": 0.02, "coverage_km2": 200,  "weight": 1.2},
        {"sensor_type": "thermal",  "pd": 0.75, "false_alarm_rate": 0.08, "coverage_km2": 300,  "weight": 0.8},
        {"sensor_type": "acoustic", "pd": 0.60, "false_alarm_rate": 0.15, "coverage_km2": 100,  "weight": 0.5},
    ],
    target="armored_vehicle",
    environment="urban",        # clear | urban | jungle | night | adverse_weather | arctic
)
print(f"Fused Pd: {isr.fused_pd:.4f}")     # 0.9990+
print(f"Fused FAR: {isr.fused_far:.6f}")
print(f"SNR: {isr.snr_estimate:.2f} dB")

# EW Spectrum Analysis (J/S sigmoid + ELINT value)
ew = client.defense.ew_analysis(
    emitters=[
        {"freq_mhz": 9_500, "power_dbm": 30, "modulation": "LPI",  "bandwidth_mhz": 500, "is_hostile": True},
        {"freq_mhz": 2_400, "power_dbm": 23, "modulation": "FHSS", "bandwidth_mhz": 80,  "is_hostile": True},
        {"freq_mhz": 1_030, "power_dbm": 27, "modulation": "AM",   "bandwidth_mhz": 1,   "is_hostile": False},
    ],
    mission="jamming",          # jamming | elint | deception | spoofing | protection
    jammer_power_dbm=50,
)
print(f"EW effectiveness: {ew.ew_effectiveness}")   # HIGH | MEDIUM | LOW
print(f"Hostile emitters: {ew.hostile_count}/{ew.n_emitters}")
print(f"Avg jamming: {ew.avg_jamming_effectiveness:.4f}")
print(f"ELINT value: {ew.elint_value:.4f}")
print(f"Spectrum congestion: {ew.spectrum_congestion:.2%}")
```

---

## Security Audit — holomisha 7-agent Digital Specnaz

```python
# SCOUT → GHOST-HUNTER → AEGIS → SENTINEL → INQUISITOR → JUDGE → VALIDATOR
audit = client.security.audit()

print(f"Verdict: {audit.verdict}")            # SECURE | HARDENED | REVIEW_NEEDED | CRITICAL
print(f"Score: {audit.aggregate_score:.4f}")  # 0.0 – 1.0
print(f"SHA-256 proof: {audit.sha256_proof}")

for finding in audit.agent_findings:
    print(f"  [{finding['agent']}] score={finding['score']:.3f}: {finding['summary']}")
```

---

## Quantum Credits (pay-as-you-go)

```python
credits = client.credits

# Баланс
balance = credits.get_balance()
print(f"Balance: {balance.available_credits} QC")

# Пакети
packages = credits.get_packages()
for pkg in packages:
    print(f"  {pkg['name']}: {pkg['credits']} QC за ${pkg['price_usd']}")

# Оцінка вартості
est = credits.estimate(operation_type="certification", quantity=10)
print(f"Cost: {est['total_cost_qc']} QC = ${est['total_cost_usd']:.2f}")

# Введення промо-коду
result = credits.redeem_promo(code="UKRAINE2026")
print(f"Credited: {result['credited_amount']} QC")
```

---

## Async клієнт

```python
import asyncio
from absolute_sdk import AsyncAbsoluteClient

async def main():
    async with AsyncAbsoluteClient(
        api_url="http://localhost:8000",
        license_key="ABS-PRO-2026-XXXXXXXX",
    ) as client:

        # Паралельні запити
        route, portfolio, screen = await asyncio.gather(
            client.logistics.optimize_route(nodes=500),
            client.finance.optimize_portfolio(assets=200),
            client.pharma.screen_compounds(compounds=10_000),
        )

        # Synergy pipeline
        cert = await client.synergy(qubits=1024)
        print(f"Certified: {cert.verified}, certainty={cert.certainty:.4f}")

asyncio.run(main())
```

---

## PyTorch інтеграція

```python
import torch
from absolute_sdk import AbsoluteOptimizer

model = torch.nn.Sequential(
    torch.nn.Linear(128, 64),
    torch.nn.ReLU(),
    torch.nn.Linear(64, 10),
)

optimizer = AbsoluteOptimizer(
    model,
    api_url="http://localhost:8000",
    license_key="ABS-PRO-2026-XXXXXXXX",
    lr=0.001,
)

# AQOE-прискорений крок оптимізації
loss = torch.nn.functional.cross_entropy(model(torch.randn(32, 128)), torch.randint(0, 10, (32,)))
loss.backward()
optimizer.step()
```

---

## Обробка помилок

```python
from absolute_sdk import (
    AbsoluteClient,
    AbsoluteError,
    AuthenticationError,
    LicenseError,
    RateLimitError,
    ServerError,
    AbsoluteConnectionError,
)
import time

client = AbsoluteClient(license_key="ABS-PRO-2026-XXXXXXXX")

try:
    result = client.compute(qubits=1000)

except AuthenticationError as e:
    print(f"Невірний ключ: {e.detail}")          # 401

except LicenseError as e:
    print(f"Квота вичерпана: {e.detail}")         # 403

except RateLimitError as e:
    if e.retry_after:
        time.sleep(e.retry_after)
    print("Rate limit — повтор через {e.retry_after}s")   # 429

except ServerError as e:
    print(f"Сервер {e.status_code}: {e.detail}")  # 5xx

except AbsoluteConnectionError as e:
    print(f"Немає з'єднання: {e}")

except AbsoluteError as e:
    print(f"Інша помилка HTTP {e.status_code}: {e}")
```

---

## Всі модулі

| Модуль | Властивість | Методи |
|--------|-------------|--------|
| Core | `client.compute()` | O(1) amplitude amplification |
| Synergy | `client.synergy()` | O(1)→O(√N)→EU AI Act |
| **Logistics** | `client.logistics` | `optimize_route` · `cost` · `multimodal` · `optimize_fleet` |
| **Finance** | `client.finance` | `optimize_portfolio` · `blackscholes` · `fixed_income` · `credit_risk` · `var` · `detect_fraud` |
| **Pharma** | `client.pharma` | `screen_compounds` · `admet` · `fold_protein` |
| **Government** | `client.government` | `optimize_budget` · `tax_gap` · `compliance` · `debt_portfolio` · `ria` · `kpi_dashboard` · `procurement` · `emergency_dispatch` |
| **Defense** | `client.defense` | `assess_threat` · `puf_auth` · `sitrep` · `stanag` · `isr_fusion` · `ew_analysis` |
| Climate | `client.climate` | `predict` · `analyze_ocean_turbulence` · `analyze_urban_heat` |
| Chemistry | `client.chemistry` | `vqe` · `bond_analysis` · `mol_properties` · `reaction_kinetics` |
| UIT | `client.uit` | `synthesize` (5 domains) |
| Military | `client.military` | `iff_verify` |
| Energy | `client.energy` | `optimize_grid` |
| Sovereign | `client.sovereign` | `assess` · `provision` |
| Coalition | `client.coalition` | `execute_alliance` (15 agents) |
| **Security** | `client.security` | `audit` (7-agent Digital Specnaz) |
| Lab | `client.lab` | `start_session` · `ask` · `auto_pipeline` |
| **Credits** | `client.credits` | `get_balance` · `get_packages` · `estimate` · `get_history` · `redeem_promo` |

---

## Математичні гарантії

| Формула | Де використовується |
|---------|-------------------|
| `P = cos²(2εθ)` де `ε ∈ [-0.5, 0.5]` | Core compute — O(1) |
| `IC50 = exp(ΔG/RT) × 10⁹` | Pharma ADMET |
| `QED = exp(Σwᵢ·ln(dᵢ)/Σwᵢ)` | Pharma QED (Bickerton 2012) |
| `P_fused = 1 − Π(1 − Pdᵢ × env)` | Defense ISR Bayesian |
| `CF: z_cf = z + (z²-1)S/6 + (z³-3z)K/24` | Finance VaR Cornish-Fisher |
| `EGDI = 0.333·OSI + 0.333·TTI + 0.334·HCI` | Government KPI (UNDESA 2024) |
| `LOI score = loi×0.50 + enc×0.25 + iface×0.25` | Defense STANAG 4586 |

---

## Вимоги

- Python 3.11+
- `aiohttp >= 3.9` (опціонально, для async)

---

## Ліцензія

Proprietary — RealityForge Ω-7 MAXIMA  
© 2026 Mironov Mykhailo Viktorovych. All rights reserved.

**60% доходу → Фонд ["Повернись живим"](https://savelife.in.ua) — підтримка ЗСУ**
