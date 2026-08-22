/**
 * A.B.S.O.L.U.T.E. SDK — Industry module sub-clients
 * v4.0.0 — 19 industrial modules + PCS + expanded security
 */

import type { HttpTransport } from "./http.js";
import type {
  ClimatePredictionResult,
  DefenseEWResult,
  DefenseISRResult,
  DefensePUFResult,
  DefenseSitRepResult,
  DefenseSTANAGResult,
  FinanceBSMResult,
  FinanceCreditRiskResult,
  FinanceFixedIncomeResult,
  FinancePortfolioResult,
  FinanceVaRResult,
  GovernmentBudgetResult,
  GovernmentComplianceResult,
  GovernmentDebtResult,
  GovernmentKPIResult,
  GovernmentProcurementResult,
  GovernmentRIAResult,
  GovernmentTaxResult,
  LogisticsCostResult,
  LogisticsMultimodalResult,
  LogisticsRouteResult,
  OceanTurbulenceResult,
  PerformancePriority,
  PharmaADMETResult,
  PharmaCompound,
  PharmaExportResult,
  PharmaFoldResult,
  PharmaPhysChemResult,
  PharmaScreenResult,
  PharmaVQEResult,
  SecurityAuditResult,
  UrbanHeatResult,
} from "./types.js";

// ─── Logistics ────────────────────────────────────────────────────────────────

export class LogisticsModule {
  constructor(private readonly t: HttpTransport) { }

  optimizeRoute(options: {
    nodes: number;
    vehicleCount?: number;
    performancePriority?: PerformancePriority;
  }): Promise<LogisticsRouteResult> {
    const { nodes, vehicleCount, performancePriority = "balanced" } = options;
    return this.t.post<LogisticsRouteResult>("/api/v1/logistics/route", {
      nodes,
      qubits: nodes,
      vehicle_count: vehicleCount ?? Math.max(1, Math.floor(nodes / 10)),
      performance_priority: performancePriority,
    });
  }

  /** Transportation cost breakdown (fuel + driver EU Reg.561/2006 + toll + maintenance). */
  cost(options: {
    distanceKm: number;
    vehicleType?: string;
    cargoWeightKg?: number;
    tollZone?: string;
    performancePriority?: PerformancePriority;
  }): Promise<LogisticsCostResult> {
    const {
      distanceKm,
      vehicleType = "truck_7_5t",
      cargoWeightKg = 5000,
      tollZone = "eu",
      performancePriority = "balanced",
    } = options;
    return this.t.post<LogisticsCostResult>("/api/v1/logistics/cost", {
      distance_km: distanceKm,
      vehicle_type: vehicleType,
      cargo_weight_kg: cargoWeightKg,
      toll_zone: tollZone,
      performance_priority: performancePriority,
    });
  }

  /** Multi-modal analysis: Road vs Rail vs Sea vs Air (IATA DGR + AQOE scoring). */
  multimodal(options: {
    originCountry: string;
    destCountry: string;
    cargoWeightKg: number;
    cargoType?: string;
    urgency?: string;
    performancePriority?: PerformancePriority;
  }): Promise<LogisticsMultimodalResult> {
    const {
      originCountry,
      destCountry,
      cargoWeightKg,
      cargoType = "general",
      urgency = "standard",
      performancePriority = "balanced",
    } = options;
    return this.t.post<LogisticsMultimodalResult>("/api/v1/logistics/multimodal", {
      origin_country: originCountry,
      dest_country: destCountry,
      cargo_weight_kg: cargoWeightKg,
      cargo_type: cargoType,
      urgency,
      performance_priority: performancePriority,
    });
  }

  optimizeFleet(options: {
    vehicles: number;
    performancePriority?: PerformancePriority;
  }): Promise<Record<string, unknown>> {
    return this.t.post("/api/v1/logistics/fleet", {
      vehicles: options.vehicles,
      qubits: options.vehicles,
      performance_priority: options.performancePriority ?? "balanced",
    });
  }

  capabilities(): Promise<Record<string, unknown>> {
    return this.t.get("/api/v1/logistics/capabilities");
  }
}

// ─── Finance ──────────────────────────────────────────────────────────────────

export class FinanceModule {
  constructor(private readonly t: HttpTransport) { }

  optimizePortfolio(options: {
    assets: number;
    riskTolerance?: number;
    performancePriority?: PerformancePriority;
  }): Promise<FinancePortfolioResult> {
    const { assets, riskTolerance = 0.5, performancePriority = "balanced" } = options;
    return this.t.post<FinancePortfolioResult>("/api/v1/finance/portfolio", {
      assets,
      qubits: assets,
      risk_tolerance: riskTolerance,
      performance_priority: performancePriority,
    });
  }

  /**
   * Black-Scholes options pricing with Greeks (AQOE vol smile correction).
   *
   * Options stay in "natural" units (fractions for rates/vol, years for
   * time) — converted internally to the real server contract
   * (api/routes/finance.py::BlackScholesRequest), which is
   * underlying_price/risk_free_rate_pct/volatility_pct/time_to_expiry_days.
   * Found live 2026-08-03: every field name AND unit here was previously
   * wrong (spot_price/risk_free_rate/volatility/time_to_expiry as fractions
   * and years) — every call 422'd, this endpoint never worked.
   */
  blackscholes(options: {
    optionType: "call" | "put" | "straddle" | "strangle";
    spotPrice: number;
    strikePrice: number;
    timeToExpiry: number;
    riskFreeRate: number;
    volatility: number;
    dividendYield?: number;
    performancePriority?: PerformancePriority;
  }): Promise<FinanceBSMResult> {
    const { dividendYield = 0, performancePriority = "accuracy", ...rest } = options;
    return this.t.post<FinanceBSMResult>("/api/v1/finance/blackscholes", {
      option_type: rest.optionType,
      underlying_price: rest.spotPrice,
      strike_price: rest.strikePrice,
      time_to_expiry_days: Math.round(rest.timeToExpiry * 365),
      risk_free_rate_pct: rest.riskFreeRate * 100,
      volatility_pct: rest.volatility * 100,
      dividend_yield_pct: dividendYield * 100,
      performance_priority: performancePriority,
    });
  }

  /** Fixed income bond analysis: YTM (Newton-Raphson), duration, convexity, DV01. */
  fixedIncome(options: {
    faceValue: number;
    couponRate: number;
    maturityYears: number;
    marketPrice?: number;
    frequency?: number;
    performancePriority?: PerformancePriority;
  }): Promise<FinanceFixedIncomeResult> {
    const {
      faceValue,
      couponRate,
      maturityYears,
      marketPrice,
      frequency = 2,
      performancePriority = "accuracy",
    } = options;
    return this.t.post<FinanceFixedIncomeResult>("/api/v1/finance/fixed-income", {
      face_value: faceValue,
      coupon_rate: couponRate,
      maturity_years: maturityYears,
      market_price: marketPrice ?? faceValue,
      frequency,
      performance_priority: performancePriority,
    });
  }

  /** Credit risk scoring: Altman Z' → PD, LGD, EAD, RWA (Basel III standardized). */
  creditRisk(options: {
    workingCapital: number;
    totalAssets: number;
    retainedEarnings: number;
    ebit: number;
    bookValueEquity: number;
    totalLiabilities: number;
    revenue: number;
    collateralType?: string;
    collateralCoverage?: number;
    exposure?: number;
    countryRating?: string;
    performancePriority?: PerformancePriority;
  }): Promise<FinanceCreditRiskResult> {
    const {
      collateralType = "unsecured",
      collateralCoverage = 0,
      exposure,
      countryRating = "BBB",
      performancePriority = "accuracy",
      ...rest
    } = options;
    return this.t.post<FinanceCreditRiskResult>("/api/v1/finance/credit-risk", {
      working_capital: rest.workingCapital,
      total_assets: rest.totalAssets,
      retained_earnings: rest.retainedEarnings,
      ebit: rest.ebit,
      book_value_equity: rest.bookValueEquity,
      total_liabilities: rest.totalLiabilities,
      revenue: rest.revenue,
      collateral_type: collateralType,
      collateral_coverage: collateralCoverage,
      exposure: exposure ?? rest.totalAssets,
      country_rating: countryRating,
      performance_priority: performancePriority,
    });
  }

