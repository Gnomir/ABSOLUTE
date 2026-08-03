/**
 * A.B.S.O.L.U.T.E. SDK — TypeScript types
 * v3.0.0 — 18 industrial modules
 */

export type PerformancePriority = "speed" | "balanced" | "accuracy";

// ─── Core result models ───────────────────────────────────────────────────────

export interface AmplitudeResult {
  qubits: number;
  probability: number;
  amplitude_x: number;
  amplitude_y: number;
  dominant_amplitude: number;
  engine: string;
  ops_per_second: number;
  complexity: string;
  execution_time_ms: number;
  [key: string]: unknown;
}

export interface HealthResult {
  status: string;
  engine: string;
  uptime_seconds: number;
  total_computations: number;
  rust_available: boolean;
  wasm_available: boolean;
  redis_connected: boolean;
  version: string;
  [key: string]: unknown;
}

export interface BenchmarkResult {
  engine: string;
  qubits: number;
  ops_per_sec: number;
  execution_time_ms: number;
  complexity: string;
}

export interface BenchmarkResponse {
  benchmarks: BenchmarkResult[];
}

export interface SynergyResult {
  verified: boolean;
  certainty: number;
  complexity: string;
  transport: string;
  certificate_id: string;
  [key: string]: unknown;
}

// ─── Logistics models ─────────────────────────────────────────────────────────

export interface LogisticsRouteResult {
  nodes: number;
  optimal_route_efficiency: number;
  fuel_savings_pct: number;
  time_savings_pct: number;
  engine: string;
  execution_time_ms: number;
  [key: string]: unknown;
}

export interface LogisticsCostResult {
  distance_km: number;
  total_cost: number;
  cost_per_km: number;
  cost_per_delivery: number;
  fuel_cost: number;
  driver_cost: number;
  toll_cost: number;
  vehicle_type: string;
  co2_emissions_kg: number;
  engine: string;
  execution_time_ms: number;
  [key: string]: unknown;
}

export interface LogisticsMultimodalResult {
  recommended_mode: string;
  mode_comparison: Record<string, unknown>[];
  cost_savings_pct: number;
  co2_reduction_pct: number;
  engine: string;
  execution_time_ms: number;
  [key: string]: unknown;
}

// ─── Finance models ───────────────────────────────────────────────────────────

export interface FinancePortfolioResult {
  assets: number;
  expected_return: number;
  sharpe_ratio: number;
  risk_score: number;
  max_drawdown: number;
  engine: string;
  execution_time_ms: number;
  [key: string]: unknown;
}

// Found live 2026-08-03: no `option_type`/`engine`/`price` fields exist in
// the real response, and the Greeks are nested under `greeks`, not
// top-level. Fixed to match api/routes/finance.py::blackscholes exactly.
export interface FinanceBSMResult {
  status: string;
  quantum_engine: string;
  option_price: number;
  call_price: number;
  put_price: number;
  d1: number;
  d2: number;
  greeks: {
    delta: number;
    gamma: number;
    vega: number;
    theta: number;
    rho: number;
  };
  moneyness: string;
  computation_time_ms: number;
  [key: string]: unknown;
}

export interface FinanceFixedIncomeResult {
  face_value: number;
  price: number;
  ytm: number;
  macaulay_duration: number;
  modified_duration: number;
  convexity: number;
  dv01: number;
  engine: string;
  execution_time_ms: number;
  [key: string]: unknown;
}

export interface FinanceCreditRiskResult {
  altman_z_score: number;
  probability_of_default: number;
  lgd: number;
  ead: number;
  expected_loss: number;
  rwa: number;
  capital_requirement: number;
  credit_rating: string;
  engine: string;
  execution_time_ms: number;
  [key: string]: unknown;
}

export interface FinanceVaRResult {
  portfolio_value: number;
  var_95: number;
  var_99: number;
  cvar_95: number;
  cvar_99: number;
  horizon_days: number;
  n_simulations: number;
  stress_results: Record<string, unknown>;
  engine: string;
  execution_time_ms: number;
  [key: string]: unknown;
}

// ─── Pharma v3.0 models ───────────────────────────────────────────────────────

export interface PharmaCompound {
  id: string;
  molecular_weight: number;
  logp: number;
  hbd: number;
  hba: number;
  rotatable_bonds: number;
}

export interface PharmaHit {
  id: string;
  binding_energy_kcal_mol: number;
  ic50_nm: number;
  pic50: number;
  drug_potency_class: string;
  qed_score: number;
  lipinski_compliant: boolean;
  drug_size_class: string;
  oral_bioavailability_class: string;
  selectivity_index: number;
  herg_risk: string;
  cyp3a4_risk: string;
  tpsa_estimate_A2: number;
  pains_alert: {
    type: string;
    count: number;
    details: string[];
  };
  [key: string]: unknown;
}

export interface PharmaReferenceComparison {
  compound: string;
  reference_name: string;
  relative_potency: number;
  delta_delta_g_kcal: number;
  [key: string]: unknown;
}

