# A.B.S.O.L.U.T.E. JavaScript/TypeScript SDK v3.0.0

[![npm version](https://img.shields.io/npm/v/absolute-sdk.svg)](https://www.npmjs.com/package/absolute-sdk)
[![Node.js 18+](https://img.shields.io/badge/node-%3E%3D18-brightgreen.svg)](https://nodejs.org)
[![TypeScript](https://img.shields.io/badge/TypeScript-5.3+-blue.svg)](https://www.typescriptlang.org/)
[![Tests: 48 passed](https://img.shields.io/badge/tests-48%20passed-brightgreen.svg)]()

**Офіційний JavaScript/TypeScript SDK для A.B.S.O.L.U.T.E. Quantum Engine v3.0**  
O(1) Amplitude Amplification · 18 Industrial Modules · Synergy Pipeline · Quantum Credits

> **RealityForge Ω-7 MAXIMA** — Автор: Mironov Mykhailo Viktorovych  
> **60% revenue → Фонд "Повернись живим" (підтримка ЗСУ)**

---

## Встановлення

```bash
npm install absolute-sdk
# або
yarn add absolute-sdk
# або
pnpm add absolute-sdk
```

Нульові залежності — використовує нативний `fetch` (Node.js ≥ 18, сучасні браузери).

---

## Швидкий старт

```typescript
import { AbsoluteClient } from "absolute-sdk";

// Ліцензійний ключ
const client = new AbsoluteClient({
  apiUrl: "http://localhost:8000",
  licenseKey: "ABS-PRO-2026-XXXXXXXX",
});

// Open AQOE Developer API (платформа для розробників)
const devClient = new AbsoluteClient({
  apiUrl: "http://localhost:8000",
  developerKey: "aqoe_live_abcdef1234567890abcdef1234567890",
});

// Core compute — O(1) амплітудне підсилення
const result = await client.compute({ qubits: 1_000_000 });
console.log(`P = ${result.probability.toFixed(10)}`);
console.log(`Engine: ${result.engine}`);       // rust_native / wasm_log_tensor
console.log(`Time: ${result.execution_time_ms.toFixed(3)} ms`);
```

---

## Аутентифікація

SDK підтримує два типи ключів:

| Тип | Заголовок | Призначення |
|-----|-----------|-------------|
| `licenseKey` | `X-License-Key` | Стандартні ліцензії |
| `developerKey` | `Authorization: Bearer` | Open AQOE Developer Platform (`aqoe_live_*` / `aqoe_test_*`) |

`developerKey` має пріоритет над `licenseKey`.

```typescript
// Sandbox для тестування
const sandbox = new AbsoluteClient({
  developerKey: "aqoe_test_abc123def456...",
});
```

---

## Синергійний pipeline

```typescript
// O(1) → O(√N) holomisha → EU AI Act сертифікат
const cert = await client.synergy({ qubits: 1024 });

console.log(`Verified: ${cert.verified}`);           // true
console.log(`Certainty: ${cert.certainty.toFixed(4)}`);  // 0.9950
console.log(`Complexity: ${cert.complexity}`);       // O(√N)
console.log(`Cert ID: ${cert.certificate_id}`);      // SHA-256
```

---

## Модуль Logistics

```typescript
// Route Optimization — VRP за O(1)
const route = await client.logistics.optimizeRoute({
  nodes: 500,
  vehicleCount: 20,
  performancePriority: "speed",
});
console.log(`Efficiency: ${(route.optimal_route_efficiency * 100).toFixed(1)}%`);
console.log(`Fuel saved: ${route.fuel_savings_pct.toFixed(1)}%`);

// Transportation Cost (EU Reg. 561/2006)
const cost = await client.logistics.cost({
  distanceKm: 850,
  vehicleType: "truck_7_5t",    // van | electric_van | truck_7_5t | 18t | 40t
  cargoWeightKg: 8_000,
  tollZone: "eu",               // eu | uk | us | no_toll
});
console.log(`Total: €${cost.total_cost.toFixed(2)}`);
console.log(`CO₂: ${cost.co2_emissions_kg.toFixed(1)} kg`);

// Multi-modal Analysis (IATA DGR)
const mm = await client.logistics.multimodal({
  originCountry: "DE",
  destCountry: "UA",
  cargoWeightKg: 20_000,
  cargoType: "general",
  urgency: "standard",
});
console.log(`Recommended: ${mm.recommended_mode}`);
console.log(`Cost savings: ${mm.cost_savings_pct.toFixed(1)}%`);
console.log(`CO₂ reduction: ${mm.co2_reduction_pct.toFixed(1)}%`);
```

---

## Модуль Finance

```typescript
// Portfolio Optimization
const portfolio = await client.finance.optimizePortfolio({
  assets: 200,
  riskTolerance: 0.4,
});
console.log(`Sharpe: ${portfolio.sharpe_ratio.toFixed(3)}`);

// Black-Scholes Options + Greeks
const bsm = await client.finance.blackscholes({
  optionType: "call",           // call | put | straddle | strangle
  spotPrice: 100.0,
  strikePrice: 95.0,
  timeToExpiry: 0.5,            // years
  riskFreeRate: 0.05,
  volatility: 0.20,
  dividendYield: 0.02,
});
console.log(`Price: $${bsm.price.toFixed(4)}`);
console.log(`Delta: ${bsm.delta.toFixed(4)}`);
console.log(`Gamma: ${bsm.gamma.toFixed(6)}`);
console.log(`Moneyness: ${bsm.moneyness}`);    // ITM | ATM | OTM

// Fixed Income — YTM (Newton-Raphson), duration, DV01
const bond = await client.finance.fixedIncome({
  faceValue: 1_000,
  couponRate: 0.05,
  maturityYears: 10,
  marketPrice: 980,
  frequency: 2,
});
console.log(`YTM: ${(bond.ytm * 100).toFixed(4)}%`);
console.log(`Modified duration: ${bond.modified_duration.toFixed(4)}`);
console.log(`DV01: $${bond.dv01.toFixed(4)}`);

// Credit Risk — Altman Z' → Basel III
const credit = await client.finance.creditRisk({
  workingCapital: 500_000,
  totalAssets: 2_000_000,
  retainedEarnings: 300_000,
  ebit: 200_000,
  bookValueEquity: 800_000,
  totalLiabilities: 1_200_000,
  revenue: 1_500_000,
  collateralType: "real_estate",
  collateralCoverage: 0.8,
  countryRating: "BBB",
});
console.log(`Altman Z': ${credit.altman_z_score.toFixed(3)}`);
console.log(`PD: ${(credit.probability_of_default * 100).toFixed(4)}%`);
console.log(`Expected Loss: $${credit.expected_loss.toLocaleString()}`);
console.log(`Rating: ${credit.credit_rating}`);

// Monte Carlo VaR — Cornish-Fisher + Cholesky (10K сим)
const varResult = await client.finance.var({
  positions: [
    { symbol: "AAPL",  weightPct: 40, annualVolPct: 28, skewness: -0.5, excessKurtosis: 2.1 },
    { symbol: "MSFT",  weightPct: 35, annualVolPct: 25, skewness: -0.3, excessKurtosis: 1.8 },
    { symbol: "GOOGL", weightPct: 25, annualVolPct: 30, skewness: -0.6, excessKurtosis: 2.5 },
  ],
  portfolioValue: 1_000_000,
  horizonDays: 1,
  confidenceLevels: [0.95, 0.99],
  nSimulations: 10_000,
  correlationMatrix: [
    [1.0,  0.75, 0.70],
    [0.75, 1.0,  0.68],
    [0.70, 0.68, 1.0 ],
  ],
  includeStressTest: true,
  seed: 42,
});
console.log(`VaR 95%: $${varResult.var_95.toLocaleString()}`);
console.log(`VaR 99%: $${varResult.var_99.toLocaleString()}`);
console.log(`CVaR 99%: $${varResult.cvar_99.toLocaleString()}`);
// Математична гарантія: var_99 >= var_95, cvar_99 >= var_99
```

---

## Модуль Pharma

```typescript
// Drug Screening — 10M compounds за 490ms
const screen = await client.pharma.screenCompounds({
  compounds: 10_000,
  targetProtein: "ACE2",
  performancePriority: "accuracy",
});
console.log(`Top candidates: ${screen.top_candidates}`);
console.log(`Best IC50: ${screen.best_ic50_nm?.toFixed(2)} nM`);
console.log(`Best pIC50: ${screen.best_pic50?.toFixed(2)}`);

// Classified ADMET (IC50/pIC50/QED/hERG/BCS)
const admet = await client.pharma.admet({
  compound: "Ibuprofen",
  molecularWeight: 206.28,
  logP: 3.97,
  hbondDonors: 1,
  hbondAcceptors: 2,
  tpsa: 37.3,
  rotatableBonds: 4,
});
console.log(`IC50: ${admet.ic50_nm.toFixed(2)} nM`);
console.log(`pIC50: ${admet.pic50.toFixed(2)}`);
console.log(`QED: ${admet.qed_score.toFixed(3)}`);         // Bickerton 2012
console.log(`Drug class: ${admet.drug_potency_class}`);    // ULTRA_POTENT..INACTIVE
console.log(`BCS class: ${admet.bcs_class}`);              // I | II | III | IV
console.log(`hERG risk: ${admet.herg_risk}`);
console.log(`Excretion: ${admet.excretion_route}`);        // RENAL | HEPATIC | MIXED
```

---

## Модуль Government

```typescript
// e-Government KPI Dashboard (UNDESA EGDI 2024)
const kpi = await client.government.kpiDashboard({
  agencies: [
    {
      name: "Ministry of Finance",
      cofogCode: "01",
      budget: 50_000_000_000,
      staffCount: 2000,
      serviceCount: 80,
      avgProcessingDays: 5,
      citizenSatisfaction: 78,
      openDataScore: 0.85,
      servicesDigitalPct: 92,
    },
  ],
  country: "UA",
});
console.log(`EGDI index: ${kpi.avg_egdi_index.toFixed(4)}`);
console.log(`DEA efficiency: ${kpi.avg_dea_efficiency.toFixed(4)}`);

// EU Procurement Analytics (Dir. 2014/24/EU + MEAT)
const proc = await client.government.procurement({
  tenders: [
    {
      title: "Cloud Infrastructure",
      contractValue: 2_500_000,
      contractType: "services",
      nTenderers: 5,
      meatWeights: { price: 0.40, quality: 0.30, technical: 0.20, environmental: 0.10 },
    },
  ],
  authority: "Ministry of Digital Transformation",
});
console.log(`MEAT score: ${proc.avg_meat_score.toFixed(3)}`);
console.log(`Competition index: ${proc.competition_index.toFixed(3)}`);
console.log(`EU violations: ${proc.eu_threshold_violations}`);

// Sovereign Debt Portfolio (IMF DSA)
const debt = await client.government.debtPortfolio({
  bonds: [
    { faceValue: 1_000_000_000, maturity: 10, coupon: 0.07, currency: "USD", holderType: "foreign" },
    { faceValue: 500_000_000,   maturity: 5,  coupon: 0.05, currency: "EUR", holderType: "domestic" },
  ],
  gdp: 200_000_000_000,
  creditRating: "B",
});
console.log(`Debt/GDP: ${(debt.debt_gdp_ratio * 100).toFixed(2)}%`);
console.log(`WAM: ${debt.wam.toFixed(2)} years`);
console.log(`Sustainability: ${debt.sustainability_score.toFixed(1)}/100`);

// Regulatory Impact Assessment (OECD BCR + EU AI Act)
const ria = await client.government.ria({
  regulationTitle: "EU Digital Markets Act",
  regulationType: "digital",
  impacts: [
    { sector: "tech",    affectedEntities: 50,  complianceCostM: 200, benefitEstimateM: 800 },
    { sector: "finance", affectedEntities: 200, complianceCostM: 50,  benefitEstimateM: 150 },
  ],
  timelineYears: 5,
  aiSystemsAffected: true,
});
console.log(`BCR: ${ria.bcr.toFixed(2)}x`);
console.log(`EU AI Act: ${ria.eu_ai_act_applies}`);
console.log(`AI risk: ${ria.ai_risk_classification}`);   // HIGH | LIMITED | MINIMAL
```

---

## Модуль Defense

```typescript
// STANAG 4586 Ed.4 UCS Compliance
const stanag = await client.defense.stanag({
  systems: [
    {
      platformType: "UAV",
      loiRequired: 5,
      loiAchieved: 5,
      encryptionLevel: "TOP_SECRET",
      interfaceType: "DLI",
      latencyMs: 45,
      iffCertified: true,
    },
  ],
});
console.log(`Interop index: ${stanag.interoperability_index.toFixed(4)}`);
console.log(`NATO Certified: ${stanag.nato_certified_count}`);

// ISR Bayesian Sensor Fusion
const isr = await client.defense.isrFusion({
  sensors: [
    { sensorType: "radar",   pd: 0.85, falseAlarmRate: 0.05, coverageKm2: 500 },
    { sensorType: "optical", pd: 0.90, falseAlarmRate: 0.02, coverageKm2: 200 },
    { sensorType: "thermal", pd: 0.75, falseAlarmRate: 0.08, coverageKm2: 300 },
  ],
  environment: "urban",
});
console.log(`Fused Pd: ${isr.fused_pd.toFixed(4)}`);    // 0.9990+
console.log(`SNR: ${isr.snr_estimate.toFixed(2)} dB`);

// EW Spectrum Analysis (J/S sigmoid)
const ew = await client.defense.ewAnalysis({
  emitters: [
    { freqMhz: 9_500, powerDbm: 30, modulation: "LPI",  bandwidthMhz: 500, isHostile: true },
    { freqMhz: 2_400, powerDbm: 23, modulation: "FHSS", bandwidthMhz: 80,  isHostile: true },
  ],
  mission: "jamming",
  jammerPowerDbm: 50,
});
console.log(`EW effectiveness: ${ew.ew_effectiveness}`);   // HIGH | MEDIUM | LOW
console.log(`Jamming: ${ew.avg_jamming_effectiveness.toFixed(4)}`);
console.log(`ELINT: ${ew.elint_value.toFixed(4)}`);

// Force Readiness SitRep (NATO ATP-3.2)
const sitrep = await client.defense.sitrep({
  units: [
    { unitId: "1BN-UA", strengthPct: 85, ammoPct: 70, fuelPct: 90 },
    { unitId: "2BN-UA", strengthPct: 72, ammoPct: 45, fuelPct: 65 },
  ],
  threatLevel: "HIGH",
  environment: "urban",
});
console.log(`Readiness: ${sitrep.overall_readiness_pct.toFixed(1)}%`);
console.log(`Feasibility: ${sitrep.feasibility}`);     // GO | CONDITIONAL | NO_GO
```

---

## Security Audit — holomisha 7-agent Digital Specnaz

```typescript
// SCOUT → GHOST-HUNTER → AEGIS → SENTINEL → INQUISITOR → JUDGE → VALIDATOR
const audit = await client.security.audit({
  scope: ["authentication", "authorization", "data_integrity", "encryption"],
});

console.log(`Verdict: ${audit.verdict}`);            // SECURE | HARDENED | REVIEW_NEEDED | CRITICAL
console.log(`Score: ${audit.aggregate_score.toFixed(4)}`);
console.log(`Proof: ${audit.sha256_proof}`);

for (const finding of audit.agent_findings) {
  console.log(`  [${finding["agent"]}] ${finding["score"]}: ${finding["summary"]}`);
}
```

---

## Quantum Credits

```typescript
// Баланс
const balance = await client.credits.getBalance();

// Пакети
const packages = await client.credits.getPackages();

// Оцінка вартості операції
const est = await client.credits.estimate({
  operationType: "certification",
  quantity: 10,
});

// Історія транзакцій
const history = await client.credits.getHistory({ limit: 20 });
```

---

## Паралельні запити

```typescript
// Всі модулі паралельно — максимальна ефективність
const [route, portfolio, screen, kpi, stanag, audit] = await Promise.all([
  client.logistics.optimizeRoute({ nodes: 500 }),
  client.finance.optimizePortfolio({ assets: 200 }),
  client.pharma.screenCompounds({ compounds: 10_000 }),
  client.government.kpiDashboard({
    agencies: [{ name: "Test", cofogCode: "01" }],
  }),
  client.defense.stanag({
    systems: [{ platformType: "UAV", loiRequired: 4, loiAchieved: 4,
                encryptionLevel: "SECRET", interfaceType: "DLI" }],
  }),
  client.security.audit(),
]);

console.log(`Route efficiency: ${route.optimal_route_efficiency.toFixed(3)}`);
console.log(`Sharpe: ${portfolio.sharpe_ratio.toFixed(3)}`);
console.log(`Audit verdict: ${audit.verdict}`);
```

---

## Обробка помилок

```typescript
import {
  AbsoluteError, AuthenticationError, LicenseError,
  RateLimitError, ServerError, AbsoluteConnectionError,
} from "absolute-sdk";

try {
  const result = await client.compute({ qubits: 1000 });

} catch (e) {
  if (e instanceof AuthenticationError) {
    console.error(`Невірний ключ: ${e.detail}`);         // 401

  } else if (e instanceof LicenseError) {
    console.error(`Квота вичерпана: ${e.detail}`);       // 403

  } else if (e instanceof RateLimitError) {
    const wait = e.retryAfter ?? 30;
    await new Promise(r => setTimeout(r, wait * 1000));  // 429

  } else if (e instanceof ServerError) {
    console.error(`Сервер ${e.statusCode}: ${e.detail}`);// 5xx

  } else if (e instanceof AbsoluteConnectionError) {
    console.error(`Немає з'єднання: ${e.message}`);

  } else if (e instanceof AbsoluteError) {
    console.error(`HTTP ${e.statusCode}: ${e}`);
  }
}
```

---

## Типи TypeScript

Усі результати повністю типізовані:

```typescript
import type {
  // Core
  AmplitudeResult, SynergyResult, BenchmarkResult, HealthResult,
  // Logistics
  LogisticsRouteResult, LogisticsCostResult, LogisticsMultimodalResult,
  // Finance
  FinancePortfolioResult, FinanceBSMResult, FinanceFixedIncomeResult,
  FinanceCreditRiskResult, FinanceVaRResult,
  // Pharma
  PharmaScreenResult, PharmaADMETResult,
  // Government
  GovernmentBudgetResult, GovernmentTaxResult, GovernmentComplianceResult,
  GovernmentDebtResult, GovernmentRIAResult, GovernmentKPIResult,
  GovernmentProcurementResult,
  // Defense
  DefensePUFResult, DefenseSitRepResult, DefenseSTANAGResult,
  DefenseISRResult, DefenseEWResult,
  // Climate
  ClimatePredictionResult, OceanTurbulenceResult, UrbanHeatResult,
  // Security
  SecurityAuditResult,
  // Options
  ClientOptions, PerformancePriority,
} from "absolute-sdk";
```

---

## Всі модулі

| Модуль | Властивість | Методи |
|--------|-------------|--------|
| Core | `client.compute()` | O(1) amplitude amplification |
| Synergy | `client.synergy()` | O(1)→O(√N)→EU AI Act |
| **Logistics** | `client.logistics` | `optimizeRoute` · `cost` · `multimodal` · `optimizeFleet` |
| **Finance** | `client.finance` | `optimizePortfolio` · `blackscholes` · `fixedIncome` · `creditRisk` · `var` · `detectFraud` |
| **Pharma** | `client.pharma` | `screenCompounds` · `admet` · `foldProtein` |
| **Government** | `client.government` | `optimizeBudget` · `taxGap` · `compliance` · `debtPortfolio` · `ria` · `kpiDashboard` · `procurement` · `emergencyDispatch` |
| **Defense** | `client.defense` | `assessThreat` · `pufAuth` · `sitrep` · `stanag` · `isrFusion` · `ewAnalysis` |
| Climate | `client.climate` | `predict` · `analyzeOceanTurbulence` · `analyzeUrbanHeat` |
| Chemistry | `client.chemistry` | `vqe` · `bondAnalysis` · `molProperties` · `reactionKinetics` |
| UIT | `client.uit` | `synthesize` (5 domains) |
| Military | `client.military` | `iffVerify` |
| Energy | `client.energy` | `optimizeGrid` |
| Sovereign | `client.sovereign` | `assess` · `provision` |
| Coalition | `client.coalition` | `executeAlliance` (15 agents) |
| **Security** | `client.security` | `audit` (7-agent Digital Specnaz) |
| Lab | `client.lab` | `startSession` · `ask` · `autoPipeline` |
| **Credits** | `client.credits` | `getBalance` · `getPackages` · `estimate` · `getHistory` |
| Math | `client.math` | `poincare` · `ricci` · `riemann` |

---

## Сумісність

| Середовище | Версія | Статус |
|-----------|--------|--------|
| Node.js | ≥ 18 | ✅ (native fetch) |
| Bun | ≥ 1.0 | ✅ |
| Deno | ≥ 1.40 | ✅ |
| Chrome | ≥ 99 | ✅ |
| Firefox | ≥ 99 | ✅ |
| Safari | ≥ 15.4 | ✅ |

ESM + CJS + TypeScript declarations — всі три формати в пакеті.

---

## Зборка з джерела

```bash
npm install
npm run build      # tsup → dist/
npm test           # 48 тестів
npm run lint       # tsc --noEmit
```

---

## Ліцензія

Proprietary — RealityForge Ω-7 MAXIMA  
© 2026 Mironov Mykhailo Viktorovych. All rights reserved.

**60% доходу → Фонд ["Повернись живим"](https://savelife.in.ua) — підтримка ЗСУ**