  /**
   * Monte Carlo VaR with Cornish-Fisher expansion + Cholesky correlation.
   * Supports 10,000 simulations, antithetic variates, true CVaR/ES.
   */
  var(options: {
    positions: Array<{
      symbol: string;
      weightPct: number;
      annualVolPct: number;
      skewness?: number;
      excessKurtosis?: number;
    }>;
    portfolioValue: number;
    horizonDays?: number;
    confidenceLevels?: number[];
    nSimulations?: number;
    correlationMatrix?: number[][];
    includeStressTest?: boolean;
    seed?: number;
    performancePriority?: PerformancePriority;
  }): Promise<FinanceVaRResult> {
    const {
      positions,
      portfolioValue,
      horizonDays = 1,
      confidenceLevels = [0.95, 0.99],
      nSimulations = 10000,
      correlationMatrix,
      includeStressTest = true,
      seed = 42,
      performancePriority = "accuracy",
    } = options;
    return this.t.post<FinanceVaRResult>("/api/v1/finance/var", {
      positions: positions.map((p) => ({
        symbol: p.symbol,
        weight_pct: p.weightPct,
        annual_vol_pct: p.annualVolPct,
        skewness: p.skewness ?? 0,
        excess_kurtosis: p.excessKurtosis ?? 0,
      })),
      portfolio_value: portfolioValue,
      horizon_days: horizonDays,
      confidence_levels: confidenceLevels,
      n_simulations: nSimulations,
      correlation_matrix: correlationMatrix,
      include_stress_test: includeStressTest,
      seed,
      performance_priority: performancePriority,
    });
  }

  detectFraud(options: {
    transactions: number;
    performancePriority?: PerformancePriority;
  }): Promise<Record<string, unknown>> {
    return this.t.post("/api/v1/finance/fraud", {
      transactions: options.transactions,
      qubits: options.transactions,
      performance_priority: options.performancePriority ?? "accuracy",
    });
  }

  capabilities(): Promise<Record<string, unknown>> {
    return this.t.get("/api/v1/finance/capabilities");
  }
}

// ─── Pharma ───────────────────────────────────────────────────────────────────

// ─── Pharma v3.0 ──────────────────────────────────────────────────────────────

/**
 * Quantum drug discovery platform with 6 submodules (Pharma v3.0):
 * - Screen: Virtual screening with IC50/pIC50/QED/PAINS/reference comparison
 * - ADMET: Categorical risk panels (A/D/M/E/T) with verdicts & suggestions
 * - PhysChem: pKa, LogS (ESOL), Henderson-Hasselbalch ionization, BCS class
 * - Fold: Protein folding with minimum energy & secondary structure
 * - VQE: Variational Quantum Eigensolver for ground-state energy
 * - Export: CSV/TSV export of screening hits
 */
export class PharmaModule {
  constructor(private readonly t: HttpTransport) { }

  /**
   * Screen compound library against target protein using O(1) amplitude amplification.
   *
   * Returns hits with IC50, pIC50, QED, potency classification, PAINS alerts,
   * Lipinski compliance, and optional reference compound comparison (ΔΔG analysis).
   *
   * @example
   * ```ts
   * const result = await client.pharma.screenCompounds({
   *   compounds: [
   *     { id: "Ibuprofen", molecular_weight: 206.3, logp: 3.97,
   *       hbd: 1, hba: 2, rotatable_bonds: 4 }
   *   ],
   *   targetProtein: "COX-2",
   *   bindingThresholdKcal: -8.0,
   *   includePains: true,
   *   referenceCompound: { name: "Celecoxib", ic50_nm: 40.0, binding_energy_kcal: -10.5 }
   * });
   * console.log(`Found ${result.hits.length} hits (${result.hit_rate_pct}% hit rate)`);
   * if (result.hits.length > 0) {
   *   const best = result.hits.reduce((a, b) =>
   *     a.binding_energy_kcal_mol < b.binding_energy_kcal_mol ? a : b
   *   );
   *   console.log(`Best: ${best.id} (IC50=${best.ic50_nm} nM)`);
   * }
   * ```
   */
  screenCompounds(options: {
    compounds: PharmaCompound[];
    targetProtein?: string;
    bindingThresholdKcal?: number;
    includePains?: boolean;
    referenceCompound?: {
      name: string;
      ic50_nm: number;
      binding_energy_kcal: number;
    };
    performancePriority?: PerformancePriority;
  }): Promise<PharmaScreenResult> {
    const {
      compounds,
      targetProtein = "ACE2",
      bindingThresholdKcal = -7.0,
      includePains = true,
      referenceCompound,
      performancePriority = "accuracy",
    } = options;

    const payload: Record<string, unknown> = {
      compounds,
      target_protein: targetProtein,
      binding_threshold_kcal: bindingThresholdKcal,
      include_pains: includePains,
      performance_priority: performancePriority,
    };
    if (referenceCompound) {
      payload.reference_compound = referenceCompound;
    }

    return this.t.post<PharmaScreenResult>("/api/v1/pharma/screen", payload);
  }

  /**
   * Predict ADMET profile with categorical risk panels for multiple compounds.
   *
   * Returns Absorption (Caco-2, BCS, bioavailability), Distribution (BBB, PPB, Vd),
   * Metabolism (CYP3A4, half-life), Excretion (route), and Toxicity (hERG, AMES,
   * hepatotoxicity) per compound, with HIGH/MEDIUM/LOW risk levels, an overall
   * verdict (PROMISING/BORDERLINE/POOR), and actionable improvement suggestions.
   *
   * @example
   * ```ts
   * const result = await client.pharma.admet({
   *   compounds: [
   *     { id: "Ibuprofen", molecular_weight: 206.3, logp: 3.97,
   *       hbd: 1, hba: 2, rotatable_bonds: 4 },
   *     { id: "Aspirin", molecular_weight: 180.2, logp: 1.19,
   *       hbd: 1, hba: 4, rotatable_bonds: 2 }
   *   ]
   * });
   * const verdicts = result.results.reduce((acc, r) => {
   *   acc[r.verdict] = (acc[r.verdict] || 0) + 1;
   *   return acc;
   * }, {} as Record<string, number>);
   * console.log(verdicts); // { PROMISING: 1, BORDERLINE: 1, POOR: 0 }
   * ```
   */
  admet(options: {
    compounds: PharmaCompound[];
    performancePriority?: PerformancePriority;
  }): Promise<PharmaADMETResult> {
    const { compounds, performancePriority = "accuracy" } = options;
    return this.t.post<PharmaADMETResult>("/api/v1/pharma/admet", {
      compounds,
      performance_priority: performancePriority,
    });
  }

  /**
   * Profile physicochemical properties: pKa, LogS, ionization states, BCS class.
   *
   * Uses QSAR-based pKa prediction, ESOL solubility (Delaney 2004),
   * Henderson-Hasselbalch ionization calculations, and BCS classification
   * (FDA, Amidon 1995). Includes formulation recommendations.
   *
   * @example
   * ```ts
   * const result = await client.pharma.physchem({
   *   compounds: [
   *     { id: "Aspirin", molecular_weight: 180.2, logp: 1.19,
   *       hbd: 1, hba: 4, rotatable_bonds: 2 }
   *   ],
   *   phTarget: 7.4
   * });
   * for (const r of result.results) {
   *   console.log(`${r.id}: pKa=${r.pka_acid}, LogS=${r.logS}, BCS=${r.bcs_class}`);
   * }
   * ```
   */
  physchem(options: {
    compounds: PharmaCompound[];
    phTarget?: number;
    performancePriority?: PerformancePriority;
  }): Promise<PharmaPhysChemResult> {
    const {
      compounds,
      phTarget = 7.4,
      performancePriority = "accuracy",
    } = options;
    return this.t.post<PharmaPhysChemResult>("/api/v1/pharma/physicochemistry", {
      compounds,
      ph_target: phTarget,
      performance_priority: performancePriority,
    });
  }