export interface PharmaScreenResult {
  status: string;
  quantum_engine: string;
  compounds_screened: number;
  qubits_used: number;
  hits: PharmaHit[];
  hit_rate_pct: number;
  best_binding_energy: number;
  best_ic50_nm: number;
  best_pic50: number;
  potent_hits_count: number;
  pains_flagged_count: number;
  reference_compound_name: string | null;
  avg_screening_time_us: number;
  computation_time_ms: number;
  precision_proof: Record<string, unknown> | null;
  entanglement_analysis: Record<string, unknown> | null;
  regulatory: Record<string, unknown> | null;
  [key: string]: unknown;
}

export interface PharmaADMETEntry {
  id: string;
  // Absorption
  caco2_class: 'HIGH' | 'MEDIUM' | 'LOW';
  estimated_bioavailability_pct: number;
  bcs_class: 'I' | 'II' | 'III' | 'IV';
  // Distribution
  bbb_class: 'CNS+' | 'CNS-';
  plasma_protein_binding_pct: number;
  vd_l_kg: number;
  // Metabolism
  cyp3a4_risk: 'HIGH' | 'MEDIUM' | 'LOW';
  metabolic_stability: 'HIGH' | 'MEDIUM' | 'LOW';
  estimated_half_life_h: number;
  // Excretion
  excretion_route: 'RENAL' | 'HEPATIC' | 'MIXED';
  // Toxicity
  herg_risk: 'HIGH' | 'MEDIUM' | 'LOW';
  ames_mutagenicity_risk: 'HIGH' | 'MEDIUM' | 'LOW';
  hepatotoxicity_risk: 'HIGH' | 'MEDIUM' | 'LOW';
  // Overall
  overall_drug_likeness: number;
  verdict: 'PROMISING' | 'BORDERLINE' | 'POOR';
  improvement_suggestions: string[];
  [key: string]: unknown;
}

export interface PharmaADMETResult {
  status: string;
  quantum_engine: string;
  compounds_analyzed: number;
  qubits_used: number;
  results: PharmaADMETEntry[];
  computation_time_ms: number;
  regulatory: Record<string, unknown> | null;
  [key: string]: unknown;
}

export interface PharmaPhysChemResult {
  compounds_analyzed: number;
  results: {
    id: string;
    pka_acid: number | null;
    pka_base: number | null;
    logS: number;
    solubility_class: string;
    ionization_state: 'NEUTRAL' | 'ANION' | 'CATION' | 'ZWITTERION';
    bcs_class: string;
    formulation_recommendations: string[];
  }[];
  ph_target: number;
  engine: string;
  execution_time_ms: number;
  [key: string]: unknown;
}

export interface PharmaFoldResult {
  sequence_length: number;
  minimum_energy: number;
  secondary_structure: {
    helix: number;
    sheet: number;
    coil: number;
  };
  melting_temperature_k: number;
  radius_of_gyration_A: number;
  ph_correction: number;
  temperature_correction: number;
  engine: string;
  execution_time_ms: number;
  [key: string]: unknown;
}

export interface PharmaVQEResult {
  molecule: string;
  basis_set: string;
  ground_state_energy_hartree: number;
  ground_state_energy_ev: number;
  homo_energy: number;
  lumo_energy: number;
  homo_lumo_gap: number;
  converged: boolean;
  iterations: number;
  engine: string;
  execution_time_ms: number;
  [key: string]: unknown;
}

export interface PharmaExportResult {
  format: 'csv' | 'tsv';
  filename: string;
  content: string;
  row_count: number;
  column_count: number;
  columns: string[];
  engine: string;
  execution_time_ms: number;
  [key: string]: unknown;
}

// ─── Government models ────────────────────────────────────────────────────────

export interface GovernmentBudgetResult {
  departments: number;
  allocation_efficiency: number;
  waste_reduction_pct: number;
  engine: string;
  execution_time_ms: number;
  [key: string]: unknown;
}

export interface GovernmentTaxResult {
  tax_system: string;
  theoretical_revenue: number;
  actual_revenue: number;
  tax_gap_pct: number;
  gap_risk_score: number;
  risk_level: string;
  engine: string;
  execution_time_ms: number;
  [key: string]: unknown;
}

export interface GovernmentComplianceResult {
  agency_name: string;
  overall_score: number;
  compliance_level: string;
  domain_scores: Record<string, number>;
  recommendations: string[];
  engine: string;
  execution_time_ms: number;
  [key: string]: unknown;
}

export interface GovernmentDebtResult {
  total_debt: number;
  debt_gdp_ratio: number;
  wam: number;
  wac: number;
  sustainability_score: number;
  risk_level: string;
  refinancing_risk: number;
  engine: string;
  execution_time_ms: number;
  [key: string]: unknown;
}

export interface GovernmentRIAResult {
  regulation_title: string;
  bcr: number;
  ria_score: number;
  net_benefit: number;
  total_cost: number;
  total_benefit: number;
  implementation_risk: string;
  eu_ai_act_applies: boolean;
  ai_risk_classification: string;
  engine: string;
  execution_time_ms: number;
  [key: string]: unknown;
}

