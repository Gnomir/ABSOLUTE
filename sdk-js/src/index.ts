/**
 * A.B.S.O.L.U.T.E. SDK — Public API
 * v3.0.0 — 18 industrial modules
 *
 * @packageDocumentation
 */

export { AbsoluteClient } from "./client.js";
export {
  AbsoluteConnectionError,
  AbsoluteError,
  AuthenticationError,
  LicenseError,
  RateLimitError,
  ServerError,
} from "./errors.js";

// ─── Result types ─────────────────────────────────────────────────────────────

export type {
  // Core
  AmplitudeResult,
  BatchComputeResponse,
  BenchmarkResult,
  SynergyResult,
  // Logistics
  LogisticsRouteResult,
  LogisticsCostResult,
  LogisticsMultimodalResult,
  // Finance
  FinancePortfolioResult,
  FinanceBSMResult,
  FinanceFixedIncomeResult,
  FinanceCreditRiskResult,
  FinanceVaRResult,
  // Pharma
  PharmaScreenResult,
  PharmaADMETResult,
  // Government
  GovernmentBudgetResult,
  GovernmentTaxResult,
  GovernmentComplianceResult,
  GovernmentDebtResult,
  GovernmentRIAResult,
  GovernmentKPIResult,
  GovernmentProcurementResult,
  // Defense
  DefensePUFResult,
  DefenseSitRepResult,
  DefenseSTANAGResult,
  DefenseISRResult,
  DefenseEWResult,
  // Climate
  ClimatePredictionResult,
  OceanTurbulenceResult,
  UrbanHeatResult,
  // Security
  SecurityAuditResult,
  // Misc
  ClientOptions,
  HealthResult,
  PerformancePriority,
} from "./types.js";

// ─── Module classes ───────────────────────────────────────────────────────────

export {
  ChemistryModule,
  ClimateModule,
  CoalitionModule,
  ComplianceModule,
  CreditsModule,
  DefenseModule,
  EnergyModule,
  FinanceModule,
  GovernmentModule,
  LabModule,
  LogisticsModule,
  MilitaryModule,
  PharmaModule,
  SecurityModule,
  SovereignModule,
  UITModule,
} from "./modules.js";

// ─── Mathematical tools ───────────────────────────────────────────────────────

export {
  MathModule,
  PoincareModule,
  RicciModule,
  RiemannModule,
} from "./math_tools.js";

export type {
  PoincareRegimeResult,
  RicciCurvatureResult,
  RicciSmoothResult,
  RiemannGradientResult,
  RiemannStabilityResult,
} from "./math_tools.js";