  /**
   * Predict protein folding conformation using quantum-inspired optimization.
   *
   * Returns minimum energy structure, secondary structure fractions (helix/sheet/coil),
   * melting temperature (Tm), radius of gyration (Rg), and pH/temperature corrections.
   *
   * @example
   * ```ts
   * const result = await client.pharma.foldProtein({
   *   sequence: "MKTLLILAVLQGSQASATEK",
   *   ph: 7.4,
   *   temperatureK: 310.15
   * });
   * console.log(`E_min=${result.minimum_energy} kcal/mol, Tm=${result.melting_temperature_k}K`);
   * console.log(`Secondary: ${JSON.stringify(result.secondary_structure)}`);
   * ```
   */
  foldProtein(options: {
    sequence: string;
    ph?: number;
    temperatureK?: number;
    includeDynamics?: boolean;
    performancePriority?: PerformancePriority;
  }): Promise<PharmaFoldResult> {
    const {
      sequence,
      ph = 7.4,
      temperatureK = 310.15,
      includeDynamics = false,
      performancePriority = "accuracy",
    } = options;
    return this.t.post<PharmaFoldResult>("/api/v1/pharma/fold", {
      sequence,
      ph,
      temperature_k: temperatureK,
      include_dynamics: includeDynamics,
      performance_priority: performancePriority,
    });
  }

  /**
   * Calculate molecular ground-state energy using Variational Quantum Eigensolver.
   *
   * Returns ground-state energy (Hartree/eV), HOMO-LUMO gap, convergence status,
   * and molecular orbital analysis. Supports 24 molecules and 3 basis sets.
   *
   * @example
   * ```ts
   * const result = await client.pharma.vqe({
   *   molecule: "H2O",
   *   basisSet: "sto-3g",
   *   maxIterations: 100
   * });
   * console.log(`E_0=${result.ground_state_energy_hartree} Ha`);
   * console.log(`HOMO-LUMO gap=${result.homo_lumo_gap} Ha`);
   * console.log(`Converged: ${result.converged} in ${result.iterations} iterations`);
   * ```
   */
  vqe(options: {
    molecule: string;
    basisSet?: string;
    maxIterations?: number;
    convergenceThreshold?: number;
    performancePriority?: PerformancePriority;
  }): Promise<PharmaVQEResult> {
    const {
      molecule,
      basisSet = "sto-3g",
      maxIterations = 100,
      convergenceThreshold = 1e-6,
      performancePriority = "accuracy",
    } = options;
    return this.t.post<PharmaVQEResult>("/api/v1/pharma/vqe", {
      molecule,
      basis_set: basisSet,
      max_iterations: maxIterations,
      convergence_threshold: convergenceThreshold,
      performance_priority: performancePriority,
    });
  }

  /**
   * Export screening hits to CSV/TSV format for spreadsheet analysis.
   *
   * Contains all 14 columns: ID, binding energy, IC50, pIC50, QED, potency class,
   * Lipinski compliance, drug size, oral bioavailability, selectivity index,
   * hERG risk, CYP3A4 risk, TPSA, PAINS alerts.
   *
   * @example
   * ```ts
   * // After screening
   * const screenResult = await client.pharma.screenCompounds({
   *   compounds: [...],
   *   targetProtein: "EGFR"
   * });
   * const exportResult = await client.pharma.export({
   *   hits: screenResult.hits,
   *   format: "csv",
   *   filename: "egfr_screening"
   * });
   * // Save exportResult.content to file
   * console.log(`Exported ${exportResult.row_count} hits`);
   * ```
   */
  export(options: {
    hits: Array<Record<string, unknown>>;
    format?: "csv" | "tsv";
    filename?: string;
    performancePriority?: PerformancePriority;
  }): Promise<PharmaExportResult> {
    const {
      hits,
      format = "csv",
      filename = "screening_hits",
      performancePriority = "balanced",
    } = options;
    return this.t.post<PharmaExportResult>("/api/v1/pharma/export", {
      hits,
      format,
      filename,
      performance_priority: performancePriority,
    });
  }

  /** Return pharma module capabilities and supported features. */
  capabilities(): Promise<Record<string, unknown>> {
    return this.t.get("/api/v1/pharma/capabilities");
  }
}

// ─── Government ───────────────────────────────────────────────────────────────

export class GovernmentModule {
  constructor(private readonly t: HttpTransport) { }

  optimizeBudget(options: {
    departments: number;
    totalBudget: number;
    performancePriority?: PerformancePriority;
  }): Promise<GovernmentBudgetResult> {
    const { departments, totalBudget, performancePriority = "balanced" } = options;
    return this.t.post<GovernmentBudgetResult>("/api/v1/government/budget", {
      departments,
      qubits: departments,
      total_budget: totalBudget,
      performance_priority: performancePriority,
    });
  }

  /** Tax Revenue Gap Analysis (IMF/OECD methodology). */
  taxGap(options: {
    numTaxpayers: number;
    avgIncome: number;
    taxRate: number;
    actualRevenue: number;
    taxSystem?: string;
    jurisdiction?: string;
    performancePriority?: PerformancePriority;
  }): Promise<GovernmentTaxResult> {
    const {
      numTaxpayers,
      avgIncome,
      taxRate,
      actualRevenue,
      taxSystem = "vat",
      jurisdiction = "EU",
      performancePriority = "balanced",
    } = options;
    return this.t.post<GovernmentTaxResult>("/api/v1/government/tax", {
      num_taxpayers: numTaxpayers,
      avg_income: avgIncome,
      tax_rate: taxRate,
      actual_revenue: actualRevenue,
      tax_system: taxSystem,
      jurisdiction,
      performance_priority: performancePriority,
    });
  }

  /** Regulatory Compliance Assessment (GDPR + AML + ISO27001 + EU AI Act + NIST + STANAG). */
  compliance(options: {
    agencyName: string;
    jurisdiction: string;
    agencyType: string;
    complianceLevel?: number;
    hasDataProtectionPolicy?: boolean;
    lastAuditYears?: number;
    incidentCount?: number;
    performancePriority?: PerformancePriority;
  }): Promise<GovernmentComplianceResult> {
    const {
      agencyName,
      jurisdiction,
      agencyType,
      complianceLevel = 3,
      hasDataProtectionPolicy = true,
      lastAuditYears = 1,
      incidentCount = 0,
      performancePriority = "balanced",
    } = options;
    return this.t.post<GovernmentComplianceResult>("/api/v1/government/compliance", {
      agency_name: agencyName,
      jurisdiction,
      agency_type: agencyType,
      compliance_level: complianceLevel,
      has_data_protection_policy: hasDataProtectionPolicy,
      last_audit_years: lastAuditYears,
      incident_count: incidentCount,
      performance_priority: performancePriority,
    });
  }

  /** Sovereign Debt Portfolio Management (IMF DSA methodology). */
  debtPortfolio(options: {
    bonds: Array<{
      faceValue: number;
      maturity: number;
      coupon: number;
      currency?: string;
      holderType?: string;
    }>;
    gdp: number;
    creditRating?: string;
    riskFreeRate?: number;
    performancePriority?: PerformancePriority;
  }): Promise<GovernmentDebtResult> {
    const {
      bonds,
      gdp,
      creditRating = "BBB",
      riskFreeRate = 0.04,
      performancePriority = "balanced",
    } = options;
    return this.t.post<GovernmentDebtResult>("/api/v1/government/debt", {
      bonds: bonds.map((b) => ({
        face_value: b.faceValue,
        maturity: b.maturity,
        coupon: b.coupon,
        currency: b.currency ?? "USD",
        holder_type: b.holderType ?? "foreign",
      })),
      gdp,
      credit_rating: creditRating,
      risk_free_rate: riskFreeRate,
      performance_priority: performancePriority,
    });
  }