export interface GovernmentKPIResult {
  n_agencies: number;
  avg_egdi_index: number;
  avg_dea_efficiency: number;
  top_performers: Record<string, unknown>[];
  cofog_breakdown: Record<string, number>;
  engine: string;
  execution_time_ms: number;
  [key: string]: unknown;
}

export interface GovernmentProcurementResult {
  n_tenders: number;
  avg_meat_score: number;
  competition_index: number;
  risk_breakdown: Record<string, number>;
  eu_threshold_violations: number;
  avg_tenderers: number;
  engine: string;
  execution_time_ms: number;
  [key: string]: unknown;
}

// ─── Defense models ───────────────────────────────────────────────────────────

export interface DefensePUFResult {
  challenge_bits: number;
  iff_result: string;
  authenticated: boolean;
  certainty: number;
  intra_hd: number;
  inter_hd: number;
  entropy_bits: number;
  classification: string;
  engine: string;
  execution_time_ms: number;
  [key: string]: unknown;
}

export interface DefenseSitRepResult {
  overall_readiness_pct: number;
  combat_effectiveness: number;
  logistics_score: number;
  comms_reliability_pct: number;
  feasibility: string;
  mission_duration_h: number;
  engine: string;
  execution_time_ms: number;
  [key: string]: unknown;
}

export interface DefenseSTANAGResult {
  n_systems: number;
  interoperability_index: number;
  nato_certified_count: number;
  nato_qualified_count: number;
  nato_conditional_count: number;
  non_compliant_count: number;
  recommendations: string[];
  engine: string;
  execution_time_ms: number;
  [key: string]: unknown;
}

export interface DefenseISRResult {
  n_sensors: number;
  fused_pd: number;
  fused_far: number;
  snr_estimate: number;
  environment: string;
  sensor_contributions: Record<string, unknown>[];
  engine: string;
  execution_time_ms: number;
  [key: string]: unknown;
}

export interface DefenseEWResult {
  n_emitters: number;
  spectrum_congestion: number;
  hostile_count: number;
  avg_jamming_effectiveness: number;
  elint_value: number;
  ew_effectiveness: string;
  engine: string;
  execution_time_ms: number;
  [key: string]: unknown;
}

// ─── Climate models ───────────────────────────────────────────────────────────

// Found live 2026-08-03: no disaster_types/predictions/confidence_score/
// engine fields exist in the real response — per-disaster results are
// under `risk_assessments`, each with its own `confidence`.
export interface ClimatePredictionResult {
  request_id: string;
  region: string;
  horizon_hours: number;
  risk_assessments: Array<Record<string, unknown>>;
  ocean_analysis: Record<string, unknown> | null;
  urban_analysis: Record<string, unknown> | null;
  certification_valid: boolean;
  [key: string]: unknown;
}

export interface OceanTurbulenceResult {
  latitude: number;
  longitude: number;
  depth_m: number;
  turbulence_index: number;
  wave_height_m: number;
  current_velocity_ms: number;
  engine: string;
  execution_time_ms: number;
  [key: string]: unknown;
}

export interface UrbanHeatResult {
  latitude: number;
  longitude: number;
  city_area_km2: number;
  heat_intensity_c: number;
  mitigation_strategies: string[];
  temperature_reduction_c: number;
  engine: string;
  execution_time_ms: number;
  [key: string]: unknown;
}

// ─── Security audit ───────────────────────────────────────────────────────────

// Found live 2026-08-03: every field name here was wrong — the real
// api/routes/security.py response (7-agent Digital Specnaz audit) uses
// security_verdict/overall_risk_score/summary/audit_proof, has no `engine`
// field, and reports elapsed_ms instead of execution_time_ms.
export interface SecurityAuditResult {
  audit_id: string;
  timestamp: string;
  agents_deployed: string[];
  overall_risk_score: number;
  holomisha_certainty: number;
  security_verdict: string;
  controls_validated: number;
  controls_total: number;
  audit_proof: string;
  summary: Record<string, unknown>[];
  elapsed_ms: number;
  [key: string]: unknown;
}

// ─── Misc ─────────────────────────────────────────────────────────────────────

export interface BatchComputeResponse {
  results: AmplitudeResult[];
}

// ─── Request options ──────────────────────────────────────────────────────────

export interface ClientOptions {
  /** Base URL of the A.B.S.O.L.U.T.E. API server. Default: http://localhost:8000 */
  apiUrl?: string;
  /** X-License-Key header value */
  licenseKey?: string;
  /**
   * Open AQOE Developer API key (`aqoe_live_*` or `aqoe_test_*`).
   * Takes precedence over licenseKey when both are provided.
   * Sent as `Authorization: Bearer <key>`.
   */
  developerKey?: string;
  /** Request timeout in milliseconds. Default: 30000 */
  timeout?: number;
}