  /** Regulatory Impact Assessment (OECD BCR methodology + EU AI Act classification). */
  ria(options: {
    regulationTitle: string;
    regulationType: string;
    impacts: Array<{
      sector: string;
      affectedEntities: number;
      complianceCostM: number;
      benefitEstimateM: number;
    }>;
    timelineYears?: number;
    discountRate?: number;
    aiSystemsAffected?: boolean;
    performancePriority?: PerformancePriority;
  }): Promise<GovernmentRIAResult> {
    const {
      regulationTitle,
      regulationType,
      impacts,
      timelineYears = 5,
      discountRate = 0.05,
      aiSystemsAffected = false,
      performancePriority = "balanced",
    } = options;
    return this.t.post<GovernmentRIAResult>("/api/v1/government/ria", {
      regulation_title: regulationTitle,
      regulation_type: regulationType,
      impacts: impacts.map((i) => ({
        sector: i.sector,
        affected_entities: i.affectedEntities,
        compliance_cost_m: i.complianceCostM,
        benefit_estimate_m: i.benefitEstimateM,
      })),
      timeline_years: timelineYears,
      discount_rate: discountRate,
      ai_systems_affected: aiSystemsAffected,
      performance_priority: performancePriority,
    });
  }

  /** e-Government KPI Dashboard (UNDESA EGDI 2024 + DEA efficiency + COFOG). */
  kpiDashboard(options: {
    agencies: Array<{
      name: string;
      cofogCode?: string;
      budget?: number;
      staffCount?: number;
      serviceCount?: number;
      avgProcessingDays?: number;
      citizenSatisfaction?: number;
      openDataScore?: number;
      servicesDigitalPct?: number;
    }>;
    country?: string;
    performancePriority?: PerformancePriority;
  }): Promise<GovernmentKPIResult> {
    const { agencies, country = "UA", performancePriority = "balanced" } = options;
    return this.t.post<GovernmentKPIResult>("/api/v1/government/kpi", {
      agencies: agencies.map((a) => ({
        name: a.name,
        cofog_code: a.cofogCode ?? "01",
        budget: a.budget ?? 100_000_000,
        staff_count: a.staffCount ?? 500,
        service_count: a.serviceCount ?? 50,
        avg_processing_days: a.avgProcessingDays ?? 10,
        citizen_satisfaction_0_100: a.citizenSatisfaction ?? 70,
        open_data_score: a.openDataScore ?? 0.6,
        services_digital_pct: a.servicesDigitalPct ?? 60,
      })),
      country,
      performance_priority: performancePriority,
    });
  }

  /** EU Procurement Analytics (Directive 2014/24/EU + MEAT scoring + Alcatel standstill). */
  procurement(options: {
    tenders: Array<{
      title: string;
      contractValue: number;
      contractType?: string;
      authorityType?: string;
      ojeuPublished?: boolean;
      nTenderers?: number;
      isSoleSource?: boolean;
      meatWeights?: {
        price?: number;
        quality?: number;
        technical?: number;
        environmental?: number;
        social?: number;
        lifecycle?: number;
      };
    }>;
    authority?: string;
    performancePriority?: PerformancePriority;
  }): Promise<GovernmentProcurementResult> {
    const { tenders, authority = "Central Government", performancePriority = "balanced" } = options;
    return this.t.post<GovernmentProcurementResult>("/api/v1/government/procurement", {
      tenders: tenders.map((tender) => ({
        title: tender.title,
        contract_value: tender.contractValue,
        contract_type: tender.contractType ?? "services",
        authority_type: tender.authorityType ?? "central",
        ojeu_published: tender.ojeuPublished ?? true,
        n_tenderers: tender.nTenderers ?? 3,
        is_sole_source: tender.isSoleSource ?? false,
        meat_weights: tender.meatWeights ?? { price: 0.4, quality: 0.3, technical: 0.3 },
      })),
      authority,
      performance_priority: performancePriority,
    });
  }

  emergencyDispatch(options: {
    units: number;
    incidents: number;
    performancePriority?: PerformancePriority;
  }): Promise<Record<string, unknown>> {
    const { units, incidents, performancePriority = "speed" } = options;
    return this.t.post("/api/v1/government/emergency", {
      units,
      incidents,
      qubits: Math.max(units, incidents),
      performance_priority: performancePriority,
    });
  }

  capabilities(): Promise<Record<string, unknown>> {
    return this.t.get("/api/v1/government/capabilities");
  }
}

// ─── Defense ──────────────────────────────────────────────────────────────────

export class DefenseModule {
  constructor(private readonly t: HttpTransport) { }

  assessThreat(options: {
    targets: number;
    performancePriority?: PerformancePriority;
  }): Promise<Record<string, unknown>> {
    return this.t.post("/api/v1/defense/threat", {
      targets: options.targets,
      qubits: options.targets,
      performance_priority: options.performancePriority ?? "speed",
    });
  }

  /** PUF-based IFF Authentication (STANAG 4774 + NIST SP 800-193 + FIPS 140-3). */
  pufAuth(options: {
    challengeBits?: number;
    environment?: string;
    classification?: string;
    crps?: number;
    performancePriority?: PerformancePriority;
  }): Promise<DefensePUFResult> {
    const {
      challengeBits = 256,
      environment = "field",
      classification = "CONFIDENTIAL",
      crps = 64,
      performancePriority = "speed",
    } = options;
    return this.t.post<DefensePUFResult>("/api/v1/defense/puf", {
      challenge_bits: challengeBits,
      environment,
      classification,
      crps,
      performance_priority: performancePriority,
    });
  }

  /** Force Readiness SitRep (NATO ATP-3.2 / FM 6-0 / STANAG 2014). */
  sitrep(options: {
    units: Array<{
      unitId: string;
      strengthPct: number;
      ammoPct: number;
      fuelPct: number;
      medicalPct?: number;
      commsPct?: number;
    }>;
    threatLevel?: string;
    environment?: string;
    missionType?: string;
    performancePriority?: PerformancePriority;
  }): Promise<DefenseSitRepResult> {
    const {
      units,
      threatLevel = "MEDIUM",
      environment = "conventional",
      missionType = "offensive",
      performancePriority = "speed",
    } = options;
    return this.t.post<DefenseSitRepResult>("/api/v1/defense/sitrep", {
      units: units.map((u) => ({
        unit_id: u.unitId,
        strength_pct: u.strengthPct,
        ammo_pct: u.ammoPct,
        fuel_pct: u.fuelPct,
        medical_pct: u.medicalPct ?? 90,
        comms_pct: u.commsPct ?? 85,
      })),
      threat_level: threatLevel,
      environment,
      mission_type: missionType,
      performance_priority: performancePriority,
    });
  }

  /** STANAG 4586 Ed.4 UCS Compliance scoring (NATO_CERTIFIED / QUALIFIED / CONDITIONAL / NON_COMPLIANT). */
  stanag(options: {
    systems: Array<{
      platformType: string;
      loiRequired: number;
      loiAchieved: number;
      encryptionLevel: string;
      interfaceType: string;
      latencyMs?: number;
      iffCertified?: boolean;
      proprietaryWaveforms?: boolean;
    }>;
    performancePriority?: PerformancePriority;
  }): Promise<DefenseSTANAGResult> {
    const { systems, performancePriority = "accuracy" } = options;
    return this.t.post<DefenseSTANAGResult>("/api/v1/defense/stanag", {
      systems: systems.map((s) => ({
        platform_type: s.platformType,
        loi_required: s.loiRequired,
        loi_achieved: s.loiAchieved,
        encryption_level: s.encryptionLevel,
        interface_type: s.interfaceType,
        latency_ms: s.latencyMs ?? 50,
        iff_certified: s.iffCertified ?? true,
        proprietary_waveforms: s.proprietaryWaveforms ?? false,
      })),
      performance_priority: performancePriority,
    });
  }

  /** ISR Sensor Fusion (Bayesian P_fused = 1 − Π(1 − Pd_i × env_corr)). */
  isrFusion(options: {
    sensors: Array<{
      sensorType: string;
      pd: number;
      falseAlarmRate: number;
      coverageKm2?: number;
      weight?: number;
    }>;
    target?: string;
    environment?: string;
    performancePriority?: PerformancePriority;
  }): Promise<DefenseISRResult> {
    const {
      sensors,
      target = "armored_vehicle",
      environment = "clear",
      performancePriority = "accuracy",
    } = options;
    return this.t.post<DefenseISRResult>("/api/v1/defense/isr", {
      sensors: sensors.map((s) => ({
        sensor_type: s.sensorType,
        pd: s.pd,
        false_alarm_rate: s.falseAlarmRate,
        coverage_km2: s.coverageKm2 ?? 100,
        weight: s.weight ?? 1.0,
      })),
      target,
      environment,
      performance_priority: performancePriority,
    });
  }

  /** EW Spectrum Analysis (J/S sigmoid + ELINT value scoring). */
  ewAnalysis(options: {
    emitters: Array<{
      freqMhz: number;
      powerDbm: number;
      modulation?: string;
      bandwidthMhz?: number;
      isHostile?: boolean;
    }>;
    mission?: string;
    jammerPowerDbm?: number;
    performancePriority?: PerformancePriority;
  }): Promise<DefenseEWResult> {
    const {
      emitters,
      mission = "jamming",
      jammerPowerDbm = 40,
      performancePriority = "accuracy",
    } = options;
    return this.t.post<DefenseEWResult>("/api/v1/defense/ew", {
      emitters: emitters.map((e) => ({
        freq_mhz: e.freqMhz,
        power_dbm: e.powerDbm,
        modulation: e.modulation ?? "AM",
        bandwidth_mhz: e.bandwidthMhz ?? 1,
        is_hostile: e.isHostile ?? false,
      })),
      mission,
      jammer_power_dbm: jammerPowerDbm,
      performance_priority: performancePriority,
    });
  }

  capabilities(): Promise<Record<string, unknown>> {
    return this.t.get("/api/v1/defense/capabilities");
  }
}

// ─── Climate ──────────────────────────────────────────────────────────────────

export class ClimateModule {
  constructor(private readonly t: HttpTransport) { }

  predict(options: {
    region: string;
    horizonHours?: number;
    disasterTypes?: string[];
    resolutionKm?: number;
    confidenceThreshold?: number;
    performancePriority?: PerformancePriority;
  }): Promise<ClimatePredictionResult> {
    const {
      region,
      horizonHours = 72,
      disasterTypes = ["hurricane", "flood", "wildfire"],
      resolutionKm = 5.0,
      confidenceThreshold = 0.97,
      performancePriority = "accuracy",
    } = options;
    return this.t.post<ClimatePredictionResult>("/api/v1/climate/predict", {
      region,
      horizon_hours: horizonHours,
      disaster_types: disasterTypes,
      resolution_km: resolutionKm,
      confidence_threshold: confidenceThreshold,
      performance_priority: performancePriority,
    });
  }

  analyzeOceanTurbulence(options: {
    latitude: number;
    longitude: number;
    depthM?: number;
    timeWindowHours?: number;
    performancePriority?: PerformancePriority;
  }): Promise<OceanTurbulenceResult> {
    const {
      latitude,
      longitude,
      depthM = 100.0,
      timeWindowHours = 24,
      performancePriority = "accuracy",
    } = options;
    return this.t.post<OceanTurbulenceResult>("/api/v1/climate/ocean-turbulence", {
      coordinates: { latitude, longitude },
      depth_m: depthM,
      time_window_hours: timeWindowHours,
      performance_priority: performancePriority,
    });
  }

  analyzeUrbanHeat(options: {
    latitude: number;
    longitude: number;
    cityAreaKm2?: number;
    buildingDensity?: number;
    vegetationFraction?: number;
    performancePriority?: PerformancePriority;
  }): Promise<UrbanHeatResult> {
    const {
      latitude,
      longitude,
      cityAreaKm2 = 100.0,
      buildingDensity = 0.6,
      vegetationFraction = 0.25,
      performancePriority = "balanced",
    } = options;
    return this.t.post<UrbanHeatResult>("/api/v1/climate/urban-heat", {
      city_coordinates: { latitude, longitude },
      city_area_km2: cityAreaKm2,
      building_density: buildingDensity,
      vegetation_fraction: vegetationFraction,
      performance_priority: performancePriority,
    });
  }

  capabilities(): Promise<Record<string, unknown>> {
    return this.t.get("/api/v1/climate/capabilities");
  }
}

// ─── Chemistry ────────────────────────────────────────────────────────────────

export class ChemistryModule {
  constructor(private readonly t: HttpTransport) { }

  vqe(options: {
    molecule: string;
    basisSet?: string;
    performancePriority?: PerformancePriority;
  }): Promise<Record<string, unknown>> {
    return this.t.post("/api/v1/chemistry", {
      operation: "vqe_compute",
      molecule: options.molecule,
      basis_set: options.basisSet ?? "sto-3g",
      performance_priority: options.performancePriority ?? "accuracy",
    });
  }

  bondAnalysis(options: {
    molecule: string;
    performancePriority?: PerformancePriority;
  }): Promise<Record<string, unknown>> {
    return this.t.post("/api/v1/chemistry", {
      operation: "bond_analysis",
      molecule: options.molecule,
      performance_priority: options.performancePriority ?? "accuracy",
    });
  }

  molProperties(options: {
    molecule: string;
    performancePriority?: PerformancePriority;
  }): Promise<Record<string, unknown>> {
    return this.t.post("/api/v1/chemistry", {
      operation: "mol_properties",
      molecule: options.molecule,
      performance_priority: options.performancePriority ?? "balanced",
    });
  }

  reactionKinetics(options: {
    reaction: string;
    temperatureK?: number;
    performancePriority?: PerformancePriority;
  }): Promise<Record<string, unknown>> {
    return this.t.post("/api/v1/chemistry", {
      operation: "reaction_kinetics",
      reaction: options.reaction,
      temperature_k: options.temperatureK ?? 298.15,
      performance_priority: options.performancePriority ?? "accuracy",
    });
  }

  capabilities(): Promise<Record<string, unknown>> {
    return this.t.get("/api/v1/chemistry/capabilities");
  }
}

// ─── UIT ──────────────────────────────────────────────────────────────────────

export class UITModule {
  constructor(private readonly t: HttpTransport) { }

  synthesize(options: {
    domain: string;
    dimensions: number;
    constraints?: number[][];
    performancePriority?: PerformancePriority;
  }): Promise<Record<string, unknown>> {
    const { domain, dimensions, constraints = [], performancePriority = "accuracy" } = options;
    return this.t.post("/api/v1/uit/synthesize", {
      domain,
      dimensions,
      constraints,
      performance_priority: performancePriority,
    });
  }

  capabilities(): Promise<Record<string, unknown>> {
    return this.t.get("/api/v1/uit/capabilities");
  }
}

// ─── Military ─────────────────────────────────────────────────────────────────

export class MilitaryModule {
  constructor(private readonly t: HttpTransport) { }

  iffVerify(options: {
    challengeBits?: number;
    pufSeed?: number;
    performancePriority?: PerformancePriority;
  }): Promise<Record<string, unknown>> {
    return this.t.post("/api/v1/military/iff/verify", {
      challenge_bits: options.challengeBits ?? 256,
      puf_seed: options.pufSeed ?? 42,
      performance_priority: options.performancePriority ?? "speed",
    });
  }

  capabilities(): Promise<Record<string, unknown>> {
    return this.t.get("/api/v1/military/capabilities");
  }
}

// ─── Energy ───────────────────────────────────────────────────────────────────

export class EnergyModule {
  constructor(private readonly t: HttpTransport) { }

  /**
   * Real server contract is api/routes/energy_grid.py::GridOptRequest —
   * found live 2026-08-03 that this previously posted to the wrong path
   * (/energy/optimize, real path is /energy/grid/optimize) with wrong field
   * names (nodes/renewable_fraction as a 0-1 fraction vs the real
   * n_nodes/target_renewable_pct as a 0-100 percentage). There is also no
   * performance_priority field on the real request model.
   */
  optimizeGrid(options: {
    nodes: number;
    renewableFraction?: number;
  }): Promise<Record<string, unknown>> {
    return this.t.post("/api/v1/energy/grid/optimize", {
      n_nodes: options.nodes,
      qubits: Math.min(options.nodes, 1023),
      target_renewable_pct: (options.renewableFraction ?? 0.5) * 100,
    });
  }

  /**
   * NOTE (found live 2026-08-03, not fixed): no GET route exists anywhere
   * in api/routes/energy_grid.py — this always 404s. Left as-is pending a
   * decision on whether to add a real capabilities endpoint server-side or
   * remove this SDK method.
   */
  capabilities(): Promise<Record<string, unknown>> {
    return this.t.get("/api/v1/energy/capabilities");
  }
}

// ─── Sovereign ────────────────────────────────────────────────────────────────

export class SovereignModule {
  constructor(private readonly t: HttpTransport) { }

  assess(options: {
    threatLevel?: number;
    performancePriority?: PerformancePriority;
  }): Promise<Record<string, unknown>> {
    return this.t.post("/api/v1/sovereign/assess", {
      threat_level: options.threatLevel ?? 3,
      performance_priority: options.performancePriority ?? "accuracy",
    });
  }

  provision(options: {
    kitType?: string;
    performancePriority?: PerformancePriority;
  }): Promise<Record<string, unknown>> {
    return this.t.post("/api/v1/sovereign/kit/provision", {
      kit_type: options.kitType ?? "standard",
      performance_priority: options.performancePriority ?? "accuracy",
    });
  }

  capabilities(): Promise<Record<string, unknown>> {
    return this.t.get("/api/v1/sovereign/capabilities");
  }
}

// ─── Coalition ────────────────────────────────────────────────────────────────

export class CoalitionModule {
  constructor(private readonly t: HttpTransport) { }

  executeAlliance(options: {
    missionType: string;
    agents?: string[];
    performancePriority?: PerformancePriority;
  }): Promise<Record<string, unknown>> {
    return this.t.post("/api/v1/coalition/alliance/execute", {
      mission_type: options.missionType,
      agents: options.agents ?? [],
      performance_priority: options.performancePriority ?? "accuracy",
    });
  }

  capabilities(): Promise<Record<string, unknown>> {
    return this.t.get("/api/v1/coalition/capabilities");
  }
}

// ─── Security ─────────────────────────────────────────────────────────────────

export class SecurityModule {
  constructor(private readonly t: HttpTransport) { }

  /** holomisha 7-agent Digital Specnaz security audit (SCOUT/GHOST-HUNTER/AEGIS/SENTINEL/INQUISITOR/JUDGE/VALIDATOR). */
  audit(options: {
    scope?: string[];
    performancePriority?: PerformancePriority;
  } = {}): Promise<SecurityAuditResult> {
    const { scope = ["authentication", "authorization", "data_integrity"], performancePriority = "accuracy" } = options;
    return this.t.post<SecurityAuditResult>("/api/v1/security/audit", {
      scope,
      performance_priority: performancePriority,
    });
  }

  status(): Promise<Record<string, unknown>> {
    return this.t.get("/api/v1/security/status");
  }

  // ── Session 55: SpecnazGuard coalition ──────────────────────────────────

  /** Get SpecnazGuard coalition status — alliances, threat patterns, thresholds (public). */
  coalitionStatus(): Promise<Record<string, unknown>> {
    return this.t.get("/api/v1/security/coalition/status");
  }

  /** Manually activate a coalition alliance (admin JWT required). */
  coalitionActivate(options: {
    allianceId?: "GUARDIAN_SITE" | "SINGULARITY_GUARD";
    threatScore?: number;
  } = {}): Promise<Record<string, unknown>> {
    return this.t.post("/api/v1/security/coalition/activate", {
      alliance_id: options.allianceId ?? "GUARDIAN_SITE",
      threat_score: options.threatScore ?? 0.6,
    });
  }

  // ── Session 57: Digital Specnaz Intelligence Layer ───────────────────────

  /**
   * Full security scan: TeamSelector (NL) → TemperHardening → ProofGenerator.
   * @param scanPath Filesystem path to scan (default: current directory).
   * @param taskDescription NL task description for TeamSelector.
   * @param level Hardening level 1-8 (default: 7).
   */
  scan(options: {
    scanPath?: string;
    taskDescription?: string;
    level?: number;
  } = {}): Promise<Record<string, unknown>> {
    return this.t.post("/api/v1/security/scan", {
      scan_path: options.scanPath ?? ".",
      task_description: options.taskDescription ?? "Full security audit",
      level: options.level ?? 7,
    });
  }

  /** Get all 8 hardening level descriptions (public endpoint). */
  hardeningLevels(): Promise<Record<string, unknown>> {
    return this.t.get("/api/v1/security/hardening/levels");
  }

  /** Run TemperHardening pipeline to a specific level. */
  hardeningRun(options: {
    scanPath?: string;
    level?: number;
  } = {}): Promise<Record<string, unknown>> {
    return this.t.post("/api/v1/security/hardening/run", {
      scan_path: options.scanPath ?? ".",
      level: options.level ?? 5,
    });
  }

  // ── Session 64: Self-Healing API ─────────────────────────────────────────

  /**
   * Run Self-Healing Pipeline: Judge → Smith → Exorcist via holomisha Ψ.
   * Returns verdict, heal_approved, patches_count, proof_chain_root.
   */
  heal(options: {
    healId?: string;
    findingsOverride?: Record<string, unknown>[];
    adapterResults?: Record<string, unknown>[];
  } = {}): Promise<Record<string, unknown>> {
    const payload: Record<string, unknown> = {};
    if (options.healId) payload.heal_id = options.healId;
    if (options.findingsOverride) payload.findings_override = options.findingsOverride;
    if (options.adapterResults) payload.adapter_results = options.adapterResults;
    return this.t.post("/api/v1/security/heal", payload);
  }

  // ── Session 65: INNO-003 Immutable Audit Ledger ──────────────────────────

  /** Retrieve entries from the SHA-256 chained immutable audit ledger. */
  auditLog(options: {
    limit?: number;
    offset?: number;
    eventType?: string;
    severity?: "CRITICAL" | "HIGH" | "MEDIUM" | "LOW";
  } = {}): Promise<Record<string, unknown>> {
    const { limit = 50, offset = 0, eventType, severity } = options;
    let path = `/api/v1/security/audit-log?limit=${limit}&offset=${offset}`;
    if (eventType) path += `&event_type=${eventType}`;
    if (severity) path += `&severity=${severity}`;
    return this.t.get(path);
  }

  /** Verify integrity of the entire audit ledger (SHA-256 re-derivation). */
  auditLogVerify(): Promise<Record<string, unknown>> {
    return this.t.get("/api/v1/security/audit-log/verify");
  }

  /** Export audit ledger as NDJSON (returns raw string). */
  auditLogExport(): Promise<string> {
    return this.t.getRaw("/api/v1/security/audit-log/export");
  }
}

// ─── Lab ──────────────────────────────────────────────────────────────────────

export class LabModule {
  constructor(private readonly t: HttpTransport) { }

  startSession(options: {
    mode?: "manual" | "semi_auto" | "auto";
    userLevel?: "professional" | "beginner";
  } = {}): Promise<Record<string, unknown>> {
    return this.t.post("/api/v1/lab/session/start", {
      mode: options.mode ?? "semi_auto",
      user_level: options.userLevel ?? "professional",
    });
  }

  ask(options: {
    sessionId: string;
    message: string;
  }): Promise<Record<string, unknown>> {
    return this.t.post("/api/v1/lab/ask", {
      session_id: options.sessionId,
      message: options.message,
    });
  }

  autoPipeline(options: {
    goal: string;
    molecule?: string;
  }): Promise<Record<string, unknown>> {
    return this.t.post("/api/v1/lab/auto/run", {
      goal: options.goal,
      molecule: options.molecule,
    });
  }

  capabilities(): Promise<Record<string, unknown>> {
    return this.t.get("/api/v1/lab/capabilities");
  }
}

// ─── Credits ──────────────────────────────────────────────────────────────────

export class CreditsModule {
  constructor(private readonly t: HttpTransport) { }

  getBalance(): Promise<Record<string, unknown>> {
    return this.t.get("/api/v1/billing/credits/balance");
  }

  getPackages(): Promise<Record<string, unknown>> {
    return this.t.get("/api/v1/billing/credits/packages");
  }

  /**
   * Estimate which credit package fits a usage pattern.
   *
   * Real server endpoint (api/routes/credits.py) is a GET with query
   * params `calls_per_day`/`days` — found live 2026-08-03 that this method
   * previously POSTed `{operation_type, quantity}`, a shape the server has
   * never accepted (405 Method Not Allowed on every call).
   */
  estimate(options: {
    callsPerDay?: number;
    days?: number;
  } = {}): Promise<Record<string, unknown>> {
    const { callsPerDay = 100, days = 30 } = options;
    return this.t.get(
      `/api/v1/billing/credits/estimate?calls_per_day=${callsPerDay}&days=${days}`
    );
  }

  getHistory(options: { limit?: number } = {}): Promise<Record<string, unknown>> {
    return this.t.get(`/api/v1/billing/credits/history?limit=${options.limit ?? 20}`);
  }
}

// ─── Module Configuration (PCS) ───────────────────────────────────────────────

/**
 * Parameter Configuration System (PCS) — per-user parameter profiles.
 *
 * Priority chain: user profile values → platform defaults → schema defaults.
 * Modules: pharma, logistics, finance, defense, government, chemistry, uit
 */
export class ModuleConfigModule {
  constructor(private readonly t: HttpTransport) { }

  // ── Schema (public) ────────────────────────────────────────────────────────

  /** Get all ~160 configurable parameters across all modules (public). */
  schemaAll(): Promise<Record<string, unknown>> {
    return this.t.get("/api/v1/module-config/schema/all");
  }

  /** Get configurable parameters for a module, optionally filtered by tier. */
  schema(module: string, tier?: string): Promise<Record<string, unknown>> {
    const params = tier ? `?tier=${tier}` : "";
    return this.t.get(`/api/v1/module-config/schema/${module}${params}`);
  }

  /** Get parameters for a specific module endpoint. */
  schemaEndpoint(module: string, endpoint: string): Promise<Record<string, unknown>> {
    return this.t.get(`/api/v1/module-config/schema/${module}/${endpoint}`);
  }

  // ── Profiles (requires JWT) ────────────────────────────────────────────────

  /** List all user profiles, optionally for a specific module. */
  listProfiles(module?: string): Promise<Record<string, unknown>> {
    return module
      ? this.t.get(`/api/v1/module-config/profiles/${module}`)
      : this.t.get("/api/v1/module-config/profiles");
  }

  /** Create a new parameter profile. Returns 201 with profile_id. */
  createProfile(options: {
    module: string;
    name: string;
    description?: string;
    baseValues?: Record<string, unknown>;
  }): Promise<Record<string, unknown>> {
    return this.t.post(`/api/v1/module-config/profiles/${options.module}`, {
      name: options.name,
      description: options.description ?? "",
      base_values: options.baseValues ?? {},
    });
  }

  /** Get a specific profile including all its saved values. */
  getProfile(module: string, profileId: string): Promise<Record<string, unknown>> {
    return this.t.get(`/api/v1/module-config/profiles/${module}/${profileId}`);
  }

  /** Update profile metadata (name / description). */
  updateProfile(options: {
    module: string;
    profileId: string;
    name?: string;
    description?: string;
  }): Promise<Record<string, unknown>> {
    const payload: Record<string, unknown> = {};
    if (options.name !== undefined) payload.name = options.name;
    if (options.description !== undefined) payload.description = options.description;
    return this.t.put(
      `/api/v1/module-config/profiles/${options.module}/${options.profileId}`,
      payload,
    );
  }

  /** Delete a parameter profile (204 No Content). */
  deleteProfile(module: string, profileId: string): Promise<Record<string, unknown>> {
    return this.t.delete(
      `/api/v1/module-config/profiles/${module}/${profileId}`
    );
  }

  /** Set a profile as the active default for a module. */
  activateProfile(module: string, profileId: string): Promise<Record<string, unknown>> {
    return this.t.post(
      `/api/v1/module-config/profiles/${module}/${profileId}/activate`,
      {},
    );
  }

  /**
   * Save parameter values into a profile.
   * Values are validated: type, bounds, allowed_values, is_fixed.
   */
  updateValues(options: {
    module: string;
    profileId: string;
    values: Record<string, unknown>;
  }): Promise<Record<string, unknown>> {
    return this.t.put(
      `/api/v1/module-config/profiles/${options.module}/${options.profileId}/values`,
      { values: options.values },
    );
  }

  // ── Platform defaults (admin) ──────────────────────────────────────────────

  /** Get platform-wide default overrides for a module (public read). */
  platformDefaults(module: string): Promise<Record<string, unknown>> {
    return this.t.get(`/api/v1/module-config/platform-defaults/${module}`);
  }

  /** Set platform-wide parameter defaults (admin JWT required). */
  setPlatformDefaults(
    module: string,
    overrides: Record<string, unknown>,
  ): Promise<Record<string, unknown>> {
    return this.t.put(
      `/api/v1/module-config/platform-defaults/${module}`,
      { overrides },
    );
  }

  /** Reset all platform defaults for a module to schema defaults (admin). */
  resetPlatformDefaults(module: string): Promise<Record<string, unknown>> {
    return this.t.post(
      `/api/v1/module-config/platform-defaults/${module}/reset`,
      {},
    );
  }

  // ── Validation ─────────────────────────────────────────────────────────────

  /**
   * Validate a set of parameter values against the module schema.
   * Returns { valid, validation_errors, warnings }.
   */
  validate(
    module: string,
    values: Record<string, unknown>,
  ): Promise<Record<string, unknown>> {
    return this.t.post(`/api/v1/module-config/validate/${module}`, { values });
  }
}

// ─── Compliance (EU AI Act Article 9 + Pre-Compliance Dry Run Toolkit) ────────

/**
 * EU AI Act Article 9 assessment/certification (Etap 1-3) plus the
 * Pre-Compliance Dry Run Toolkit (Etap 6) — self-audit dry-run checks
 * for pharma/biotech/MedTech clients. Assistive tooling only. Mirrors
 * api/routes/compliance.py 1:1 (added 2026-08-23 — see audit/findings/K.md K-87).
 */
export class ComplianceModule {
  constructor(private readonly t: HttpTransport) { }

  // ── Etap 1-3: Article 9 assessment/certification ──────────────────────────

  assess(options: {
    systemId: string;
    domain: string;
    qubits?: number;
    hasLogging?: boolean;
    hasHumanOversight?: boolean;
    energyKwh?: number;
    description?: string;
  }): Promise<Record<string, unknown>> {
    const {
      systemId, domain, qubits = 1023, hasLogging = true,
      hasHumanOversight = true, energyKwh = 0.0001, description,
    } = options;
    const body: Record<string, unknown> = {
      system_id: systemId, domain, qubits,
      has_logging: hasLogging, has_human_oversight: hasHumanOversight,
      energy_kwh: energyKwh,
    };
    if (description) body.description = description;
    return this.t.post("/api/v1/compliance/article9/assess", body);
  }

  report(assessmentId: string): Promise<Record<string, unknown>> {
    return this.t.get(`/api/v1/compliance/article9/report/${assessmentId}`);
  }

  gapAnalysis(assessmentId: string): Promise<Record<string, unknown>> {
    return this.t.get(`/api/v1/compliance/article9/gap-analysis/${assessmentId}`);
  }

  certify(options: {
    systemId: string;
    assessmentId: string;
    includeEvidencePackage?: boolean;
    includeAiComponents?: boolean;
    includeDeclarationTemplate?: boolean;
  }): Promise<Record<string, unknown>> {
    const {
      systemId, assessmentId, includeEvidencePackage = false,
      includeAiComponents = false, includeDeclarationTemplate = false,
    } = options;
    return this.t.post("/api/v1/compliance/article9/certify", {
      system_id: systemId, assessment_id: assessmentId,
      include_evidence_package: includeEvidencePackage,
      include_ai_components: includeAiComponents,
      include_declaration_template: includeDeclarationTemplate,
    });
  }

  fullPackage(options: {
    systemId: string;
    domain: string;
    qubits?: number;
    hasLogging?: boolean;
    hasHumanOversight?: boolean;
    energyKwh?: number;
    description?: string;
    includeAiComponents?: boolean;
  }): Promise<Record<string, unknown>> {
    const {
      systemId, domain, qubits = 1023, hasLogging = true,
      hasHumanOversight = true, energyKwh = 0.0001, description,
      includeAiComponents = false,
    } = options;
    const body: Record<string, unknown> = {
      system_id: systemId, domain, qubits,
      has_logging: hasLogging, has_human_oversight: hasHumanOversight,
      energy_kwh: energyKwh, include_ai_components: includeAiComponents,
    };
    if (description) body.description = description;
    return this.t.post("/api/v1/compliance/article9/full-package", body);
  }

  standards(): Promise<Record<string, unknown>> {
    return this.t.get("/api/v1/compliance/standards");
  }

  domains(): Promise<Record<string, unknown>> {
    return this.t.get("/api/v1/compliance/domains");
  }

  // ── Etap 6: Pre-Compliance Dry Run Toolkit ─────────────────────────────────

  pipelineDriftScan(options: {
    sourceCode: string;
    filename?: string;
    hitVariableNames?: string[];
  }): Promise<Record<string, unknown>> {
    const { sourceCode, filename = "client_pipeline", hitVariableNames } = options;
    const body: Record<string, unknown> = { source_code: sourceCode, filename };
    if (hitVariableNames) body.hit_variable_names = hitVariableNames;
    return this.t.post("/api/v1/compliance/pipeline-drift/scan", body);
  }

  dataProvenanceCheck(options: {
    datasetId: string;
    domain: string;
    designChoices?: string;
    collectionOriginAndPurpose?: string;
    preparationOperations?: string;
    dataAssumptions?: string;
    availabilityQuantitySuitability?: string;
    biasExamination?: string;
    biasMitigationMeasures?: string;
    dataGapsAndSolutions?: string;
    qualityAttestation?: boolean;
    contextCharacteristics?: boolean;
  }): Promise<Record<string, unknown>> {
    const { datasetId, domain, ...rest } = options;
    const body: Record<string, unknown> = { dataset_id: datasetId, domain };
    const keyMap: Record<string, string> = {
      designChoices: "design_choices",
      collectionOriginAndPurpose: "collection_origin_and_purpose",
      preparationOperations: "preparation_operations",
      dataAssumptions: "data_assumptions",
      availabilityQuantitySuitability: "availability_quantity_suitability",
      biasExamination: "bias_examination",
      biasMitigationMeasures: "bias_mitigation_measures",
      dataGapsAndSolutions: "data_gaps_and_solutions",
      qualityAttestation: "quality_attestation",
      contextCharacteristics: "context_characteristics",
    };
    for (const [k, v] of Object.entries(rest)) {
      if (v !== undefined) body[keyMap[k]] = v;
    }
    return this.t.post("/api/v1/compliance/data-provenance/check", body);
  }

  humanOversightCheck(options: {
    systemId: string;
    domain: string;
    involvesBiometricIdentification?: boolean;
    monitoringAndAnomalyDetection?: string;
    automationBiasAwareness?: string;
    outputInterpretationCapability?: string;
    overrideMechanism?: string;
    stopMechanism?: string;
    twoPersonBiometricVerification?: string;
  }): Promise<Record<string, unknown>> {
    const {
      systemId, domain, involvesBiometricIdentification = false, ...rest
    } = options;
    const body: Record<string, unknown> = {
      system_id: systemId, domain,
      involves_biometric_identification: involvesBiometricIdentification,
    };
    const keyMap: Record<string, string> = {
      monitoringAndAnomalyDetection: "monitoring_and_anomaly_detection",
      automationBiasAwareness: "automation_bias_awareness",
      outputInterpretationCapability: "output_interpretation_capability",
      overrideMechanism: "override_mechanism",
      stopMechanism: "stop_mechanism",
      twoPersonBiometricVerification: "two_person_biometric_verification",
    };
    for (const [k, v] of Object.entries(rest)) {
      if (v !== undefined) body[keyMap[k]] = v;
    }
    return this.t.post("/api/v1/compliance/human-oversight/check", body);
  }

  dataBiasCheck(datasetId: string, smiles: string[]): Promise<Record<string, unknown>> {
    return this.t.post("/api/v1/compliance/data-bias/check", {
      dataset_id: datasetId, smiles,
    });
  }

  uncertaintyQuantificationCheck(
    smiles: string,
    model: string,
  ): Promise<Record<string, unknown>> {
    return this.t.post("/api/v1/compliance/uncertainty-quantification/check", {
      smiles, model,
    });
  }

  auditTrailCheck(
    sampleRecords: Record<string, unknown>[],
  ): Promise<Record<string, unknown>> {
    return this.t.post("/api/v1/compliance/audit-trail/check", {
      sample_records: sampleRecords,
    });
  }

  genomicSanitizerCheck(text: string): Promise<Record<string, unknown>> {
    return this.t.post("/api/v1/compliance/genomic-sanitizer/check", { text });
  }

  representationRobustnessCheck(options: {
    smiles: string;
    model: string;
    nVariants?: number;
  }): Promise<Record<string, unknown>> {
    const { smiles, model, nVariants = 10 } = options;
    return this.t.post("/api/v1/compliance/representation-robustness/check", {
      smiles, model, n_variants: nVariants,
    });
  }

  featureAttributionCheck(options: {
    smiles: string;
    model: string;
    topK?: number;
  }): Promise<Record<string, unknown>> {
    const { smiles, model, topK = 10 } = options;
    return this.t.post("/api/v1/compliance/feature-attribution/check", {
      smiles, model, top_k: topK,
    });
  }

  engineConsensusCheck(nQubits: number): Promise<Record<string, unknown>> {
    return this.t.post("/api/v1/compliance/engine-consensus/check", {
      n_qubits: nQubits,
    });
  }
}
