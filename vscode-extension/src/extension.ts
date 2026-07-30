/**
 * A.B.S.O.L.U.T.E. Quantum Engine — VS Code Extension
 *
 * O(1) Quantum Amplitude Amplification inline compute, status bar, benchmarks.
 * RealityForge Ω-7 MAXIMA | Author: Inventor Mironov Mykhailo Viktorovych
 */

import * as http from "http";
import * as https from "https";
import * as vscode from "vscode";

// ─── Types ────────────────────────────────────────────────────────────────────

interface AmplitudeResult {
  qubits: number;
  probability: number;
  amplitude_x: number;
  amplitude_y: number;
  dominant_amplitude: number;
  engine: string;
  ops_per_second: number;
  complexity: string;
  execution_time_ms: number;
}

interface HealthResult {
  status: string;
  engine: string;
  uptime_seconds: number;
  total_computations: number;
  rust_available: boolean;
  wasm_available: boolean;
  redis_connected: boolean;
  version: string;
}

interface BenchmarkResult {
  engine: string;
  qubits: number;
  ops_per_sec: number;
  execution_time_ms: number;
  complexity: string;
}

// P0+P1+P2 Mathematical Tools types
interface PoincareRegimeResult {
  qubits: number;
  hyperbolic_radius: number;
  regime: string;
  selected_engine: string;
  formula: string;
}

interface RicciSmoothResult {
  grid_size: number[];
  iterations: number;
  convergence: boolean;
  initial_variance: number;
  final_variance: number;
  variance_reduction: number;
}

interface RiemannGradientResult {
  epsilon: number;
  theta: number;
  gradient: number;
  chart: string;
  continuity: string;
  full_gradient?: number;
}

// Climate Module types
interface ClimatePredictionResult {
  request_id: string;
  region: string;
  horizon_hours: number;
  risk_assessments: Array<{
    disaster_type: string;
    probability: number;
    confidence: number;
    risk_level: string;
    early_warning_hours: number;
    recommended_action: string;
    timestamp: number;
  }>;
  bounding_oracle_latency_ms: number;
  spatial_search_latency_ms: number;
  total_sensors_processed: number;
  timestamp: number;
}

interface OceanTurbulenceResult {
  region: { lat: number; lon: number };
  spiral_deviation: number;
  phi_resonance: number;
  turbulence_intensity: number;
  anomaly_detected: boolean;
  vortex_center: { lat: number; lon: number } | null;
  vortex_radius_km: number;
  rotation_speed_ms: number;
  timestamp: number;
}

interface UrbanHeatResult {
  city_name: string;
  current_heat_index: number;
  optimized_heat_index: number;
  heat_reduction_pct: number;
  recommended_planting_sites: Array<{
    lat: number;
    lon: number;
    priority: string;
    trees: number;
  }>;
  voronoi_cells_count: number;
  hexagonal_symmetry_score: number;
  estimated_cost_usd: number;
  lives_impacted: number;
  timestamp: number;
}

// Pharma Module types
// Pharma v3.0 types — 6 submodules (Screen, ADMET, PhysChem, Fold, VQE, Export)

interface PharmaHit {
  id: string;
  binding_energy_kcal_mol: number;
  ic50_nm: number;
  pic50: number;
  drug_potency_class: string; // ULTRA_POTENT, VERY_POTENT, POTENT, MODERATE, WEAK, INACTIVE
  qed_score: number;
  lipinski_compliant: boolean;
  drug_size_class: string;
  oral_bioavailability_class: string;
  selectivity_index: number;
  herg_risk: string; // LOW, MEDIUM, HIGH
  cyp3a4_risk: string; // LOW, MEDIUM, HIGH
  tpsa_estimate_A2: number;
  pains_alert: {
    type: string;
    count: number;
    details: string[];
  };
}

interface PharmaReferenceComparison {
  reference_name: string;
  reference_ic50_nm: number;
  reference_binding_energy_kcal: number;
  delta_delta_g_kcal: number;
  relative_potency_ratio: number;
}

interface PharmaScreenResult {
  status: string;
  target_protein: string;
  total_compounds: number;
  hits_count: number;
  binding_threshold_kcal: number;
  hits: PharmaHit[];
  reference_comparison: PharmaReferenceComparison | null;
  engine: string;
  execution_time_ms: number;
}

interface PharmaADMETPanel {
  overall: string; // GOOD, FAIR, POOR
  caco2_permeability: string; // HIGH, MEDIUM, LOW
  pgp_substrate: boolean;
  hia_percent: number;
  [key: string]: unknown;
}

interface PharmaADMETCompound {
  id: string;
  absorption: PharmaADMETPanel;
  distribution: {
    overall: string;
    bbb_penetration: string;
    plasma_protein_binding_percent: number;
    vd_l_kg: number;
    [key: string]: unknown;
  };
  metabolism: {
    overall: string;
    cyp3a4_substrate: boolean;
    cyp3a4_inhibitor: boolean;
    cyp2d6_substrate: boolean;
    metabolic_stability: string; // STABLE, MODERATE, UNSTABLE
    estimated_half_life_h: number;
    [key: string]: unknown;
  };
  excretion: {
    overall: string;
    clearance_ml_min_kg: number;
    renal_clearance_percent: number;
    primary_route: string; // renal, hepatic, biliary
    [key: string]: unknown;
  };
  toxicity: {
    overall: string;
    herg_risk: string; // LOW, MEDIUM, HIGH
    ames_mutagenicity_risk: string;
    hepatotoxicity_risk: string;
    [key: string]: unknown;
  };
  verdict: string; // GOOD, FAIR, POOR
  suggestions: string[];
}

interface PharmaADMETResult {
  status: string;
  total_compounds: number;
  results: PharmaADMETCompound[];
  engine: string;
  execution_time_ms: number;
}

interface PharmaPhysChemCompound {
  id: string;
  pka_acid: number | null;
  pka_base: number | null;
  logS: number; // ESOL solubility
  solubility_class: string; // HIGH, MEDIUM, LOW, VERY_LOW
  ionization_state: {
    ph: number;
    protonated_percent: number;
    deprotonated_percent: number;
    neutral_percent: number;
  };
  bcs_class: string; // I, II, III, IV
  formulation_recommendation: string;
}

interface PharmaPhysChemResult {
  status: string;
  total_compounds: number;
  results: PharmaPhysChemCompound[];
  engine: string;
  execution_time_ms: number;
}

interface PharmaFoldResult {
  status: string;
  sequence: string;
  sequence_length: number;
  minimum_energy: number; // kcal/mol
  secondary_structure: {
    helix: number; // fraction 0-1
    sheet: number;
    coil: number;
  };
  melting_temperature_k: number;
  radius_of_gyration_A: number;
  ph_correction: number;
  temperature_correction: number;
  engine: string;
  execution_time_ms: number;
}

interface PharmaVQEResult {
  status: string;
  molecule: string;
  basis_set: string; // sto-3g, 3-21g, 6-31g
  ground_state_energy_hartree: number;
  ground_state_energy_ev: number;
  homo_lumo_gap: number; // Hartree
  converged: boolean;
  iterations: number;
  convergence_threshold: number;
  molecular_orbitals: {
    homo: number;
    lumo: number;
  };
  engine: string;
  execution_time_ms: number;
}

interface PharmaExportResult {
  status: string;
  format: string; // csv, tsv
  filename: string;
  content: string;
  row_count: number;
  column_count: number;
  columns: string[];
  engine: string;
  execution_time_ms: number;
}

// Government Module types
interface BudgetResult {
  status: string;
  quantum_engine: string;
  departments_count: number;
  total_budget: number;
  qubits_used: number;
  optimization_score: number;
  budget_efficiency_gain_pct: number;
  equity_index: number;
  waste_reduction_pct: number;
  computation_time_ms: number;
}

interface AuditResult {
  status: string;
  quantum_engine: string;
  records_analyzed: number;
  qubits_used: number;
  flagged_count: number;
  total_flagged_value: number;
  corruption_risk_index: number;
  computation_time_ms: number;
}

interface UrbanResult {
  status: string;
  quantum_engine: string;
  nodes_analyzed: number;
  qubits_used: number;
  overloaded_nodes: number;
  computation_time_ms: number;
}

interface EmergencyResult {
  status: string;
  quantum_engine: string;
  units_count: number;
  incidents_count: number;
  qubits_used: number;
  dispatch_plan: Array<{
    incident_id: string;
    incident_type: string;
    severity: number;
    assigned_unit: string;
    distance_km: number;
    est_response_time_min: number;
    priority: string;
  }>;
  unassigned_incidents: string[];
  response_efficiency_score: number;
  avg_response_time_min: number;
  critical_incidents: number;
  computation_time_ms: number;
}

// Defense Module types
interface ThreatResult {
  status: string;
  quantum_engine: string;
  events_analyzed: number;
  qubits_used: number;
  threats_detected: number;
  threat_level: string;
  detection_confidence_pct: number;
  computation_time_ms: number;
}

// Energy Grid Module types
interface EnergyGridResult {
  status: string;
  quantum_engine: string;
  nodes_optimized: number;
  qubits_used: number;
  load_balance_score: number;
  renewable_integration_pct: number;
  cost_savings_usd: number;
  peak_reduction_pct: number;
  grid_stability_index: number;
  computation_time_ms: number;
}

// UIT Module types
interface UITResult {
  status: string;
  quantum_engine: string;
  input_channels: number;
  output_channels: number;
  qubits_used: number;
  efficiency_score: number;
  inverse_error: number;
  transduction_gain: number;
  computation_time_ms: number;
}

// ─── Finance v3.0 types ───────────────────────────────────────────────────────

interface FinanceBSMResult {
  status: string;
  option_type: string;
  price: number;
  delta: number;
  gamma: number;
  vega: number;
  theta: number;
  rho: number;
  moneyness: string;
  computation_time_ms: number;
}

interface FinanceFixedIncomeResult {
  status: string;
  bond_price: number;
  ytm_pct: number;
  duration_years: number;
  modified_duration: number;
  convexity: number;
  dv01: number;
  computation_time_ms: number;
}

interface FinanceCreditRiskResult {
  status: string;
  altman_z_score: number;
  probability_of_default_pct: number;
  lgd_pct: number;
  ead: number;
  expected_loss: number;
  risk_weight_pct: number;
  capital_requirement: number;
  credit_rating: string;
  computation_time_ms: number;
}

interface FinanceVaRResult {
  status: string;
  var_95: number;
  var_99: number;
  cvar_95: number;
  cvar_99: number;
  portfolio_value: number;
  stressed_var_99?: number;
  computation_time_ms: number;
}

// ─── Government v4.0 types ────────────────────────────────────────────────────

interface GovernmentTaxResult {
  status: string;
  tax_gap_pct: number;
  theoretical_max: number;
  actual_collected: number;
  recovery_potential: number;
  risk_level: string;
  computation_time_ms: number;
}

interface GovernmentComplianceResult {
  status: string;
  overall_score_pct: number;
  compliance_level: string;
  domain_scores: Record<string, number>;
  recommendations: string[];
  computation_time_ms: number;
}

interface GovernmentDebtResult {
  status: string;
  wam_years: number;
  wac_pct: number;
  debt_gdp_ratio_pct: number;
  sustainability_score: number;
  risk_level: string;
  refinancing_risk: number;
  computation_time_ms: number;
}

interface GovernmentRIAResult {
  status: string;
  bcr: number;
  ria_score: number;
  net_benefit_b: number;
  implementation_risk: string;
  eu_ai_act_applies: boolean;
  ai_risk_classification: string;
  computation_time_ms: number;
}

interface GovernmentKPIResult {
  status: string;
  egdi_index: number;
  avg_dea_efficiency: number;
  agencies_analyzed: number;
  advanced_count: number;
  high_count: number;
  computation_time_ms: number;
}

interface GovernmentProcurementResult {
  status: string;
  tenders_analyzed: number;
  compliant_count: number;
  non_compliant_count: number;
  competition_index: number;
  critical_risk_count: number;
  meat_avg_score: number;
  computation_time_ms: number;
}

// ─── Pharma v2.0 types ────────────────────────────────────────────────────────

interface PharmaADMETResult {
  status: string;
  compound: string;
  caco2_class: string;
  bcs_class: string;
  bbb_class: string;
  plasma_protein_binding_pct: number;
  vd_l_kg: number;
  cyp3a4_risk: string;
  metabolic_stability: string;
  estimated_half_life_h: number;
  excretion_route: string;
  herg_risk: string;
  ames_mutagenicity_risk: string;
  hepatotoxicity_risk: string;
  improvement_suggestions: string[];
  computation_time_ms: number;
}

// ─── Defense v3.0 types ───────────────────────────────────────────────────────

interface DefensePUFResult {
  status: string;
  iff_result: string;
  certainty: number;
  intra_hd: number;
  inter_hd: number;
  entropy_bits: number;
  air_gap: boolean;
  computation_time_ms: number;
}

interface DefenseSitRepResult {
  status: string;
  overall_readiness_pct: number;
  combat_effectiveness: number;
  mission_feasibility: string;
  critical_shortfalls: string[];
  duration_h: number;
  computation_time_ms: number;
}

interface DefenseSTANAGResult {
  status: string;
  interoperability_index: number;
  systems_analyzed: number;
  nato_certified_count: number;
  nato_qualified_count: number;
  non_compliant_count: number;
  recommendations: string[];
  computation_time_ms: number;
}

interface DefenseISRResult {
  status: string;
  fused_pd: number;
  fused_far: number;
  snr_estimate: number;
  sensors_fused: number;
  recommendations: string[];
  computation_time_ms: number;
}

interface DefenseEWResult {
  status: string;
  spectrum_congestion_pct: number;
  hostile_count: number;
  avg_jamming_effectiveness: number;
  elint_value_score: number;
  ew_effectiveness: string;
  computation_time_ms: number;
}

// ─── Security Audit types ─────────────────────────────────────────────────────

interface SecurityAuditResult {
  status: string;
  audit_id: string;
  verdict: string;
  aggregate_score: number;
  sha256_proof: string;
  agent_findings: Array<{ agent: string; score: number; finding: string }>;
  computation_time_ms: number;
}

// ─── Configuration ────────────────────────────────────────────────────────────

function getConfig() {
  const cfg = vscode.workspace.getConfiguration("absolute");
  return {
    apiUrl: cfg.get<string>("apiUrl", "http://localhost:8000"),
    licenseKey: cfg.get<string>("licenseKey", ""),
    developerKey: cfg.get<string>("developerKey", ""),
    defaultQubits: cfg.get<number>("defaultQubits", 1000),
    showStatusBar: cfg.get<boolean>("showStatusBar", true),
    statusBarInterval: cfg.get<number>("statusBarInterval", 30),
    inlineDecorationsEnabled: cfg.get<boolean>("inlineDecorationsEnabled", true),
    engineMode: cfg.get<string>("engineMode", "auto"),
  };
}

/** Short display label for engine mode shown in the status bar. */
function engineModeLabel(mode: string): string {
  switch (mode) {
    case "rust_native":
    case "rust":
      return "Rust";
    case "wasm":
      return "WASM";
    case "python":
      return "Py";
    default:
      return "Auto";
  }
}

// ─── HTTP helpers ─────────────────────────────────────────────────────────────

function apiRequest<T>(
  method: "GET" | "POST" | "PUT",
  path: string,
  body?: object,
  retries: number = 2
): Promise<T> {
  return new Promise((resolve, reject) => {
    const cfg = getConfig();
    const url = new URL(path, cfg.apiUrl);
    const isHttps = url.protocol === "https:";
    const lib = isHttps ? https : http;

    const payload = body ? JSON.stringify(body) : undefined;
    const headers: Record<string, string> = {
      "Content-Type": "application/json",
      Accept: "application/json",
      "User-Agent": "absolute-vscode/3.0.0",
    };
    if (cfg.developerKey) {
      headers["Authorization"] = `Bearer ${cfg.developerKey}`;
    } else if (cfg.licenseKey) {
      headers["X-License-Key"] = cfg.licenseKey;
    }
    if (cfg.engineMode && cfg.engineMode !== "auto") {
      headers["X-AQOE-Engine-Mode"] = cfg.engineMode;
    }
    if (payload) {
      headers["Content-Length"] = Buffer.byteLength(payload).toString();
    }

    const makeRequest = (attempt: number) => {
      const req = lib.request(
        {
          hostname: url.hostname,
          port: url.port || (isHttps ? 443 : 80),
          path: url.pathname + url.search,
          method,
          headers,
          timeout: 15_000, // Increased from 10s to 15s
        },
        (res) => {
          let data = "";
          res.on("data", (chunk) => (data += chunk));
          res.on("end", () => {
            try {
              if (res.statusCode && res.statusCode >= 400) {
                const errorMsg = `HTTP ${res.statusCode}: ${data.slice(0, 200)}`;

                // Retry on 5xx errors or 429 (rate limit)
                if (attempt < retries && (res.statusCode >= 500 || res.statusCode === 429)) {
                  const delay = Math.pow(2, attempt) * 1000; // Exponential backoff
                  vscode.window.showWarningMessage(
                    `A.B.S.O.L.U.T.E.: Server error ${res.statusCode}, retrying in ${delay / 1000}s...`
                  );
                  setTimeout(() => makeRequest(attempt + 1), delay);
                } else {
                  reject(new Error(errorMsg));
                }
              } else {
                resolve(JSON.parse(data) as T);
              }
            } catch {
              reject(new Error(`Invalid JSON response: ${data.slice(0, 200)}`));
            }
          });
        }
      );

      req.on("error", (err) => {
        if (attempt < retries && (err as NodeJS.ErrnoException).code === "ECONNREFUSED") {
          const delay = Math.pow(2, attempt) * 1000;
          setTimeout(() => makeRequest(attempt + 1), delay);
        } else {
          reject(err);
        }
      });

      req.on("timeout", () => {
        req.destroy();
        if (attempt < retries) {
          const delay = Math.pow(2, attempt) * 1000;
          setTimeout(() => makeRequest(attempt + 1), delay);
        } else {
          reject(new Error("Request timed out (15s)"));
        }
      });

      if (payload) {
        req.write(payload);
      }
      req.end();
    };

    makeRequest(0);
  });
}

// ─── Decorations ─────────────────────────────────────────────────────────────

const inlineDecorationType = vscode.window.createTextEditorDecorationType({
  after: {
    margin: "0 0 0 2em",
    color: new vscode.ThemeColor("editorCodeLens.foreground"),
    fontStyle: "italic",
  },
  rangeBehavior: vscode.DecorationRangeBehavior.ClosedOpen,
});

function setInlineDecoration(
  editor: vscode.TextEditor,
  range: vscode.Range,
  text: string
) {
  editor.setDecorations(inlineDecorationType, [
    {
      range,
      renderOptions: {
        after: { contentText: ` ⟨ψ| ${text}` },
      },
    },
  ]);
}

function clearDecorations(editor: vscode.TextEditor) {
  editor.setDecorations(inlineDecorationType, []);
}

// ─── Commands ─────────────────────────────────────────────────────────────────

async function computeAmplitudeForSelection() {
  const editor = vscode.window.activeTextEditor;
  if (!editor) {
    vscode.window.showWarningMessage("No active editor.");
    return;
  }

  const selection = editor.selection;
  const raw = editor.document.getText(selection).trim();
  const qubits = parseInt(raw, 10);

  if (isNaN(qubits) || qubits < 1) {
    vscode.window.showErrorMessage(
      `A.B.S.O.L.U.T.E.: Select a positive integer (qubit count). Got: "${raw}"`
    );
    return;
  }

  const cfg = getConfig();

  await vscode.window.withProgress(
    {
      location: vscode.ProgressLocation.Window,
      title: `A.B.S.O.L.U.T.E.: Computing amplitude for ${qubits} qubits…`,
    },
    async () => {
      try {
        const result = await apiRequest<AmplitudeResult>(
          "POST",
          "/api/v1/optimize/compute",
          { qubits, targets: [1.0], performance_priority: "balanced" }
        );

        const prob = (result.probability * 100).toFixed(4);
        const amp = result.dominant_amplitude.toExponential(4);
        const label = `P=${prob}% amp=${amp} [${result.engine} | ${result.ops_per_second.toLocaleString()} ops/s]`;

        if (cfg.inlineDecorationsEnabled) {
          setInlineDecoration(editor, selection, label);
          // Auto-clear after 8 seconds
          setTimeout(() => clearDecorations(editor), 8_000);
        }

        vscode.window
          .showInformationMessage(
            `⟨ψ| qubits=${qubits} → P=${prob}% amp=${amp} via ${result.engine}`,
            "Copy"
          )
          .then((action) => {
            if (action === "Copy") {
              vscode.env.clipboard.writeText(
                `qubits=${qubits} probability=${result.probability} amplitude=${result.dominant_amplitude} engine=${result.engine}`
              );
            }
          });
      } catch (err: unknown) {
        const msg = err instanceof Error ? err.message : String(err);
        vscode.window.showErrorMessage(`A.B.S.O.L.U.T.E. compute failed: ${msg}`);
      }
    }
  );
}

async function runBenchmark() {
  const panel = vscode.window.createWebviewPanel(
    "absoluteBenchmark",
    "A.B.S.O.L.U.T.E. Engine Benchmark",
    vscode.ViewColumn.Two,
    { enableScripts: false }
  );

  panel.webview.html = loadingHtml("Running engine benchmark…");

  try {
    const results = await apiRequest<{ benchmarks: BenchmarkResult[] }>(
      "POST",
      "/api/v1/benchmark",
      { iterations: 3, qubit_sizes: [100, 1024, 10_000_000] }
    );
    panel.webview.html = benchmarkHtml(results.benchmarks);
  } catch (err: unknown) {
    const msg = err instanceof Error ? err.message : String(err);
    panel.webview.html = errorHtml("Benchmark failed", msg);
  }
}

async function showHealth() {
  const panel = vscode.window.createWebviewPanel(
    "absoluteHealth",
    "A.B.S.O.L.U.T.E. System Health",
    vscode.ViewColumn.Two,
    { enableScripts: false }
  );

  panel.webview.html = loadingHtml("Fetching system health…");

  try {
    const health = await apiRequest<HealthResult>("GET", "/health");
    panel.webview.html = healthHtml(health);
  } catch (err: unknown) {
    const msg = err instanceof Error ? err.message : String(err);
    panel.webview.html = errorHtml("Health check failed", msg);
  }
}

async function openDocs() {
  const cfg = getConfig();
  const docsUrl = vscode.Uri.parse(`${cfg.apiUrl}/docs`);
  vscode.env.openExternal(docsUrl);
}

async function setApiUrl() {
  const cfg = getConfig();
  const value = await vscode.window.showInputBox({
    title: "A.B.S.O.L.U.T.E.: Set API Server URL",
    prompt: "Enter the base URL of your A.B.S.O.L.U.T.E. API server",
    value: cfg.apiUrl,
    validateInput: (v) => {
      try {
        new URL(v);
        return null;
      } catch {
        return "Invalid URL";
      }
    },
  });
  if (value !== undefined) {
    await vscode.workspace
      .getConfiguration("absolute")
      .update("apiUrl", value, vscode.ConfigurationTarget.Global);
    vscode.window.showInformationMessage(`A.B.S.O.L.U.T.E. API URL set to: ${value}`);
  }
}

async function setLicenseKey() {
  const value = await vscode.window.showInputBox({
    title: "A.B.S.O.L.U.T.E.: Set License Key",
    prompt: "Enter your A.B.S.O.L.U.T.E. license key (X-License-Key)",
    password: true,
    placeHolder: "ABS-PRO-2026-XXXXXXXX",
  });
  if (value !== undefined) {
    await vscode.workspace
      .getConfiguration("absolute")
      .update("licenseKey", value, vscode.ConfigurationTarget.Global);
    vscode.window.showInformationMessage("A.B.S.O.L.U.T.E. license key saved.");
  }
}

async function computeLogistics() {
  const input = await vscode.window.showInputBox({
    title: "A.B.S.O.L.U.T.E.: Optimize Logistics Route",
    prompt: "Number of delivery nodes (qubits)",
    value: "1000",
    validateInput: (v) =>
      isNaN(parseInt(v, 10)) || parseInt(v, 10) < 2
        ? "Enter an integer >= 2"
        : null,
  });
  if (!input) {
    return;
  }
  const qubits = parseInt(input, 10);

  await vscode.window.withProgress(
    {
      location: vscode.ProgressLocation.Notification,
      title: `A.B.S.O.L.U.T.E.: Optimizing route for ${qubits} nodes…`,
    },
    async () => {
      try {
        const result = await apiRequest<{
          optimal_route_efficiency: number;
          fuel_savings_pct: number;
          engine: string;
        }>("POST", "/api/v1/logistics/route", {
          nodes: qubits,
          qubits,
          vehicle_count: Math.ceil(qubits / 10),
        });

        vscode.window.showInformationMessage(
          `Route optimized: efficiency=${(result.optimal_route_efficiency * 100).toFixed(2)}% | fuel savings=${result.fuel_savings_pct.toFixed(1)}% | engine=${result.engine}`
        );
      } catch (err: unknown) {
        const msg = err instanceof Error ? err.message : String(err);
        vscode.window.showErrorMessage(`Logistics optimization failed: ${msg}`);
      }
    }
  );
}

async function computeFinance() {
  const input = await vscode.window.showInputBox({
    title: "A.B.S.O.L.U.T.E.: Optimize Portfolio",
    prompt: "Number of assets (qubits)",
    value: "500",
    validateInput: (v) =>
      isNaN(parseInt(v, 10)) || parseInt(v, 10) < 1
        ? "Enter an integer >= 1"
        : null,
  });
  if (!input) {
    return;
  }
  const qubits = parseInt(input, 10);

  await vscode.window.withProgress(
    {
      location: vscode.ProgressLocation.Notification,
      title: `A.B.S.O.L.U.T.E.: Optimizing portfolio for ${qubits} assets…`,
    },
    async () => {
      try {
        const result = await apiRequest<{
          expected_return: number;
          sharpe_ratio: number;
          risk_score: number;
          engine: string;
        }>("POST", "/api/v1/finance/portfolio", {
          assets: qubits,
          qubits,
          risk_tolerance: 0.5,
        });

        vscode.window.showInformationMessage(
          `Portfolio optimized: return=${(result.expected_return * 100).toFixed(2)}% | Sharpe=${result.sharpe_ratio.toFixed(3)} | risk=${result.risk_score.toFixed(3)} | engine=${result.engine}`
        );
      } catch (err: unknown) {
        const msg = err instanceof Error ? err.message : String(err);
        vscode.window.showErrorMessage(`Portfolio optimization failed: ${msg}`);
      }
    }
  );
}

// ─── P0+P1+P2 Mathematical Tools ─────────────────────────────────────────────

async function computePoincare() {
  const input = await vscode.window.showInputBox({
    title: "A.B.S.O.L.U.T.E.: Poincaré Disk Geometric Engine Selection",
    prompt: "Number of qubits (mathematical dimensionality parameter)",
    value: "2048",
    validateInput: (v) =>
      isNaN(parseInt(v, 10)) || parseInt(v, 10) < 1
        ? "Enter an integer >= 1"
        : null,
  });
  if (!input) {
    return;
  }
  const qubits = parseInt(input, 10);
  await vscode.window.withProgress(
    {
      location: vscode.ProgressLocation.Notification,
      title: `A.B.S.O.L.U.T.E.: Computing geometric regime for ${qubits} qubits…`,
    },
    async () => {
      try {
        const result = await apiRequest<PoincareRegimeResult>(
          "GET",
          `/api/v1/math/poincare/${qubits}`
        );
        const panel = vscode.window.createWebviewPanel(
          "absolutePoincare",
          `A.B.S.O.L.U.T.E. Poincaré Regime — ${qubits} qubits`,
          vscode.ViewColumn.Two,
          { enableScripts: false }
        );
        panel.webview.html = poincareHtml(result);
      } catch (err: unknown) {
        const msg = err instanceof Error ? err.message : String(err);
        vscode.window.showErrorMessage(`Poincaré computation failed: ${msg}`);
      }
    }
  );
}

async function computeRicci() {
  const input = await vscode.window.showInputBox({
    title: "A.B.S.O.L.U.T.E.: Ricci Flow Energy Landscape Smoothing",
    prompt: "Grid size (e.g., 20 or 20x20)",
    value: "20",
    validateInput: (v) => {
      const dims = v.toLowerCase().split("x");
      const valid = dims.every((d) => !isNaN(parseInt(d, 10)) && parseInt(d, 10) > 1);
      return valid ? null : "Enter valid grid size (e.g., 20 or 20x20)";
    },
  });
  if (!input) {
    return;
  }
  await vscode.window.withProgress(
    {
      location: vscode.ProgressLocation.Notification,
      title: `A.B.S.O.L.U.T.E.: Smoothing energy landscape with Ricci flow…`,
    },
    async () => {
      try {
        const dims = input.toLowerCase().split("x");
        const gridSize = dims.length === 1
          ? [parseInt(dims[0], 10), parseInt(dims[0], 10)]
          : dims.map((d) => parseInt(d, 10));
        const result = await apiRequest<RicciSmoothResult>(
          "POST",
          "/api/v1/math/ricci/smooth",
          {
            grid_size: gridSize,
            max_iterations: 100,
            convergence_tol: 1e-6,
            learning_rate: 0.01,
          }
        );
        const panel = vscode.window.createWebviewPanel(
          "absoluteRicci",
          "A.B.S.O.L.U.T.E. Ricci Flow Results",
          vscode.ViewColumn.Two,
          { enableScripts: false }
        );
        panel.webview.html = ricciHtml(result);
      } catch (err: unknown) {
        const msg = err instanceof Error ? err.message : String(err);
        vscode.window.showErrorMessage(`Ricci flow computation failed: ${msg}`);
      }
    }
  );
}

async function computeRiemann() {
  const epsilonInput = await vscode.window.showInputBox({
    title: "A.B.S.O.L.U.T.E.: Riemann Sphere VQE Gradient",
    prompt: "Epsilon parameter (ε) — use 0.0 for North Pole stability test",
    value: "0.0",
    validateInput: (v) =>
      isNaN(parseFloat(v)) ? "Enter a valid number" : null,
  });
  if (!epsilonInput) {
    return;
  }
  const thetaInput = await vscode.window.showInputBox({
    title: "A.B.S.O.L.U.T.E.: Riemann Sphere VQE Gradient",
    prompt: "Theta parameter (θ) — VQE angle",
    value: "0.5",
    validateInput: (v) =>
      isNaN(parseFloat(v)) ? "Enter a valid number" : null,
  });
  if (!thetaInput) {
    return;
  }
  const epsilon = parseFloat(epsilonInput);
  const theta = parseFloat(thetaInput);
  await vscode.window.withProgress(
    {
      location: vscode.ProgressLocation.Notification,
      title: `A.B.S.O.L.U.T.E.: Computing VQE gradient via Riemann sphere atlas…`,
    },
    async () => {
      try {
        const result = await apiRequest<RiemannGradientResult>(
          "POST",
          "/api/v1/math/riemann/gradient",
          { epsilon, theta }
        );
        const panel = vscode.window.createWebviewPanel(
          "absoluteRiemann",
          "A.B.S.O.L.U.T.E. Riemann Gradient Results",
          vscode.ViewColumn.Two,
          { enableScripts: false }
        );
        panel.webview.html = riemannHtml(result);
      } catch (err: unknown) {
        const msg = err instanceof Error ? err.message : String(err);
        vscode.window.showErrorMessage(`Riemann gradient computation failed: ${msg}`);
      }
    }
  );
}

// ─── Climate Module Commands ─────────────────────────────────────────────────

async function computeClimatePrediction() {
  const region = await vscode.window.showInputBox({
    title: "A.B.S.O.L.U.T.E.: Climate Disaster Prediction",
    prompt: "Geographic region name",
    value: "gulf_stream",
    validateInput: (v) => (v.trim().length === 0 ? "Enter region name" : null),
  });
  if (!region) {
    return;
  }
  const horizonInput = await vscode.window.showInputBox({
    title: "A.B.S.O.L.U.T.E.: Climate Disaster Prediction",
    prompt: "Prediction horizon in hours (1-168)",
    value: "72",
    validateInput: (v) => {
      const n = parseInt(v, 10);
      return isNaN(n) || n < 1 || n > 168 ? "Enter hours (1-168)" : null;
    },
  });
  if (!horizonInput) {
    return;
  }
  const qubitsInput = await vscode.window.showInputBox({
    title: "A.B.S.O.L.U.T.E.: Climate Disaster Prediction",
    prompt: "Qubit count (64, 128, 256, 512, 1023)",
    value: "512",
    validateInput: (v) => {
      const n = parseInt(v, 10);
      return [64, 128, 256, 512, 1023].includes(n) ? null : "Enter 64, 128, 256, 512, or 1023";
    },
  });
  if (!qubitsInput) {
    return;
  }
  const horizon = parseInt(horizonInput, 10);
  const qubits = parseInt(qubitsInput, 10);
  await vscode.window.withProgress(
    {
      location: vscode.ProgressLocation.Notification,
      title: `A.B.S.O.L.U.T.E.: Predicting climate risks for ${region}…`,
    },
    async () => {
      try {
        const result = await apiRequest<{ result: ClimatePredictionResult }>(
          "POST",
          "/api/v1/climate/predict",
          {
            region,
            horizon_hours: horizon,
            disaster_types: ["hurricane", "flood", "wildfire"],
            resolution_km: 5.0,
            confidence_threshold: 0.97,
            performance_priority: "accuracy",
            qubits,
          }
        );
        const panel = vscode.window.createWebviewPanel(
          "absoluteClimate",
          `A.B.S.O.L.U.T.E. Climate Prediction — ${region}`,
          vscode.ViewColumn.Two,
          { enableScripts: false }
        );
        panel.webview.html = climatePredictionHtml(result.result);
      } catch (err: unknown) {
        const msg = err instanceof Error ? err.message : String(err);
        vscode.window.showErrorMessage(`Climate prediction failed: ${msg}`);
      }
    }
  );
}

async function computeOceanTurbulence() {
  const latInput = await vscode.window.showInputBox({
    title: "A.B.S.O.L.U.T.E.: Ocean Turbulence Analysis",
    prompt: "Latitude (-90 to 90)",
    value: "25.5",
    validateInput: (v) => {
      const n = parseFloat(v);
      return isNaN(n) || n < -90 || n > 90 ? "Enter latitude (-90 to 90)" : null;
    },
  });
  if (!latInput) {
    return;
  }
  const lonInput = await vscode.window.showInputBox({
    title: "A.B.S.O.L.U.T.E.: Ocean Turbulence Analysis",
    prompt: "Longitude (-180 to 180)",
    value: "-70.3",
    validateInput: (v) => {
      const n = parseFloat(v);
      return isNaN(n) || n < -180 || n > 180 ? "Enter longitude (-180 to 180)" : null;
    },
  });
  if (!lonInput) {
    return;
  }
  const lat = parseFloat(latInput);
  const lon = parseFloat(lonInput);
  await vscode.window.withProgress(
    {
      location: vscode.ProgressLocation.Notification,
      title: `A.B.S.O.L.U.T.E.: Analyzing ocean turbulence at ${lat}, ${lon}…`,
    },
    async () => {
      try {
        const result = await apiRequest<{ result: OceanTurbulenceResult }>(
          "POST",
          "/api/v1/climate/ocean-turbulence",
          {
            location: { lat, lon },
            depth_m: 100,
            sensor_count: 5000,
            qubits: 256,
          }
        );
        const panel = vscode.window.createWebviewPanel(
          "absoluteOcean",
          "A.B.S.O.L.U.T.E. Ocean Turbulence Analysis",
          vscode.ViewColumn.Two,
          { enableScripts: false }
        );
        panel.webview.html = oceanTurbulenceHtml(result.result);
      } catch (err: unknown) {
        const msg = err instanceof Error ? err.message : String(err);
        vscode.window.showErrorMessage(`Ocean turbulence analysis failed: ${msg}`);
      }
    }
  );
}

async function computeUrbanHeat() {
  const cityInput = await vscode.window.showInputBox({
    title: "A.B.S.O.L.U.T.E.: Urban Heat Island Analysis",
    prompt: "City name",
    value: "New York City",
    validateInput: (v) => (v.trim().length === 0 ? "Enter city name" : null),
  });
  if (!cityInput) {
    return;
  }
  const areaInput = await vscode.window.showInputBox({
    title: "A.B.S.O.L.U.T.E.: Urban Heat Island Analysis",
    prompt: "City area in km²",
    value: "100",
    validateInput: (v) => {
      const n = parseFloat(v);
      return isNaN(n) || n <= 0 ? "Enter positive number" : null;
    },
  });
  if (!areaInput) {
    return;
  }
  const populationInput = await vscode.window.showInputBox({
    title: "A.B.S.O.L.U.T.E.: Urban Heat Island Analysis",
    prompt: "City population",
    value: "1000000",
    validateInput: (v) => {
      const n = parseInt(v, 10);
      return isNaN(n) || n <= 0 ? "Enter positive integer" : null;
    },
  });
  if (!populationInput) {
    return;
  }
  const city = cityInput;
  const area = parseFloat(areaInput);
  const population = parseInt(populationInput, 10);
  await vscode.window.withProgress(
    {
      location: vscode.ProgressLocation.Notification,
      title: `A.B.S.O.L.U.T.E.: Analyzing urban heat for ${city}…`,
    },
    async () => {
      try {
        const result = await apiRequest<{ result: UrbanHeatResult }>(
          "POST",
          "/api/v1/climate/urban-heat",
          {
            city_name: city,
            city_area_km2: area,
            population,
            budget_usd: 5000000,
            green_zones: 150,
            target_trees: 2000,
            qubits: 128,
          }
        );
        const panel = vscode.window.createWebviewPanel(
          "absoluteUrban",
          `A.B.S.O.L.U.T.E. Urban Heat — ${city}`,
          vscode.ViewColumn.Two,
          { enableScripts: false }
        );
        panel.webview.html = urbanHeatHtml(result.result);
      } catch (err: unknown) {
        const msg = err instanceof Error ? err.message : String(err);
        vscode.window.showErrorMessage(`Urban heat analysis failed: ${msg}`);
      }
    }
  );
}

// ─── Pharma Module Commands ───────────────────────────────────────────────────

async function computePharmaScreen() {
  const compoundCount = await vscode.window.showInputBox({
    title: "A.B.S.O.L.U.T.E.: Drug Screening",
    prompt: "Number of compounds to screen",
    value: "1000",
    validateInput: (v) => {
      const n = parseInt(v);
      return n > 0 && n <= 1000000 ? null : "Enter 1-1,000,000";
    },
  });
  if (!compoundCount) return;
  const target = await vscode.window.showInputBox({
    title: "A.B.S.O.L.U.T.E.: Drug Screening",
    prompt: "Target protein (PDB ID or name)",
    value: "ACE2",
    validateInput: (v) => (v.trim().length === 0 ? "Enter target" : null),
  });
  if (!target) return;
  try {
    const result = await apiRequest<{ result: PharmaScreenResult }>(
      "POST",
      "/api/v1/pharma/screen",
      {
        compounds: Array(parseInt(compoundCount)).fill({
          id: "compound_1",
          molecular_weight: 300.0,
          logp: 2.5,
          hbd: 2,
          hba: 5,
          rotatable_bonds: 3,
        }),
        target_protein: target,
        binding_threshold_kcal: -7.0,
      }
    );
    const panel = vscode.window.createWebviewPanel(
      "absolutePharma",
      `A.B.S.O.L.U.T.E. Pharma Screen — ${target}`,
      vscode.ViewColumn.Two,
      { enableScripts: false }
    );
    panel.webview.html = pharmaScreenHtml(result.result);
  } catch (err: unknown) {
    const msg = err instanceof Error ? err.message : String(err);
    vscode.window.showErrorMessage(`Pharma screening failed: ${msg}`);
  }
}

async function computeProteinFold() {
  const sequence = await vscode.window.showInputBox({
    title: "A.B.S.O.L.U.T.E.: Protein Folding v3.0",
    prompt: "Protein sequence (amino acid letters)",
    value: "MKTLLILAVLQGSQASATEK",
    validateInput: (v) => {
      if (v.length === 0) return "Enter amino acid sequence";
      if (!/^[ACDEFGHIKLMNPQRSTVWY]+$/.test(v.toUpperCase())) return "Invalid amino acid letters";
      return null;
    },
  });
  if (!sequence) return;

  const ph = await vscode.window.showInputBox({
    title: "pH Level",
    prompt: "pH for ionization correction",
    value: "7.4",
  });

  try {
    const result = await apiRequest<{ result: PharmaFoldResult }>(
      "POST",
      "/api/v1/pharma/fold",
      {
        sequence,
        ph: parseFloat(ph || "7.4"),
        temperature_k: 310.15,
        include_dynamics: false,
      }
    );
    const panel = vscode.window.createWebviewPanel(
      "absoluteFold",
      `A.B.S.O.L.U.T.E. Protein Fold v3.0 — ${sequence.length}aa`,
      vscode.ViewColumn.Two,
      { enableScripts: false }
    );
    panel.webview.html = proteinFoldHtml(result.result);
  } catch (err: unknown) {
    const msg = err instanceof Error ? err.message : String(err);
    vscode.window.showErrorMessage(`Protein folding failed: ${msg}`);
  }
}

async function computeVQE() {
  const molecule = await vscode.window.showInputBox({
    title: "A.B.S.O.L.U.T.E.: VQE Electronic Structure v3.0",
    prompt: "Molecule name (H2, H2O, CH4, NH3, CO2, etc.)",
    value: "H2O",
    placeHolder: "Supported: H2, LiH, H2O, NH3, CH4, CO2, BeH2, etc.",
    validateInput: (v) => (v.trim().length === 0 ? "Enter molecule name" : null),
  });
  if (!molecule) return;

  const basisSet = await vscode.window.showQuickPick(["sto-3g", "3-21g", "6-31g"], {
    title: "Basis Set",
    placeHolder: "Select basis set for calculation",
  });

  try {
    const result = await apiRequest<{ result: PharmaVQEResult }>(
      "POST",
      "/api/v1/pharma/vqe",
      {
        molecule,
        basis_set: basisSet || "sto-3g",
        max_iterations: 100,
        convergence_threshold: 1e-6,
      }
    );
    const panel = vscode.window.createWebviewPanel(
      "absoluteVQE",
      `A.B.S.O.L.U.T.E. VQE v3.0 — ${molecule}`,
      vscode.ViewColumn.Two,
      { enableScripts: false }
    );
    panel.webview.html = vqeHtml(result.result);
  } catch (err: unknown) {
    const msg = err instanceof Error ? err.message : String(err);
    vscode.window.showErrorMessage(`VQE computation failed: ${msg}`);
  }
}

// ─── Pharma v3.0: PhysChem Profiling ──────────────────────────────────────────

async function computePhysChem() {
  const compoundId = await vscode.window.showInputBox({
    title: "A.B.S.O.L.U.T.E.: PhysChem Profiling v3.0",
    prompt: "Compound identifier (name)",
    value: "Aspirin",
    validateInput: (v) => (v.trim().length === 0 ? "Enter compound name" : null),
  });
  if (!compoundId) return;

  const mw = await vscode.window.showInputBox({
    title: "Molecular Weight",
    prompt: "Molecular weight (g/mol)",
    value: "180.2",
    validateInput: (v) => {
      const n = parseFloat(v);
      return n > 0 && n <= 2000 ? null : "Enter 0-2000";
    },
  });
  if (!mw) return;

  const logp = await vscode.window.showInputBox({
    title: "LogP (Partition Coefficient)",
    prompt: "Octanol-water partition coefficient",
    value: "1.19",
  });

  const hbd = await vscode.window.showInputBox({
    title: "Hydrogen Bond Donors",
    prompt: "Number of H-bond donors",
    value: "1",
  });

  const hba = await vscode.window.showInputBox({
    title: "Hydrogen Bond Acceptors",
    prompt: "Number of H-bond acceptors",
    value: "4",
  });

  const phTarget = await vscode.window.showInputBox({
    title: "pH Target",
    prompt: "pH for ionization state calculation",
    value: "7.4",
    validateInput: (v) => {
      const n = parseFloat(v);
      return n >= 0 && n <= 14 ? null : "Enter 0-14";
    },
  });

  try {
    const compounds = [{
      id: compoundId,
      molecular_weight: parseFloat(mw),
      logp: parseFloat(logp || "2.5"),
      hbd: parseInt(hbd || "2"),
      hba: parseInt(hba || "5"),
      rotatable_bonds: 4,
    }];

    const result = await apiRequest<{ result: PharmaPhysChemResult }>(
      "POST",
      "/api/v1/pharma/physicochemistry",
      { compounds, ph_target: parseFloat(phTarget || "7.4") }
    );

    const r = result.result.results[0];
    const html = `
      <!DOCTYPE html><html><head><title>PhysChem v3.0 — ${r.id}</title>
      <style>
        body{font-family:monospace;padding:20px;background:#1e1e1e;color:#d4d4d4}
        h1{color:#569cd6;font-size:18px}
        h2{color:#4ec9b0;font-size:16px;margin-top:20px}
        .metric{background:#2d2d2d;padding:8px 12px;margin:4px 0;border-left:3px solid #569cd6}
        .label{color:#9cdcfe}
        .value{color:#ce9178;font-weight:bold}
        .recommendation{background:#2d2d2d;padding:12px;margin:10px 0;border-left:3px solid #4ec9b0;color:#d4d4d4}
      </style></head><body>
      <h1>Physicochemical Profiling v3.0 — ${r.id}</h1>
      
      <h2>Acid-Base Properties</h2>
      <div class="metric"><span class="label">pKa (acid):</span> <span class="value">${r.pka_acid !== null ? r.pka_acid.toFixed(2) : 'N/A'}</span></div>
      <div class="metric"><span class="label">pKa (base):</span> <span class="value">${r.pka_base !== null ? r.pka_base.toFixed(2) : 'N/A'}</span></div>
      
      <h2>Solubility (ESOL)</h2>
      <div class="metric"><span class="label">LogS:</span> <span class="value">${r.logS.toFixed(2)}</span></div>
      <div class="metric"><span class="label">Solubility Class:</span> <span class="value">${r.solubility_class}</span></div>
      
      <h2>BCS Classification (FDA)</h2>
      <div class="metric"><span class="label">BCS Class:</span> <span class="value">${r.bcs_class}</span></div>
      
      <h2>Ionization State at pH ${r.ionization_state.ph}</h2>
      <div class="metric"><span class="label">Protonated:</span> <span class="value">${r.ionization_state.protonated_percent.toFixed(1)}%</span></div>
      <div class="metric"><span class="label">Deprotonated:</span> <span class="value">${r.ionization_state.deprotonated_percent.toFixed(1)}%</span></div>
      <div class="metric"><span class="label">Neutral:</span> <span class="value">${r.ionization_state.neutral_percent.toFixed(1)}%</span></div>
      
      <h2>Formulation Recommendation</h2>
      <div class="recommendation">${r.formulation_recommendation}</div>
      
      <p style="margin-top:30px;color:#808080">Engine: ${result.result.engine} | Time: ${result.result.execution_time_ms.toFixed(2)} ms</p>
      </body></html>`;

    const panel = vscode.window.createWebviewPanel(
      "absolutePhysChem",
      `PhysChem v3.0 — ${r.id}`,
      vscode.ViewColumn.Two,
      { enableScripts: false }
    );
    panel.webview.html = html;
  } catch (err: unknown) {
    const msg = err instanceof Error ? err.message : String(err);
    vscode.window.showErrorMessage(`PhysChem profiling failed: ${msg}`);
  }
}

// ─── Pharma v3.0: Export Screening Hits ───────────────────────────────────────

async function computeExport() {
  const format = await vscode.window.showQuickPick(
    ["csv", "tsv"],
    { title: "Export Format", placeHolder: "Select file format" }
  );
  if (!format) return;

  const filename = await vscode.window.showInputBox({
    title: "Filename",
    prompt: "Output filename (without extension)",
    value: "screening_hits",
    validateInput: (v) => (v.trim().length === 0 ? "Enter filename" : null),
  });
  if (!filename) return;

  // In real implementation, this would get hits from previous screening
  // For now, we'll use placeholder data to demonstrate the feature
  const usePlaceholder = await vscode.window.showInformationMessage(
    "Export requires screening results. Use placeholder data for demo?",
    "Yes", "No"
  );

  if (usePlaceholder !== "Yes") {
    vscode.window.showInformationMessage("Run Drug Screening first, then export will use those results.");
    return;
  }

  // Placeholder hits for demonstration
  const hits = [
    {
      id: "Ibuprofen",
      binding_energy_kcal_mol: -9.5,
      ic50_nm: 10.0,
      pic50: 8.0,
      qed_score: 0.85,
      drug_potency_class: "VERY_POTENT",
      lipinski_compliant: true,
      drug_size_class: "SMALL",
      oral_bioavailability_class: "HIGH",
      selectivity_index: 5.2,
      herg_risk: "LOW",
      cyp3a4_risk: "LOW",
      tpsa_estimate_A2: 75.5,
      pains_alert: { type: "NONE", count: 0, details: [] },
    },
    {
      id: "Aspirin",
      binding_energy_kcal_mol: -8.2,
      ic50_nm: 100.0,
      pic50: 7.0,
      qed_score: 0.72,
      drug_potency_class: "POTENT",
      lipinski_compliant: true,
      drug_size_class: "SMALL",
      oral_bioavailability_class: "HIGH",
      selectivity_index: 3.1,
      herg_risk: "LOW",
      cyp3a4_risk: "MEDIUM",
      tpsa_estimate_A2: 63.6,
      pains_alert: { type: "NONE", count: 0, details: [] },
    }
  ];

  try {
    const result = await apiRequest<{ result: PharmaExportResult }>(
      "POST",
      "/api/v1/pharma/export",
      { hits, format, filename }
    );

    // Show preview
    const preview = result.result.content.split('\n').slice(0, 5).join('\n');

    const html = `
      <!DOCTYPE html><html><head><title>Export v3.0</title>
      <style>
        body{font-family:monospace;padding:20px;background:#1e1e1e;color:#d4d4d4}
        h1{color:#569cd6;font-size:18px}
        .metric{background:#2d2d2d;padding:8px 12px;margin:4px 0;border-left:3px solid #569cd6}
        .label{color:#9cdcfe}
        .value{color:#ce9178;font-weight:bold}
        pre{background:#2d2d2d;padding:12px;margin:10px 0;overflow-x:auto;color:#d4d4d4}
      </style></head><body>
      <h1>Export Screening Hits v3.0</h1>
      <div class="metric"><span class="label">Format:</span> <span class="value">${result.result.format.toUpperCase()}</span></div>
      <div class="metric"><span class="label">Filename:</span> <span class="value">${result.result.filename}.${result.result.format}</span></div>
      <div class="metric"><span class="label">Rows:</span> <span class="value">${result.result.row_count}</span></div>
      <div class="metric"><span class="label">Columns:</span> <span class="value">${result.result.column_count}</span></div>
      <h2>Preview (first 5 rows)</h2>
      <pre>${preview}</pre>
      <p style="margin-top:30px;color:#808080">Engine: ${result.result.engine} | Time: ${result.result.execution_time_ms.toFixed(2)} ms</p>
      </body></html>`;

    const panel = vscode.window.createWebviewPanel(
      "absoluteExport",
      `Export v3.0 — ${filename}`,
      vscode.ViewColumn.Two,
      { enableScripts: true }
    );
    panel.webview.html = html;

    // Offer to save file
    const savePath = await vscode.window.showSaveDialog({
      filters: { [format.toUpperCase()]: [format] },
      saveLabel: "Save Export",
    });

    if (savePath) {
      const fs = require('fs');
      fs.writeFileSync(savePath.fsPath, result.result.content);
      vscode.window.showInformationMessage(`Exported ${result.result.row_count} hits to ${savePath.fsPath}`);
    }
  } catch (err: unknown) {
    const msg = err instanceof Error ? err.message : String(err);
    vscode.window.showErrorMessage(`Export failed: ${msg}`);
  }
}

// ─── Pharma v3.0: Help & Documentation ────────────────────────────────────────

async function showPharmaHelp() {
  const helpHtml = `
    <!DOCTYPE html><html><head><title>A.B.S.O.L.U.T.E. Pharma v3.0 Help</title>
    <style>
      body{font-family:monospace;padding:20px;background:#1e1e1e;color:#d4d4d4;max-width:900px;margin:0 auto}
      h1{color:#569cd6;font-size:20px;border-bottom:2px solid #569cd6;padding-bottom:10px}
      h2{color:#4ec9b0;font-size:16px;margin-top:30px}
      h3{color:#ce9178;font-size:14px;margin-top:20px}
      .module{background:#2d2d2d;padding:15px;margin:10px 0;border-left:4px solid #569cd6}
      .endpoint{background:#3c3c3c;padding:8px 12px;margin:5px 0;color:#9cdcfe;font-size:12px}
      code{background:#3c3c3c;padding:2px 6px;color:#ce9178;font-size:12px}
      ul{line-height:1.8}
      li{margin:5px 0}
      .note{background:#2d2d2d;padding:12px;margin:15px 0;border-left:4px solid #dcdcaa;color:#dcdcaa}
      table{width:100%;border-collapse:collapse;margin:10px 0}
      th,td{padding:8px;text-align:left;border-bottom:1px solid #3c3c3c}
      th{color:#569cd6;background:#2d2d2d}
    </style></head><body>
    
    <h1>🧬 A.B.S.O.L.U.T.E. Pharma v3.0 — Help & Documentation</h1>
    
    <div class="note">
      <strong>Pharmaceutical Module v3.0</strong> — Quantum drug discovery platform with 6 submodules for AI-powered drug screening, ADMET profiling, and molecular analysis.
    </div>

    <h2>📦 Available Commands</h2>
    
    <div class="module">
      <h3>1. Drug Screening (Virtual Screening)</h3>
      <div class="endpoint">POST /api/v1/pharma/screen</div>
      <p><strong>Purpose:</strong> Screen compound library against target protein using O(1) amplitude amplification</p>
      <p><strong>Features:</strong></p>
      <ul>
        <li>IC50/pIC50 calculation (Cheng-Prusoff relation at 37°C)</li>
        <li>QED scoring (Bickerton 2012, 8 properties)</li>
        <li>Potency classification: ULTRA_POTENT → INACTIVE</li>
        <li>PAINS alerts (Baell & Holloway 2010)</li>
        <li>Lipinski's Rule of Five compliance</li>
        <li>Reference compound comparison (ΔΔG analysis)</li>
      </ul>
      <p><strong>Example:</strong></p>
      <code>
        Target: COX-2<br>
        Compounds: 1,000<br>
        Threshold: -8.0 kcal/mol<br>
        Reference: Celecoxib (IC50=40 nM)
      </code>
    </div>

    <div class="module">
      <h3>2. ADMET Profiling</h3>
      <div class="endpoint">POST /api/v1/pharma/admet</div>
      <p><strong>Purpose:</strong> Predict Absorption, Distribution, Metabolism, Excretion, Toxicity</p>
      <p><strong>Features:</strong></p>
      <ul>
        <li>Categorical risk panels: HIGH / MEDIUM / LOW</li>
        <li>Overall verdict: GOOD / FAIR / POOR</li>
        <li>hERG/CYP3A4 risk prediction</li>
        <li>Actionable improvement suggestions</li>
      </ul>
      <p><strong>Example:</strong></p>
      <code>
        Compound: Ibuprofen<br>
        MW: 206.3 g/mol, LogP: 3.97<br>
        Result: GOOD (all panels LOW risk)
      </code>
    </div>

    <div class="module">
      <h3>3. PhysChem Profiling</h3>
      <div class="endpoint">POST /api/v1/pharma/physicochemistry</div>
      <p><strong>Purpose:</strong> Physicochemical properties and formulation guidance</p>
      <p><strong>Features:</strong></p>
      <ul>
        <li>pKa prediction (QSAR-based)</li>
        <li>LogS solubility (ESOL, Delaney 2004)</li>
        <li>Henderson-Hasselbalch ionization states</li>
        <li>BCS classification (FDA, Amidon 1995)</li>
        <li>Formulation recommendations</li>
      </ul>
      <p><strong>Example:</strong></p>
      <code>
        Compound: Aspirin<br>
        pKa: 3.5 (acid), LogS: -1.2<br>
        BCS Class: II (Low solubility, High permeability)
      </code>
    </div>

    <div class="module">
      <h3>4. Protein Folding</h3>
      <div class="endpoint">POST /api/v1/pharma/fold</div>
      <p><strong>Purpose:</strong> Predict protein folding conformation</p>
      <p><strong>Features:</strong></p>
      <ul>
        <li>Minimum energy conformation</li>
        <li>Secondary structure: helix / sheet / coil fractions</li>
        <li>Melting temperature (Tm)</li>
        <li>Radius of gyration (Rg)</li>
        <li>pH/temperature corrections</li>
      </ul>
      <p><strong>Example:</strong></p>
      <code>
        Sequence: MKTLLILAVLQGSQASATEK<br>
        E_min: -45.2 kcal/mol<br>
        Secondary: 40% helix, 30% sheet, 30% coil
      </code>
    </div>

    <div class="module">
      <h3>5. VQE (Quantum Chemistry)</h3>
      <div class="endpoint">POST /api/v1/pharma/vqe</div>
      <p><strong>Purpose:</strong> Variational Quantum Eigensolver for ground-state energy</p>
      <p><strong>Features:</strong></p>
      <ul>
        <li>Ground-state energy (Hartree/eV)</li>
        <li>HOMO-LUMO gap</li>
        <li>Convergence analysis</li>
        <li>24 supported molecules</li>
        <li>3 basis sets: sto-3g, 3-21g, 6-31g</li>
      </ul>
      <p><strong>Example:</strong></p>
      <code>
        Molecule: H2O<br>
        Basis: sto-3g<br>
        E_0: -74.96 Ha, HOMO-LUMO: 0.45 Ha
      </code>
    </div>

    <div class="module">
      <h3>6. Export (CSV/TSV)</h3>
      <div class="endpoint">POST /api/v1/pharma/export</div>
      <p><strong>Purpose:</strong> Export screening hits to spreadsheet format</p>
      <p><strong>Features:</strong></p>
      <ul>
        <li>14-column format (all screening metrics)</li>
        <li>CSV or TSV format</li>
        <li>Ready for Excel/R/Python analysis</li>
      </ul>
      <p><strong>Columns:</strong></p>
      <table>
        <tr><th>#</th><th>Column</th><th>Description</th></tr>
        <tr><td>1</td><td>ID</td><td>Compound identifier</td></tr>
        <tr><td>2</td><td>Binding Energy</td><td>kcal/mol</td></tr>
        <tr><td>3</td><td>IC50</td><td>nM</td></tr>
        <tr><td>4</td><td>pIC50</td><td>-log10(IC50)</td></tr>
        <tr><td>5</td><td>QED</td><td>0-1 score</td></tr>
        <tr><td>6</td><td>Potency Class</td><td>ULTRA_POTENT → INACTIVE</td></tr>
        <tr><td>7</td><td>Lipinski</td><td>Yes/No</td></tr>
        <tr><td>8</td><td>Drug Size</td><td>SMALL/MEDIUM/LARGE</td></tr>
        <tr><td>9</td><td>Oral Bioavailability</td><td>HIGH/MEDIUM/LOW</td></tr>
        <tr><td>10</td><td>Selectivity Index</td><td>Ratio</td></tr>
        <tr><td>11</td><td>hERG Risk</td><td>LOW/MEDIUM/HIGH</td></tr>
        <tr><td>12</td><td>CYP3A4 Risk</td><td>LOW/MEDIUM/HIGH</td></tr>
        <tr><td>13</td><td>TPSA</td><td>Å²</td></tr>
        <tr><td>14</td><td>PAINS Alerts</td><td>Type/Count</td></tr>
      </table>
    </div>

    <h2>🔬 Scientific References</h2>
    <ul>
      <li><strong>Cheng-Prusoff:</strong> IC50 to Ki conversion (Biochem Pharmacol, 1973)</li>
      <li><strong>Bickerton 2012:</strong> QED scoring (Nature Chemistry, 4:90-98)</li>
      <li><strong>Baell & Holloway 2010:</strong> PAINS filters (J Med Chem, 53:2719-2740)</li>
      <li><strong>Ertl 2000:</strong> TPSA estimation (J Med Chem, 43:3714-3717)</li>
      <li><strong>Delaney 2004:</strong> ESOL solubility (J Chem Inf Comput Sci, 44:1004-1012)</li>
      <li><strong>Amidon 1995:</strong> BCS classification (Pharm Res, 12:413-420)</li>
    </ul>

    <h2>💡 Tips</h2>
    <div class="note">
      <ul>
        <li><strong>Screening:</strong> Use reference compounds to compare potency relative to known drugs</li>
        <li><strong>ADMET:</strong> Look for POOR verdicts and follow improvement suggestions</li>
        <li><strong>PhysChem:</strong> BCS Class II compounds need solubility enhancement strategies</li>
        <li><strong>Folding:</strong> Provide actual amino acid sequences for accurate predictions</li>
        <li><strong>VQE:</strong> Start with sto-3g basis set for quick results, then refine with 6-31g</li>
        <li><strong>Export:</strong> Run screening first, then export results for further analysis</li>
      </ul>
    </div>

    <h2>📊 Potency Classification</h2>
    <table>
      <tr><th>Class</th><th>pIC50</th><th>IC50 Range</th><th>Interpretation</th></tr>
      <tr><td>ULTRA_POTENT</td><td>≥9.0</td><td>≤1 nM</td><td>Extremely potent</td></tr>
      <tr><td>VERY_POTENT</td><td>≥8.0</td><td>1-10 nM</td><td>Highly potent</td></tr>
      <tr><td>POTENT</td><td>≥7.0</td><td>10-100 nM</td><td>Good potency</td></tr>
      <tr><td>MODERATE</td><td>≥6.0</td><td>100-1000 nM</td><td>Moderate activity</td></tr>
      <tr><td>WEAK</td><td>≥5.0</td><td>1-10 μM</td><td>Weak activity</td></tr>
      <tr><td>INACTIVE</td><td>&lt;5.0</td><td>&gt;10 μM</td><td>Low/No activity</td></tr>
    </table>

    <p style="margin-top:40px;color:#808080;text-align:center">
      A.B.S.O.L.U.T.E. Pharma v3.0 | Quantum Drug Discovery Platform<br>
      O(1) Amplitude Amplification | RealityForge Ω-7 MAXIMA
    </p>
    
    </body></html>`;

  const panel = vscode.window.createWebviewPanel(
    "absolutePharmaHelp",
    "Pharma v3.0 Help & Documentation",
    vscode.ViewColumn.One,
    { enableScripts: false }
  );
  panel.webview.html = helpHtml;
}

// ─── Government Module Commands ───────────────────────────────────────────────

async function optimizeBudget() {
  const deptCount = await vscode.window.showInputBox({
    title: "A.B.S.O.L.U.T.E.: Budget Optimization",
    prompt: "Number of departments",
    value: "10",
    validateInput: (v) => {
      const n = parseInt(v);
      return n >= 2 && n <= 10000 ? null : "Enter 2-10,000";
    },
  });
  if (!deptCount) return;
  const totalBudget = await vscode.window.showInputBox({
    title: "A.B.S.O.L.U.T.E.: Budget Optimization",
    prompt: "Total budget (millions USD)",
    value: "1000",
    validateInput: (v) => {
      const n = parseFloat(v);
      return n > 0 ? null : "Enter positive number";
    },
  });
  if (!totalBudget) return;
  const target = await vscode.window.showQuickPick(
    ["balanced", "efficiency", "equity", "growth"],
    { title: "Optimization Target" }
  );
  if (!target) return;
  try {
    const result = await apiRequest<{ result: BudgetResult }>(
      "POST",
      "/api/v1/government/budget",
      {
        departments: Array(parseInt(deptCount)).fill({
          department: "Ministry",
          current_allocation: 100.0,
          min_required: 50.0,
          priority_score: 7.0,
          efficiency_score: 6.0,
        }),
        total_budget: parseFloat(totalBudget),
        optimization_target: target,
      }
    );
    const panel = vscode.window.createWebviewPanel(
      "absoluteBudget",
      "A.B.S.O.L.U.T.E. Budget Optimization",
      vscode.ViewColumn.Two,
      { enableScripts: false }
    );
    panel.webview.html = budgetHtml(result.result);
  } catch (err: unknown) {
    const msg = err instanceof Error ? err.message : String(err);
    vscode.window.showErrorMessage(`Budget optimization failed: ${msg}`);
  }
}

async function detectFraud() {
  const recordCount = await vscode.window.showInputBox({
    title: "A.B.S.O.L.U.T.E.: Fraud Detection",
    prompt: "Number of procurement records",
    value: "500",
    validateInput: (v) => {
      const n = parseInt(v);
      return n > 0 ? null : "Enter positive number";
    },
  });
  if (!recordCount) return;
  const sensitivity = await vscode.window.showQuickPick(
    ["low", "medium", "high"],
    { title: "Detection Sensitivity" }
  );
  if (!sensitivity) return;
  try {
    const result = await apiRequest<{ result: AuditResult }>(
      "POST",
      "/api/v1/government/audit",
      {
        records: Array(parseInt(recordCount)).fill({
          record_id: "proc_1",
          price: 100000,
          bidders: 3,
          award_time_days: 30,
          category: "infrastructure",
        }),
        sensitivity: sensitivity,
      }
    );
    const panel = vscode.window.createWebviewPanel(
      "absoluteAudit",
      "A.B.S.O.L.U.T.E. Fraud Detection",
      vscode.ViewColumn.Two,
      { enableScripts: false }
    );
    panel.webview.html = auditHtml(result.result);
  } catch (err: unknown) {
    const msg = err instanceof Error ? err.message : String(err);
    vscode.window.showErrorMessage(`Fraud detection failed: ${msg}`);
  }
}

async function optimizeUrban() {
  const nodeCount = await vscode.window.showInputBox({
    title: "A.B.S.O.L.U.T.E.: Urban Planning",
    prompt: "Number of infrastructure nodes",
    value: "100",
    validateInput: (v) => {
      const n = parseInt(v);
      return n > 0 ? null : "Enter positive number";
    },
  });
  if (!nodeCount) return;
  try {
    const result = await apiRequest<{ result: UrbanResult }>(
      "POST",
      "/api/v1/government/urban",
      {
        nodes: Array(parseInt(nodeCount)).fill({
          node_id: "node_1",
          node_type: "bridge",
          capacity: 1000,
          current_load: 800,
          condition: 0.7,
        }),
        population: 1000000,
        goals: ["safety", "efficiency"],
        budget: 500,
      }
    );
    const panel = vscode.window.createWebviewPanel(
      "absoluteUrbanPlan",
      "A.B.S.O.L.U.T.E. Urban Planning",
      vscode.ViewColumn.Two,
      { enableScripts: false }
    );
    panel.webview.html = urbanPlanHtml(result.result);
  } catch (err: unknown) {
    const msg = err instanceof Error ? err.message : String(err);
    vscode.window.showErrorMessage(`Urban optimization failed: ${msg}`);
  }
}

async function dispatchEmergency() {
  const unitCount = await vscode.window.showInputBox({
    title: "A.B.S.O.L.U.T.E.: Emergency Dispatch",
    prompt: "Number of response units",
    value: "20",
    validateInput: (v) => {
      const n = parseInt(v);
      return n > 0 ? null : "Enter positive number";
    },
  });
  if (!unitCount) return;
  const incidentCount = await vscode.window.showInputBox({
    title: "A.B.S.O.L.U.T.E.: Emergency Dispatch",
    prompt: "Number of incidents",
    value: "10",
    validateInput: (v) => {
      const n = parseInt(v);
      return n > 0 ? null : "Enter positive number";
    },
  });
  if (!incidentCount) return;
  try {
    const result = await apiRequest<{ result: EmergencyResult }>(
      "POST",
      "/api/v1/government/emergency",
      {
        units: Array(parseInt(unitCount)).fill({
          unit_id: "unit_1",
          unit_type: "ambulance",
          lat: 50.45,
          lon: 30.52,
          status: "available",
          response_time_min: 5,
        }),
        incidents: Array(parseInt(incidentCount)).fill({
          incident_id: "inc_1",
          incident_type: "medical",
          severity: 4,
          lat: 50.46,
          lon: 30.53,
          people_affected: 5,
        }),
      }
    );
    const panel = vscode.window.createWebviewPanel(
      "absoluteEmergency",
      "A.B.S.O.L.U.T.E. Emergency Dispatch",
      vscode.ViewColumn.Two,
      { enableScripts: false }
    );
    panel.webview.html = emergencyHtml(result.result);
  } catch (err: unknown) {
    const msg = err instanceof Error ? err.message : String(err);
    vscode.window.showErrorMessage(`Emergency dispatch failed: ${msg}`);
  }
}

// ─── Defense Module Commands ──────────────────────────────────────────────────

async function detectThreats() {
  const eventCount = await vscode.window.showInputBox({
    title: "A.B.S.O.L.U.T.E.: Threat Detection",
    prompt: "Number of network events",
    value: "1000",
    validateInput: (v) => {
      const n = parseInt(v);
      return n > 0 ? null : "Enter positive number";
    },
  });
  if (!eventCount) return;
  const depth = await vscode.window.showQuickPick(
    ["quick", "standard", "deep"],
    { title: "Analysis Depth" }
  );
  if (!depth) return;
  try {
    const result = await apiRequest<{ result: ThreatResult }>(
      "POST",
      "/api/v1/defense/threat",
      {
        events: Array(parseInt(eventCount)).fill({
          event_id: "evt_1",
          source_ip: "192.168.1.100",
          dest_port: 443,
          protocol: "TCP",
          bytes_transferred: 5000,
          duration_ms: 1000,
          packets_per_sec: 100,
          is_encrypted: true,
        }),
        analysis_depth: depth,
      }
    );
    const panel = vscode.window.createWebviewPanel(
      "absoluteThreat",
      "A.B.S.O.L.U.T.E. Threat Detection",
      vscode.ViewColumn.Two,
      { enableScripts: false }
    );
    panel.webview.html = threatHtml(result.result);
  } catch (err: unknown) {
    const msg = err instanceof Error ? err.message : String(err);
    vscode.window.showErrorMessage(`Threat detection failed: ${msg}`);
  }
}

async function analyzeIntelligence() {
  const sourceCount = await vscode.window.showInputBox({
    title: "A.B.S.O.L.U.T.E.: Intelligence Analysis",
    prompt: "Number of intelligence sources",
    value: "50",
    validateInput: (v) => {
      const n = parseInt(v);
      return n > 0 ? null : "Enter positive number";
    },
  });
  if (!sourceCount) return;
  try {
    const result = await apiRequest<any>(
      "POST",
      "/api/v1/defense/intel",
      {
        sources: Array(parseInt(sourceCount)).fill({
          source_id: "src_1",
          type: "signals",
          content: "intelligence_data",
          confidence: 0.8,
        }),
      }
    );
    vscode.window.showInformationMessage(
      `Intelligence analysis complete. Patterns: ${result.result?.patterns_identified || 0}`
    );
  } catch (err: unknown) {
    const msg = err instanceof Error ? err.message : String(err);
    vscode.window.showErrorMessage(`Intelligence analysis failed: ${msg}`);
  }
}

async function assessCrypto() {
  const algoCount = await vscode.window.showInputBox({
    title: "A.B.S.O.L.U.T.E.: Crypto Assessment",
    prompt: "Number of algorithms to test",
    value: "10",
    validateInput: (v) => {
      const n = parseInt(v);
      return n > 0 ? null : "Enter positive number";
    },
  });
  if (!algoCount) return;
  try {
    const result = await apiRequest<any>(
      "POST",
      "/api/v1/defense/crypto",
      {
        algorithms: Array(parseInt(algoCount)).fill({
          algorithm: "RSA",
          key_size: 2048,
        }),
      }
    );
    vscode.window.showInformationMessage(
      `Crypto assessment complete. Risk: ${result.result?.overall_risk_score || "N/A"}`
    );
  } catch (err: unknown) {
    const msg = err instanceof Error ? err.message : String(err);
    vscode.window.showErrorMessage(`Crypto assessment failed: ${msg}`);
  }
}

// ─── Energy Grid Module Commands ──────────────────────────────────────────────

async function optimizeEnergyGrid() {
  const nodeCount = await vscode.window.showInputBox({
    title: "A.B.S.O.L.U.T.E.: Energy Grid Optimization",
    prompt: "Number of grid nodes",
    value: "100",
    validateInput: (v) => {
      const n = parseInt(v);
      return n > 0 ? null : "Enter positive number";
    },
  });
  if (!nodeCount) return;
  const goal = await vscode.window.showQuickPick(
    ["cost", "stability", "renewable", "balanced"],
    { title: "Optimization Goal" }
  );
  if (!goal) return;
  try {
    const result = await apiRequest<{ result: EnergyGridResult }>(
      "POST",
      "/api/v1/energy/grid/optimize",
      {
        nodes: Array(parseInt(nodeCount)).fill({
          node_id: "node_1",
          node_type: "substation",
          current_load_mw: 50.0,
          capacity_mw: 100.0,
          renewable_pct: 30.0,
        }),
        optimization_goal: goal,
      }
    );
    const panel = vscode.window.createWebviewPanel(
      "absoluteEnergy",
      "A.B.S.O.L.U.T.E. Energy Grid Optimization",
      vscode.ViewColumn.Two,
      { enableScripts: false }
    );
    panel.webview.html = energyGridHtml(result.result);
  } catch (err: unknown) {
    const msg = err instanceof Error ? err.message : String(err);
    vscode.window.showErrorMessage(`Energy grid optimization failed: ${msg}`);
  }
}

async function benchmarkEnergyGrid() {
  const iterations = await vscode.window.showInputBox({
    title: "A.B.S.O.L.U.T.E.: Energy Grid Benchmark",
    prompt: "Number of iterations",
    value: "10",
    validateInput: (v) => {
      const n = parseInt(v);
      return n > 0 ? null : "Enter positive number";
    },
  });
  if (!iterations) return;
  try {
    await apiRequest<any>(
      "POST",
      "/api/v1/energy/grid/benchmark",
      {
        iterations: parseInt(iterations),
        node_sizes: [10, 100, 1000],
      }
    );
    vscode.window.showInformationMessage(
      `Energy grid benchmark complete.`
    );
  } catch (err: unknown) {
    const msg = err instanceof Error ? err.message : String(err);
    vscode.window.showErrorMessage(`Energy grid benchmark failed: ${msg}`);
  }
}

// ─── UIT Module Commands ──────────────────────────────────────────────────────

async function synthesizeUIT() {
  const channelCount = await vscode.window.showInputBox({
    title: "A.B.S.O.L.U.T.E.: UIT Synthesis",
    prompt: "Number of input/output channels",
    value: "8",
    validateInput: (v) => {
      const n = parseInt(v);
      return n > 0 ? null : "Enter positive number";
    },
  });
  if (!channelCount) return;
  const transType = await vscode.window.showQuickPick(
    ["linear", "nonlinear", "adaptive", "optimal"],
    { title: "Transformation Type" }
  );
  if (!transType) return;
  try {
    const result = await apiRequest<{ result: UITResult }>(
      "POST",
      "/api/v1/uit/synthesize",
      {
        input_channels: parseInt(channelCount),
        output_channels: parseInt(channelCount),
        transformation_type: transType,
      }
    );
    const panel = vscode.window.createWebviewPanel(
      "absoluteUIT",
      "A.B.S.O.L.U.T.E. UIT Synthesis",
      vscode.ViewColumn.Two,
      { enableScripts: false }
    );
    panel.webview.html = uitHtml(result.result);
  } catch (err: unknown) {
    const msg = err instanceof Error ? err.message : String(err);
    vscode.window.showErrorMessage(`UIT synthesis failed: ${msg}`);
  }
}

async function benchmarkUIT() {
  const iterations = await vscode.window.showInputBox({
    title: "A.B.S.O.L.U.T.E.: UIT Benchmark",
    prompt: "Number of iterations",
    value: "10",
    validateInput: (v) => {
      const n = parseInt(v);
      return n > 0 ? null : "Enter positive number";
    },
  });
  if (!iterations) return;
  try {
    await apiRequest<any>(
      "POST",
      "/api/v1/uit/benchmark",
      {
        iterations: parseInt(iterations),
        channel_sizes: [4, 8, 16, 32],
      }
    );
    vscode.window.showInformationMessage(
      `UIT benchmark complete.`
    );
  } catch (err: unknown) {
    const msg = err instanceof Error ? err.message : String(err);
    vscode.window.showErrorMessage(`UIT benchmark failed: ${msg}`);
  }
}

// ─── Finance v3.0 Commands ────────────────────────────────────────────────────

async function computeFinanceBSM() {
  const optType = await vscode.window.showQuickPick(["call", "put", "straddle", "strangle"], {
    title: "A.B.S.O.L.U.T.E.: Black-Scholes — Option Type",
  });
  if (!optType) return;
  const spot = await vscode.window.showInputBox({ title: "Spot Price (S)", value: "100", validateInput: (v) => isNaN(parseFloat(v)) ? "Number required" : null });
  if (!spot) return;
  const strike = await vscode.window.showInputBox({ title: "Strike Price (K)", value: "105", validateInput: (v) => isNaN(parseFloat(v)) ? "Number required" : null });
  if (!strike) return;
  const vol = await vscode.window.showInputBox({ title: "Implied Volatility (e.g. 0.20 = 20%)", value: "0.20", validateInput: (v) => isNaN(parseFloat(v)) ? "Number required" : null });
  if (!vol) return;
  try {
    const result = await apiRequest<{ result: FinanceBSMResult }>("POST", "/api/v1/finance/blackscholes", {
      option_type: optType,
      spot_price: parseFloat(spot),
      strike_price: parseFloat(strike),
      time_to_expiry: 0.25,
      risk_free_rate: 0.05,
      volatility: parseFloat(vol),
      dividend_yield: 0.0,
    });
    const r = result.result;
    const panel = vscode.window.createWebviewPanel("absoluteBSM", `A.B.S.O.L.U.T.E. Black-Scholes — ${optType.toUpperCase()}`, vscode.ViewColumn.Two, { enableScripts: false });
    panel.webview.html = bsmHtml(r, optType);
  } catch (err: unknown) {
    vscode.window.showErrorMessage(`Black-Scholes failed: ${err instanceof Error ? err.message : String(err)}`);
  }
}

async function computeFinanceFixedIncome() {
  const face = await vscode.window.showInputBox({ title: "Face Value (USD)", value: "1000", validateInput: (v) => isNaN(parseFloat(v)) ? "Number required" : null });
  if (!face) return;
  const coupon = await vscode.window.showInputBox({ title: "Coupon Rate (e.g. 0.05 = 5%)", value: "0.05", validateInput: (v) => isNaN(parseFloat(v)) ? "Number required" : null });
  if (!coupon) return;
  const maturity = await vscode.window.showInputBox({ title: "Maturity (years)", value: "10", validateInput: (v) => isNaN(parseInt(v)) ? "Number required" : null });
  if (!maturity) return;
  try {
    const result = await apiRequest<{ result: FinanceFixedIncomeResult }>("POST", "/api/v1/finance/fixed-income", {
      face_value: parseFloat(face),
      coupon_rate: parseFloat(coupon),
      maturity_years: parseInt(maturity),
      market_price: parseFloat(face) * 0.98,
      frequency: 2,
    });
    const r = result.result;
    vscode.window.showInformationMessage(
      `Bond: Price=${r.bond_price.toFixed(2)} YTM=${r.ytm_pct.toFixed(3)}% Duration=${r.duration_years.toFixed(2)}y DV01=${r.dv01.toFixed(4)}`
    );
  } catch (err: unknown) {
    vscode.window.showErrorMessage(`Fixed Income failed: ${err instanceof Error ? err.message : String(err)}`);
  }
}

async function computeFinanceCreditRisk() {
  const companyName = await vscode.window.showInputBox({ title: "Company Name", value: "ExampleCorp", validateInput: (v) => v.trim().length === 0 ? "Required" : null });
  if (!companyName) return;
  const collateral = await vscode.window.showQuickPick(["real_estate", "equipment", "inventory", "unsecured"], { title: "Collateral Type" });
  if (!collateral) return;
  try {
    const result = await apiRequest<{ result: FinanceCreditRiskResult }>("POST", "/api/v1/finance/credit-risk", {
      company_name: companyName,
      working_capital: 5000000,
      total_assets: 50000000,
      retained_earnings: 8000000,
      ebit: 3000000,
      market_cap: 40000000,
      total_liabilities: 25000000,
      revenue: 30000000,
      exposure_at_default: 10000000,
      collateral_type: collateral,
      collateral_coverage: 0.8,
      country_rating: "A",
    });
    const r = result.result;
    const panel = vscode.window.createWebviewPanel("absoluteCredit", `A.B.S.O.L.U.T.E. Credit Risk — ${companyName}`, vscode.ViewColumn.Two, { enableScripts: false });
    panel.webview.html = creditRiskHtml(r, companyName);
  } catch (err: unknown) {
    vscode.window.showErrorMessage(`Credit Risk failed: ${err instanceof Error ? err.message : String(err)}`);
  }
}

async function computeFinanceVaR() {
  const nPos = await vscode.window.showInputBox({ title: "Number of Portfolio Positions", value: "5", validateInput: (v) => { const n = parseInt(v); return n >= 1 && n <= 50 ? null : "Enter 1-50"; } });
  if (!nPos) return;
  const portValue = await vscode.window.showInputBox({ title: "Portfolio Value (USD)", value: "1000000", validateInput: (v) => isNaN(parseFloat(v)) ? "Number required" : null });
  if (!portValue) return;
  const n = parseInt(nPos);
  const positions = Array.from({ length: n }, (_, i) => ({
    symbol: `ASSET_${i + 1}`,
    weight_pct: parseFloat((100 / n).toFixed(2)),
    annual_vol_pct: 15 + Math.random() * 10,
    skewness: -0.3,
    excess_kurtosis: 1.5,
  }));
  try {
    const result = await apiRequest<{ result: FinanceVaRResult }>("POST", "/api/v1/finance/var", {
      positions,
      portfolio_value: parseFloat(portValue),
      horizon_days: 1,
      confidence_levels: [0.95, 0.99],
      n_simulations: 10000,
      include_stress_test: true,
      seed: 42,
    });
    const r = result.result;
    const panel = vscode.window.createWebviewPanel("absoluteVaR", "A.B.S.O.L.U.T.E. Monte Carlo VaR", vscode.ViewColumn.Two, { enableScripts: false });
    panel.webview.html = varHtml(r);
  } catch (err: unknown) {
    vscode.window.showErrorMessage(`VaR computation failed: ${err instanceof Error ? err.message : String(err)}`);
  }
}

// ─── Government v4.0 Commands ─────────────────────────────────────────────────

async function computeGovTaxGap() {
  const sectors = await vscode.window.showInputBox({ title: "Number of Tax Sectors", value: "10", validateInput: (v) => { const n = parseInt(v); return n >= 2 ? null : "Enter >= 2"; } });
  if (!sectors) return;
  const taxSystem = await vscode.window.showQuickPick(["vat", "income", "corporate", "mixed", "wealth"], { title: "Tax System" });
  if (!taxSystem) return;
  try {
    const result = await apiRequest<{ result: GovernmentTaxResult }>("POST", "/api/v1/government/tax", {
      sectors: Array(parseInt(sectors)).fill({ sector: "sector_1", num_taxpayers: 10000, avg_income: 50000, tax_rate: 0.20 }),
      tax_system: taxSystem,
      gdp_billions: 200,
    });
    const r = result.result;
    vscode.window.showInformationMessage(
      `Tax Gap: ${r.tax_gap_pct.toFixed(1)}% | Recovery Potential: $${(r.recovery_potential / 1e9).toFixed(2)}B | Risk: ${r.risk_level}`
    );
  } catch (err: unknown) {
    vscode.window.showErrorMessage(`Tax Gap failed: ${err instanceof Error ? err.message : String(err)}`);
  }
}

async function computeGovCompliance() {
  const agencyName = await vscode.window.showInputBox({ title: "Agency Name", value: "Ministry of Finance", validateInput: (v) => v.trim().length === 0 ? "Required" : null });
  if (!agencyName) return;
  const jurisdiction = await vscode.window.showQuickPick(["EU", "US", "UK", "UA", "NATO"], { title: "Jurisdiction" });
  if (!jurisdiction) return;
  try {
    const result = await apiRequest<{ result: GovernmentComplianceResult }>("POST", "/api/v1/government/compliance", {
      agency_name: agencyName,
      jurisdiction,
      agency_type: "ministry",
      compliance_records: [
        { domain: "GDPR", has_policy: true, last_audit_days: 90, quality_score: 8, incidents_last_year: 1, staff_trained_pct: 85 },
        { domain: "AML", has_policy: true, last_audit_days: 180, quality_score: 7, incidents_last_year: 0, staff_trained_pct: 90 },
      ],
    });
    const r = result.result;
    vscode.window.showInformationMessage(
      `Compliance: ${r.overall_score_pct.toFixed(1)}% (${r.compliance_level})`
    );
  } catch (err: unknown) {
    vscode.window.showErrorMessage(`Compliance failed: ${err instanceof Error ? err.message : String(err)}`);
  }
}

async function computeGovDebt() {
  const nBonds = await vscode.window.showInputBox({ title: "Number of Bonds in Portfolio", value: "10", validateInput: (v) => { const n = parseInt(v); return n >= 2 ? null : "Enter >= 2"; } });
  if (!nBonds) return;
  const gdp = await vscode.window.showInputBox({ title: "GDP (billions USD)", value: "200", validateInput: (v) => isNaN(parseFloat(v)) ? "Number required" : null });
  if (!gdp) return;
  try {
    const n = parseInt(nBonds);
    const result = await apiRequest<{ result: GovernmentDebtResult }>("POST", "/api/v1/government/debt", {
      bonds: Array(n).fill({ face_value: 1000, maturity: 5, coupon: 0.05, currency: "USD", holder_type: "domestic" }),
      gdp: parseFloat(gdp) * 1e9,
    });
    const r = result.result;
    const panel = vscode.window.createWebviewPanel("absoluteDebt", "A.B.S.O.L.U.T.E. Sovereign Debt", vscode.ViewColumn.Two, { enableScripts: false });
    panel.webview.html = debtHtml(r);
  } catch (err: unknown) {
    vscode.window.showErrorMessage(`Debt Portfolio failed: ${err instanceof Error ? err.message : String(err)}`);
  }
}

async function computeGovRIA() {
  const title = await vscode.window.showInputBox({ title: "Regulation Title", value: "Digital Services Regulation", validateInput: (v) => v.trim().length === 0 ? "Required" : null });
  if (!title) return;
  const regType = await vscode.window.showQuickPick(["digital", "financial", "environmental", "health", "safety", "labor", "consumer", "security"], { title: "Regulation Type" });
  if (!regType) return;
  try {
    const result = await apiRequest<{ result: GovernmentRIAResult }>("POST", "/api/v1/government/ria", {
      regulation_title: title,
      regulation_type: regType,
      impacts: [
        { sector: "tech", affected_entities: 5000, compliance_cost_m: 100, benefit_estimate_m: 250 },
        { sector: "finance", affected_entities: 1000, compliance_cost_m: 50, benefit_estimate_m: 120 },
      ],
      timeline_years: 3,
      discount_rate: 0.05,
      ai_systems_affected: regType === "digital" || regType === "security",
    });
    const r = result.result;
    vscode.window.showInformationMessage(
      `RIA: BCR=${r.bcr.toFixed(2)} Score=${r.ria_score.toFixed(1)} Risk=${r.implementation_risk}${r.eu_ai_act_applies ? " | EU AI Act applies!" : ""}`
    );
  } catch (err: unknown) {
    vscode.window.showErrorMessage(`RIA failed: ${err instanceof Error ? err.message : String(err)}`);
  }
}

async function computeGovKPI() {
  const nAgencies = await vscode.window.showInputBox({ title: "Number of Government Agencies", value: "10", validateInput: (v) => { const n = parseInt(v); return n >= 1 ? null : "Enter >= 1"; } });
  if (!nAgencies) return;
  const country = await vscode.window.showInputBox({ title: "Country Code (e.g. UA, DE, FR)", value: "UA" });
  if (!country) return;
  try {
    const n = parseInt(nAgencies);
    const result = await apiRequest<{ result: GovernmentKPIResult }>("POST", "/api/v1/government/kpi", {
      agencies: Array(n).fill({
        agency_name: "Ministry", cofog_code: "01", budget_m: 500, staff_count: 200,
        services_digital_pct: 70, open_data_score: 0.75, avg_processing_days: 5,
        services_count: 30, citizen_satisfaction_0_100: 72,
      }),
      country: country.toUpperCase(),
    });
    const r = result.result;
    vscode.window.showInformationMessage(
      `EGDI Index=${r.egdi_index.toFixed(3)} | Avg DEA Efficiency=${(r.avg_dea_efficiency * 100).toFixed(1)}% | Advanced: ${r.advanced_count}`
    );
  } catch (err: unknown) {
    vscode.window.showErrorMessage(`KPI Dashboard failed: ${err instanceof Error ? err.message : String(err)}`);
  }
}

async function computeGovProcurement() {
  const nTenders = await vscode.window.showInputBox({ title: "Number of Tenders to Analyze", value: "20", validateInput: (v) => { const n = parseInt(v); return n >= 1 ? null : "Enter >= 1"; } });
  if (!nTenders) return;
  const contractType = await vscode.window.showQuickPick(["works", "services", "supplies", "light_services"], { title: "Contract Type (EU Dir. 2014/24)" });
  if (!contractType) return;
  try {
    const n = parseInt(nTenders);
    const result = await apiRequest<{ result: GovernmentProcurementResult }>("POST", "/api/v1/government/procurement", {
      tenders: Array(n).fill({
        title: "Infrastructure Contract", contract_value: 500000, contract_type: contractType,
        n_tenderers: 4, published_ojeu: true, is_sole_source: false,
        award_date: "2026-01-15", submission_deadline: "2025-12-01",
      }),
      authority: "National Procurement Agency",
      meat_weights: { price: 0.40, quality: 0.25, technical: 0.20, environmental: 0.10, social: 0.05, lifecycle: 0.00 },
    });
    const r = result.result;
    vscode.window.showInformationMessage(
      `Procurement: ${r.compliant_count}/${r.tenders_analyzed} compliant | Critical: ${r.critical_risk_count} | MEAT avg: ${r.meat_avg_score.toFixed(2)}`
    );
  } catch (err: unknown) {
    vscode.window.showErrorMessage(`Procurement failed: ${err instanceof Error ? err.message : String(err)}`);
  }
}

// ─── Pharma v2.0 Commands ─────────────────────────────────────────────────────

async function computePharmaADMET() {
  const compound = await vscode.window.showInputBox({ title: "A.B.S.O.L.U.T.E.: ADMET Profile", prompt: "Compound name or SMILES", value: "Ibuprofen", validateInput: (v) => v.trim().length === 0 ? "Required" : null });
  if (!compound) return;
  const mw = await vscode.window.showInputBox({ title: "Molecular Weight (g/mol)", value: "206.28", validateInput: (v) => isNaN(parseFloat(v)) ? "Number required" : null });
  if (!mw) return;
  const logp = await vscode.window.showInputBox({ title: "LogP (lipophilicity)", value: "3.97", validateInput: (v) => isNaN(parseFloat(v)) ? "Number required" : null });
  if (!logp) return;
  try {
    const result = await apiRequest<{ result: PharmaADMETResult }>("POST", "/api/v1/pharma/admet", {
      compound, molecular_weight: parseFloat(mw), logp: parseFloat(logp),
      hbd: 1, hba: 2, rotatable_bonds: 3, tpsa: 37.3,
    });
    const r = result.result;
    const panel = vscode.window.createWebviewPanel("absoluteADMET", `A.B.S.O.L.U.T.E. ADMET — ${compound}`, vscode.ViewColumn.Two, { enableScripts: false });
    panel.webview.html = admetHtml(r);
  } catch (err: unknown) {
    vscode.window.showErrorMessage(`ADMET failed: ${err instanceof Error ? err.message : String(err)}`);
  }
}

// ─── Defense v3.0 Commands ────────────────────────────────────────────────────

async function computeDefensePUF() {
  const env = await vscode.window.showQuickPick(["field", "lab", "exercise", "garrison", "classified"], { title: "A.B.S.O.L.U.T.E.: PUF Auth — Environment" });
  if (!env) return;
  const classification = await vscode.window.showQuickPick(["UNCLASSIFIED", "CONFIDENTIAL", "SECRET", "TOP_SECRET"], { title: "Classification Level" });
  if (!classification) return;
  try {
    const result = await apiRequest<{ result: DefensePUFResult }>("POST", "/api/v1/defense/puf", {
      challenge_bits: 64, environment: env, classification, crps: 10,
    });
    const r = result.result;
    const badge = r.iff_result === "FRIEND" ? "✓ FRIEND" : r.iff_result === "FOE" ? "⚠ FOE" : "? UNKNOWN";
    vscode.window.showInformationMessage(
      `PUF: ${badge} | Certainty=${(r.certainty * 100).toFixed(1)}% | IntraHD=${r.intra_hd.toFixed(3)} | AirGap=${r.air_gap}`
    );
  } catch (err: unknown) {
    vscode.window.showErrorMessage(`PUF Auth failed: ${err instanceof Error ? err.message : String(err)}`);
  }
}

async function computeDefenseSitRep() {
  const nUnits = await vscode.window.showInputBox({ title: "A.B.S.O.L.U.T.E.: Force SitRep — Number of Units", value: "10", validateInput: (v) => { const n = parseInt(v); return n >= 1 ? null : "Enter >= 1"; } });
  if (!nUnits) return;
  const threat = await vscode.window.showQuickPick(["LOW", "MEDIUM", "HIGH", "CRITICAL"], { title: "Threat Level" });
  if (!threat) return;
  try {
    const n = parseInt(nUnits);
    const result = await apiRequest<{ result: DefenseSitRepResult }>("POST", "/api/v1/defense/sitrep", {
      units: Array(n).fill({ unit_id: "BTG-1", unit_type: "battalion", strength_pct: 85, ammo_pct: 70, fuel_pct: 80, comms_pct: 90, medical_pct: 75 }),
      threat_level: threat, environment: "urban", mission_type: "attack",
    });
    const r = result.result;
    const badge = r.mission_feasibility === "GO" ? "✓ GO" : r.mission_feasibility === "NO_GO" ? "✗ NO_GO" : "~ CONDITIONAL";
    vscode.window.showInformationMessage(
      `SitRep: ${badge} | Readiness=${r.overall_readiness_pct.toFixed(1)}% | Effectiveness=${(r.combat_effectiveness * 100).toFixed(1)}% | Duration=${r.duration_h.toFixed(1)}h`
    );
  } catch (err: unknown) {
    vscode.window.showErrorMessage(`SitRep failed: ${err instanceof Error ? err.message : String(err)}`);
  }
}

async function computeDefenseSTANAG() {
  const nSystems = await vscode.window.showInputBox({ title: "A.B.S.O.L.U.T.E.: STANAG 4586 — Number of UCS Systems", value: "5", validateInput: (v) => { const n = parseInt(v); return n >= 1 && n <= 20 ? null : "Enter 1-20"; } });
  if (!nSystems) return;
  const loi = await vscode.window.showQuickPick(["1", "2", "3", "4", "5"], { title: "Minimum LOI Required (Level of Interoperability)" });
  if (!loi) return;
  try {
    const n = parseInt(nSystems);
    const result = await apiRequest<{ result: DefenseSTANAGResult }>("POST", "/api/v1/defense/stanag", {
      systems: Array(n).fill({
        platform_type: "UAV", loi_required: parseInt(loi), loi_achieved: parseInt(loi),
        encryption_level: 3, interface_type: "ethernet", latency_ms: 50,
        iff_certified: true, proprietary_waveforms: false,
      }),
    });
    const r = result.result;
    const panel = vscode.window.createWebviewPanel("absoluteSTANAG", "A.B.S.O.L.U.T.E. STANAG 4586", vscode.ViewColumn.Two, { enableScripts: false });
    panel.webview.html = stanagHtml(r);
  } catch (err: unknown) {
    vscode.window.showErrorMessage(`STANAG failed: ${err instanceof Error ? err.message : String(err)}`);
  }
}

async function computeDefenseISR() {
  const nSensors = await vscode.window.showInputBox({ title: "A.B.S.O.L.U.T.E.: ISR Sensor Fusion — Number of Sensors", value: "4", validateInput: (v) => { const n = parseInt(v); return n >= 2 && n <= 8 ? null : "Enter 2-8"; } });
  if (!nSensors) return;
  const environment = await vscode.window.showQuickPick(["clear", "urban", "jungle", "night", "adverse_weather", "arctic"], { title: "Environment" });
  if (!environment) return;
  try {
    const n = parseInt(nSensors);
    const sensorTypes = ["radar", "optical", "ir", "sar", "lidar", "acoustic", "seismic", "hyperspectral"].slice(0, n);
    const result = await apiRequest<{ result: DefenseISRResult }>("POST", "/api/v1/defense/isr", {
      sensors: sensorTypes.map((t) => ({ sensor_type: t, pd: 0.85, false_alarm_rate: 0.05, coverage_km2: 100, weight: 1.0 })),
      target: "vehicle",
      environment,
    });
    const r = result.result;
    vscode.window.showInformationMessage(
      `ISR: Fused Pd=${(r.fused_pd * 100).toFixed(1)}% | FAR=${r.fused_far.toExponential(2)} | SNR=${r.snr_estimate.toFixed(1)} dB | ${n} sensors`
    );
  } catch (err: unknown) {
    vscode.window.showErrorMessage(`ISR Fusion failed: ${err instanceof Error ? err.message : String(err)}`);
  }
}

async function computeDefenseEW() {
  const nEmitters = await vscode.window.showInputBox({ title: "A.B.S.O.L.U.T.E.: EW Spectrum Analysis — Number of Emitters", value: "5", validateInput: (v) => { const n = parseInt(v); return n >= 1 && n <= 10 ? null : "Enter 1-10"; } });
  if (!nEmitters) return;
  const mission = await vscode.window.showQuickPick(["jamming", "elint", "deception", "suppression", "protection"], { title: "EW Mission" });
  if (!mission) return;
  try {
    const n = parseInt(nEmitters);
    const result = await apiRequest<{ result: DefenseEWResult }>("POST", "/api/v1/defense/ew", {
      emitters: Array(n).fill({ freq_mhz: 2400, power_dbm: 30, modulation: "OFDM", bandwidth_mhz: 20, is_hostile: true }),
      mission,
      jammer_power_dbm: 40,
    });
    const r = result.result;
    const panel = vscode.window.createWebviewPanel("absoluteEW", "A.B.S.O.L.U.T.E. EW Spectrum", vscode.ViewColumn.Two, { enableScripts: false });
    panel.webview.html = ewHtml(r);
  } catch (err: unknown) {
    vscode.window.showErrorMessage(`EW Analysis failed: ${err instanceof Error ? err.message : String(err)}`);
  }
}

// ─── Security Audit Command ───────────────────────────────────────────────────

async function computeSecurityAudit() {
  const target = await vscode.window.showInputBox({ title: "A.B.S.O.L.U.T.E.: Security Audit — Audit Target", value: "absolute_api", validateInput: (v) => v.trim().length === 0 ? "Required" : null });
  if (!target) return;
  await vscode.window.withProgress({ location: vscode.ProgressLocation.Notification, title: "A.B.S.O.L.U.T.E.: Running 7-agent holomisha Security Audit…" }, async () => {
    try {
      const result = await apiRequest<{ result: SecurityAuditResult }>("POST", "/api/v1/security/audit", { target });
      const r = result.result;
      const panel = vscode.window.createWebviewPanel("absoluteSecAudit", `A.B.S.O.L.U.T.E. Security Audit — ${target}`, vscode.ViewColumn.Two, { enableScripts: false });
      panel.webview.html = secAuditHtml(r);
    } catch (err: unknown) {
      vscode.window.showErrorMessage(`Security Audit failed: ${err instanceof Error ? err.message : String(err)}`);
    }
  });
}

// ─── Developer Key + Credits Commands ────────────────────────────────────────

async function setDeveloperKey() {
  const value = await vscode.window.showInputBox({
    title: "A.B.S.O.L.U.T.E.: Set Developer API Key",
    prompt: "Enter your Developer API key (aqoe_live_* or aqoe_test_*). Takes priority over License Key.",
    password: true,
    placeHolder: "aqoe_live_xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx",
  });
  if (value !== undefined) {
    await vscode.workspace.getConfiguration("absolute").update("developerKey", value, vscode.ConfigurationTarget.Global);
    vscode.window.showInformationMessage(value ? "Developer API key saved." : "Developer API key cleared (using License Key).");
  }
}

async function checkCreditsBalance() {
  try {
    const result = await apiRequest<{ balance: number; tier: string; lifetime_used: number }>("GET", "/api/v1/billing/credits/balance");
    vscode.window.showInformationMessage(
      `Quantum Credits: ${result.balance.toLocaleString()} QC remaining | Tier: ${result.tier} | Lifetime used: ${result.lifetime_used.toLocaleString()} QC`
    );
  } catch (err: unknown) {
    vscode.window.showErrorMessage(`Credits check failed (requires Developer API key or JWT): ${err instanceof Error ? err.message : String(err)}`);
  }
}

// ─── Status Bar ───────────────────────────────────────────────────────────────

let statusBarItem: vscode.StatusBarItem;
let statusBarTimer: ReturnType<typeof setInterval> | undefined;

function createStatusBar(context: vscode.ExtensionContext) {
  statusBarItem = vscode.window.createStatusBarItem(
    vscode.StatusBarAlignment.Right,
    100
  );
  statusBarItem.command = "absolute.setEngineMode";
  context.subscriptions.push(statusBarItem);

  updateStatusBar();

  const cfg = getConfig();
  if (cfg.showStatusBar) {
    statusBarItem.show();
    startStatusBarTimer(cfg.statusBarInterval);
  }
}

function startStatusBarTimer(intervalSeconds: number) {
  if (statusBarTimer) {
    clearInterval(statusBarTimer);
  }
  statusBarTimer = setInterval(updateStatusBar, intervalSeconds * 1000);
}

async function updateStatusBar() {
  const cfg = getConfig();
  if (!cfg.showStatusBar) {
    statusBarItem.hide();
    return;
  }

  statusBarItem.text = "$(loading~spin) ABSOLUTE";
  statusBarItem.tooltip = "A.B.S.O.L.U.T.E. — checking server…";

  const modeShort = engineModeLabel(cfg.engineMode);
  const modeDisplay = cfg.engineMode === "auto" ? "" : `|${modeShort}`;

  try {
    const health = await apiRequest<HealthResult>("GET", "/health");
    const engineShort =
      health.engine === "rust_native"
        ? "Rust"
        : health.engine === "wasm_log_tensor"
          ? "WASM-LT"
          : health.engine === "wasm_unlimited_sovereign"
            ? "WASM-US"
            : health.engine === "asymptotic_crossover"
              ? "Rust∞"
              : health.engine;

    // Format: "⚡ ABSOLUTE [Rust]" or "⚡ ABSOLUTE [Rust|Rust]" when forced
    statusBarItem.text = `$(zap) ABSOLUTE [${engineShort}${modeDisplay}]`;
    statusBarItem.tooltip = [
      `A.B.S.O.L.U.T.E. — ${health.status}`,
      `Active engine : ${health.engine}`,
      `Mode override : ${cfg.engineMode === "auto" ? "auto (Poincaré)" : cfg.engineMode}`,
      `Computations  : ${health.total_computations.toLocaleString()}`,
      `Uptime        : ${Math.floor(health.uptime_seconds / 60)}m`,
      `Redis         : ${health.redis_connected ? "✓" : "✗"}`,
      `v${health.version}`,
      "",
      "Click to change engine mode",
    ].join("\n");
    statusBarItem.backgroundColor = undefined;
  } catch {
    statusBarItem.text = `$(warning) ABSOLUTE [offline${modeDisplay}]`;
    statusBarItem.tooltip = `A.B.S.O.L.U.T.E. server unreachable at ${cfg.apiUrl}`;
    statusBarItem.backgroundColor = new vscode.ThemeColor(
      "statusBarItem.warningBackground"
    );
  }
}

async function setEngineMode(): Promise<void> {
  const cfg = getConfig();
  const items: vscode.QuickPickItem[] = [
    {
      label: "$(sync) Auto (Poincaré routing)",
      description: "auto",
      detail: "Engine selected automatically by qubit count via Poincaré disk geometry",
      picked: cfg.engineMode === "auto",
    },
    {
      label: "$(zap) Rust Native",
      description: "rust_native",
      detail: "363.6M ops/sec peak — forces Rust for N≤1023, WASM fallback for N>1023",
      picked: cfg.engineMode === "rust_native",
    },
    {
      label: "$(server-process) WASM SIMD128",
      description: "wasm",
      detail: "14.6M ops/sec peak — forces WASM log-scalar for any qubit count",
      picked: cfg.engineMode === "wasm",
    },
    {
      label: "$(terminal) Python Fallback",
      description: "python",
      detail: "Pure Python — slowest, but no Rust/WASM dependency",
      picked: cfg.engineMode === "python",
    },
  ];

  const selected = await vscode.window.showQuickPick(items, {
    title: "A.B.S.O.L.U.T.E. — Select Compute Engine",
    placeHolder: `Current: ${cfg.engineMode}`,
    matchOnDescription: true,
  });

  if (!selected || !selected.description) {
    return;
  }

  const newMode = selected.description;
  await vscode.workspace
    .getConfiguration("absolute")
    .update("engineMode", newMode, vscode.ConfigurationTarget.Global);

  updateStatusBar();
  vscode.window.showInformationMessage(
    `AQOE engine mode set to: ${newMode === "auto" ? "auto (Poincaré)" : newMode}`
  );
}

// ─── Webview HTML helpers ─────────────────────────────────────────────────────

function baseStyle(): string {
  return `
    <style>
      body { font-family: var(--vscode-font-family); font-size: 13px;
             color: var(--vscode-editor-foreground); padding: 16px; }
      h1 { font-size: 18px; margin-bottom: 12px; }
      h2 { font-size: 14px; color: var(--vscode-descriptionForeground); }
      table { border-collapse: collapse; width: 100%; margin-top: 12px; }
      th, td { text-align: left; padding: 6px 12px;
               border-bottom: 1px solid var(--vscode-panel-border); }
      th { font-weight: 600; color: var(--vscode-descriptionForeground); }
      .ok { color: #4ec9b0; }
      .warn { color: #ce9178; }
      .error { color: #f44747; }
      .badge { display: inline-block; padding: 2px 8px; border-radius: 4px;
               font-size: 11px; font-weight: 600; }
      .badge-ok { background: #1e3a2e; color: #4ec9b0; }
      .badge-warn { background: #3a2a1e; color: #ce9178; }
      .badge-error { background: #3a1e1e; color: #f44747; }
    </style>`;
}

function loadingHtml(message: string): string {
  return `<!DOCTYPE html><html><head>${baseStyle()}</head><body>
    <h1>A.B.S.O.L.U.T.E. Quantum Engine</h1>
    <p>$(loading~spin) ${message}</p>
  </body></html>`;
}

function errorHtml(title: string, message: string): string {
  return `<!DOCTYPE html><html><head>${baseStyle()}</head><body>
    <h1>A.B.S.O.L.U.T.E. — ${title}</h1>
    <p class="error">${escHtml(message)}</p>
    <p>Check that the API server is running and your license key is valid.</p>
  </body></html>`;
}

function healthHtml(h: HealthResult): string {
  const statusClass = h.status === "healthy" ? "ok" : "warn";
  const rows = [
    ["Status", `<span class="${statusClass} badge badge-${statusClass}">${h.status}</span>`],
    ["Engine", h.engine],
    ["Version", h.version],
    ["Rust Native", h.rust_available ? '<span class="ok">✓ available</span>' : '<span class="warn">✗ unavailable</span>'],
    ["WASM Log-Tensor", h.wasm_available ? '<span class="ok">✓ available</span>' : '<span class="warn">✗ unavailable</span>'],
    ["Redis", h.redis_connected ? '<span class="ok">✓ connected</span>' : '<span class="warn">✗ in-memory fallback</span>'],
    ["Total Computations", h.total_computations.toLocaleString()],
    ["Uptime", `${Math.floor(h.uptime_seconds / 3600)}h ${Math.floor((h.uptime_seconds % 3600) / 60)}m`],
  ];

  const tableRows = rows
    .map(([k, v]) => `<tr><th>${k}</th><td>${v}</td></tr>`)
    .join("");

  return `<!DOCTYPE html><html><head>${baseStyle()}</head><body>
    <h1>A.B.S.O.L.U.T.E. System Health</h1>
    <table>${tableRows}</table>
  </body></html>`;
}

function benchmarkHtml(benchmarks: BenchmarkResult[]): string {
  if (!benchmarks || benchmarks.length === 0) {
    return errorHtml("No benchmark data", "Server returned empty results.");
  }

  const rows = benchmarks
    .map(
      (b) => `<tr>
      <td>${escHtml(b.engine)}</td>
      <td>${b.qubits.toLocaleString()}</td>
      <td>${b.ops_per_sec.toLocaleString()}</td>
      <td>${b.execution_time_ms.toFixed(3)} ms</td>
      <td><span class="badge badge-ok">${b.complexity}</span></td>
    </tr>`
    )
    .join("");

  return `<!DOCTYPE html><html><head>${baseStyle()}</head><body>
    <h1>A.B.S.O.L.U.T.E. Engine Benchmark</h1>
    <table>
      <thead><tr>
        <th>Engine</th><th>Qubits</th><th>Ops/sec</th><th>Latency</th><th>Complexity</th>
      </tr></thead>
      <tbody>${rows}</tbody>
    </table>
  </body></html>`;
}

function escHtml(s: string): string {
  return s
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

// ─── Activate / Deactivate ────────────────────────────────────────────────────

export function activate(context: vscode.ExtensionContext) {
  // Register all commands
  const commands: [string, () => Promise<void>][] = [
    // Core commands
    ["absolute.computeSelection", computeAmplitudeForSelection],
    ["absolute.runBenchmark", runBenchmark],
    ["absolute.showHealth", showHealth],
    ["absolute.openDocs", openDocs],
    ["absolute.setApiUrl", setApiUrl],
    ["absolute.setLicenseKey", setLicenseKey],
    // Industrial modules (existing)
    ["absolute.computeLogistics", computeLogistics],
    ["absolute.computeFinance", computeFinance],
    // P0+P1+P2 Math Tools
    ["absolute.computePoincare", computePoincare],
    ["absolute.computeRicci", computeRicci],
    ["absolute.computeRiemann", computeRiemann],
    // Climate Module
    ["absolute.computeClimatePrediction", computeClimatePrediction],
    ["absolute.computeOceanTurbulence", computeOceanTurbulence],
    ["absolute.computeUrbanHeat", computeUrbanHeat],
    // Pharma Module
    ["absolute.computePharmaScreen", computePharmaScreen],
    ["absolute.computeProteinFold", computeProteinFold],
    ["absolute.computeVQE", computeVQE],
    // Government Module
    ["absolute.optimizeBudget", optimizeBudget],
    ["absolute.detectFraud", detectFraud],
    ["absolute.optimizeUrban", optimizeUrban],
    ["absolute.dispatchEmergency", dispatchEmergency],
    // Defense Module
    ["absolute.detectThreats", detectThreats],
    ["absolute.analyzeIntelligence", analyzeIntelligence],
    ["absolute.assessCrypto", assessCrypto],
    // Energy Grid Module
    ["absolute.optimizeEnergyGrid", optimizeEnergyGrid],
    ["absolute.benchmarkEnergyGrid", benchmarkEnergyGrid],
    // UIT Module
    ["absolute.synthesizeUIT", synthesizeUIT],
    ["absolute.benchmarkUIT", benchmarkUIT],
    // Engine Mode + Developer Key
    ["absolute.setEngineMode", setEngineMode],
    ["absolute.setDeveloperKey", setDeveloperKey],
    // Finance v3.0
    ["absolute.computeFinanceBSM", computeFinanceBSM],
    ["absolute.computeFinanceFixedIncome", computeFinanceFixedIncome],
    ["absolute.computeFinanceCreditRisk", computeFinanceCreditRisk],
    ["absolute.computeFinanceVaR", computeFinanceVaR],
    // Government v4.0
    ["absolute.computeGovTaxGap", computeGovTaxGap],
    ["absolute.computeGovCompliance", computeGovCompliance],
    ["absolute.computeGovDebt", computeGovDebt],
    ["absolute.computeGovRIA", computeGovRIA],
    ["absolute.computeGovKPI", computeGovKPI],
    ["absolute.computeGovProcurement", computeGovProcurement],
    // Pharma v3.0 — 6 submodules + Help
    ["absolute.computePharmaScreen", computePharmaScreen],
    ["absolute.computePharmaADMET", computePharmaADMET],
    ["absolute.computePharmaPhysChem", computePhysChem],
    ["absolute.computePharmaFold", computeProteinFold],
    ["absolute.computePharmaVQE", computeVQE],
    ["absolute.computePharmaExport", computeExport],
    ["absolute.showPharmaHelp", showPharmaHelp],
    // Defense v3.0
    ["absolute.computeDefensePUF", computeDefensePUF],
    ["absolute.computeDefenseSitRep", computeDefenseSitRep],
    ["absolute.computeDefenseSTANAG", computeDefenseSTANAG],
    ["absolute.computeDefenseISR", computeDefenseISR],
    ["absolute.computeDefenseEW", computeDefenseEW],
    // Security + Credits
    ["absolute.computeSecurityAudit", computeSecurityAudit],
    ["absolute.checkCreditsBalance", checkCreditsBalance],
  ];

  for (const [id, handler] of commands) {
    context.subscriptions.push(
      vscode.commands.registerCommand(id, handler)
    );
  }

  // Status bar
  createStatusBar(context);

  // Refresh status bar when configuration changes
  context.subscriptions.push(
    vscode.workspace.onDidChangeConfiguration((e) => {
      if (e.affectsConfiguration("absolute")) {
        const cfg = getConfig();
        updateStatusBar();
        // Restart timer if interval changed
        if (e.affectsConfiguration("absolute.statusBarInterval")) {
          startStatusBarTimer(cfg.statusBarInterval);
        }
      }
    })
  );

  // Cleanup decorations when editor closes
  context.subscriptions.push(
    vscode.window.onDidChangeActiveTextEditor((editor) => {
      if (!editor) {
        return;
      }
      clearDecorations(editor);
    })
  );
}

// ─── Webview HTML Helpers ─────────────────────────────────────────────────────

function poincareHtml(result: PoincareRegimeResult): string {
  return `
    <!DOCTYPE html><html><head><title>A.B.S.O.L.U.T.E. Poincaré</title>
    <style>
      body{font-family:monospace;padding:20px;background:#1e1e1e;color:#d4d4d4}
      h1{color:#569cd6;font-size:18px}
      .metric{background:#2d2d2d;padding:8px 12px;margin:4px 0;border-left:3px solid #569cd6}
      .label{color:#9cdcfe}
      .value{color:#ce9178;font-weight:bold}
    </style></head><body>
    <h1>Poincaré Disk Geometric Regime</h1>
    <div class="metric"><span class="label">Qubits:</span> <span class="value">${result.qubits}</span></div>
    <div class="metric"><span class="label">Hyperbolic Radius:</span> <span class="value">${result.hyperbolic_radius.toFixed(4)}</span></div>
    <div class="metric"><span class="label">Regime:</span> <span class="value">${result.regime}</span></div>
    <div class="metric"><span class="label">Engine:</span> <span class="value">${result.selected_engine}</span></div>
    <div class="metric"><span class="label">Formula:</span> <span class="value">${result.formula}</span></div>
    </body></html>`;
}

function ricciHtml(result: RicciSmoothResult): string {
  return `
    <!DOCTYPE html><html><head><title>A.B.S.O.L.U.T.E. Ricci Flow</title>
    <style>
      body{font-family:monospace;padding:20px;background:#1e1e1e;color:#d4d4d4}
      h1{color:#569cd6;font-size:18px}
      .metric{background:#2d2d2d;padding:8px 12px;margin:4px 0;border-left:3px solid #569cd6}
      .label{color:#9cdcfe}
      .value{color:#ce9178;font-weight:bold}
      .success{color:#4ec9b0}
    </style></head><body>
    <h1>Ricci Flow Energy Landscape Smoothing</h1>
    <div class="metric"><span class="label">Grid Size:</span> <span class="value">${result.grid_size.join('x')}</span></div>
    <div class="metric"><span class="label">Iterations:</span> <span class="value">${result.iterations}</span></div>
    <div class="metric"><span class="label">Convergence:</span> <span class="value ${result.convergence ? 'success' : ''}">${result.convergence ? '✓ YES' : '✗ NO'}</span></div>
    <div class="metric"><span class="label">Variance Reduction:</span> <span class="value">${result.variance_reduction.toFixed(2)}%</span></div>
    </body></html>`;
}

function riemannHtml(result: RiemannGradientResult): string {
  return `
    <!DOCTYPE html><html><head><title>A.B.S.O.L.U.T.E. Riemann Gradient</title>
    <style>
      body{font-family:monospace;padding:20px;background:#1e1e1e;color:#d4d4d4}
      h1{color:#569cd6;font-size:18px}
      .metric{background:#2d2d2d;padding:8px 12px;margin:4px 0;border-left:3px solid #569cd6}
      .label{color:#9cdcfe}
      .value{color:#ce9178;font-weight:bold}
    </style></head><body>
    <h1>Riemann Sphere VQE Gradient</h1>
    <div class="metric"><span class="label">Epsilon:</span> <span class="value">${result.epsilon}</span></div>
    <div class="metric"><span class="label">Theta:</span> <span class="value">${result.theta}</span></div>
    <div class="metric"><span class="label">Gradient:</span> <span class="value">${result.gradient.toFixed(6)}</span></div>
    <div class="metric"><span class="label">Chart:</span> <span class="value">${result.chart}</span></div>
    <div class="metric"><span class="label">Continuity:</span> <span class="value">${result.continuity}</span></div>
    </body></html>`;
}

function climatePredictionHtml(result: ClimatePredictionResult): string {
  const risks = result.risk_assessments.map(r => `
    <div class="metric">
      <div><span class="label">Disaster:</span> <span class="value">${r.disaster_type}</span></div>
      <div><span class="label">Probability:</span> <span class="value">${(r.probability * 100).toFixed(2)}%</span></div>
      <div><span class="label">Risk Level:</span> <span class="value">${r.risk_level}</span></div>
    </div>`).join('');
  return `
    <!DOCTYPE html><html><head><title>A.B.S.O.L.U.T.E. Climate</title>
    <style>
      body{font-family:monospace;padding:20px;background:#1e1e1e;color:#d4d4d4}
      h1{color:#569cd6;font-size:18px}
      .metric{background:#2d2d2d;padding:8px 12px;margin:4px 0;border-left:3px solid #569cd6}
      .label{color:#9cdcfe}
      .value{color:#ce9178;font-weight:bold}
    </style></head><body>
    <h1>Climate Disaster Prediction — ${result.region}</h1>
    <div class="metric"><span class="label">Horizon:</span> <span class="value">${result.horizon_hours}h</span></div>
    ${risks}
    <div class="metric"><span class="label">Sensors Processed:</span> <span class="value">${result.total_sensors_processed}</span></div>
    </body></html>`;
}

function oceanTurbulenceHtml(result: OceanTurbulenceResult): string {
  return `
    <!DOCTYPE html><html><head><title>A.B.S.O.L.U.T.E. Ocean</title>
    <style>
      body{font-family:monospace;padding:20px;background:#1e1e1e;color:#d4d4d4}
      h1{color:#569cd6;font-size:18px}
      .metric{background:#2d2d2d;padding:8px 12px;margin:4px 0;border-left:3px solid #569cd6}
      .label{color:#9cdcfe}
      .value{color:#ce9178;font-weight:bold}
      .warning{color:#f44747;font-weight:bold}
    </style></head><body>
    <h1>Ocean Turbulence Analysis</h1>
    <div class="metric"><span class="label">Location:</span> <span class="value">${result.region.lat.toFixed(2)}, ${result.region.lon.toFixed(2)}</span></div>
    <div class="metric"><span class="label">Spiral Deviation:</span> <span class="value">${result.spiral_deviation.toFixed(4)}</span></div>
    <div class="metric"><span class="label">Turbulence:</span> <span class="value">${result.turbulence_intensity.toFixed(2)}</span></div>
    <div class="metric"><span class="label">Anomaly:</span> <span class="value ${result.anomaly_detected ? 'warning' : ''}">${result.anomaly_detected ? '⚠ DETECTED' : '✓ Normal'}</span></div>
    </body></html>`;
}

function urbanHeatHtml(result: UrbanHeatResult): string {
  return `
    <!DOCTYPE html><html><head><title>A.B.S.O.L.U.T.E. Urban Heat</title>
    <style>
      body{font-family:monospace;padding:20px;background:#1e1e1e;color:#d4d4d4}
      h1{color:#569cd6;font-size:18px}
      .metric{background:#2d2d2d;padding:8px 12px;margin:4px 0;border-left:3px solid #569cd6}
      .label{color:#9cdcfe}
      .value{color:#ce9178;font-weight:bold}
      .success{color:#4ec9b0}
    </style></head><body>
    <h1>Urban Heat Island — ${result.city_name}</h1>
    <div class="metric"><span class="label">Current Heat Index:</span> <span class="value">${result.current_heat_index.toFixed(2)}</span></div>
    <div class="metric"><span class="label">Optimized Heat Index:</span> <span class="value">${result.optimized_heat_index.toFixed(2)}</span></div>
    <div class="metric"><span class="label">Reduction:</span> <span class="value success">${result.heat_reduction_pct.toFixed(2)}%</span></div>
    <div class="metric"><span class="label">Lives Impacted:</span> <span class="value">${result.lives_impacted}</span></div>
    </body></html>`;
}

function pharmaScreenHtml(result: PharmaScreenResult): string {
  const hits = result.hits.slice(0, 10).map(h => `
    <tr><td>${h.id}</td><td>${h.binding_energy_kcal_mol.toFixed(2)}</td><td>${h.ic50_nm.toFixed(2)}</td><td>${h.pic50.toFixed(2)}</td><td>${h.qed_score.toFixed(2)}</td><td>${h.drug_potency_class}</td></tr>`).join('');
  return `
    <!DOCTYPE html><html><head><title>A.B.S.O.L.U.T.E. Pharma v3.0</title>
    <style>
      body{font-family:monospace;padding:20px;background:#1e1e1e;color:#d4d4d4}
      h1{color:#569cd6;font-size:18px}
      .metric{background:#2d2d2d;padding:8px 12px;margin:4px 0;border-left:3px solid #569cd6}
      .label{color:#9cdcfe}
      .value{color:#ce9178;font-weight:bold}
      table{width:100%;border-collapse:collapse;margin-top:10px}
      th,td{padding:4px 8px;text-align:left;border-bottom:1px solid #3c3c3c}
      th{color:#569cd6}
    </style></head><body>
    <h1>Drug Screening v3.0 — ${result.status}</h1>
    <div class="metric"><span class="label">Target Protein:</span> <span class="value">${result.target_protein}</span></div>
    <div class="metric"><span class="label">Total Compounds:</span> <span class="value">${result.total_compounds}</span></div>
    <div class="metric"><span class="label">Hits Found:</span> <span class="value">${result.hits_count}</span></div>
    <div class="metric"><span class="label">Binding Threshold:</span> <span class="value">${result.binding_threshold_kcal} kcal/mol</span></div>
    ${result.reference_comparison ? `<h2>Reference Comparison</h2><div class="metric"><span class="label">vs ${result.reference_comparison.reference_name}:</span> <span class="value">ΔΔG=${result.reference_comparison.delta_delta_g_kcal.toFixed(2)} kcal/mol</span></div>` : ''}
    <h2>Top Hits (showing ${Math.min(10, result.hits.length)})</h2>
    <table><tr><th>ID</th><th>Binding Energy</th><th>IC50 (nM)</th><th>pIC50</th><th>QED</th><th>Potency</th></tr>${hits}</table>
    <p>Engine: ${result.engine} | Time: ${result.execution_time_ms.toFixed(2)} ms</p>
    </body></html>`;
}

function proteinFoldHtml(result: PharmaFoldResult): string {
  return `
    <!DOCTYPE html><html><head><title>A.B.S.O.L.U.T.E. Protein Fold v3.0</title>
    <style>
      body{font-family:monospace;padding:20px;background:#1e1e1e;color:#d4d4d4}
      h1{color:#569cd6;font-size:18px}
      .metric{background:#2d2d2d;padding:8px 12px;margin:4px 0;border-left:3px solid #569cd6}
      .label{color:#9cdcfe}
      .value{color:#ce9178;font-weight:bold}
    </style></head><body>
    <h1>Protein Folding v3.0</h1>
    <div class="metric"><span class="label">Sequence:</span> <span class="value">${result.sequence} (${result.sequence_length} aa)</span></div>
    <div class="metric"><span class="label">Minimum Energy:</span> <span class="value">${result.minimum_energy.toFixed(2)} kcal/mol</span></div>
    <div class="metric"><span class="label">Secondary Structure:</span> <span class="value">Helix ${(result.secondary_structure.helix * 100).toFixed(1)}% | Sheet ${(result.secondary_structure.sheet * 100).toFixed(1)}% | Coil ${(result.secondary_structure.coil * 100).toFixed(1)}%</span></div>
    <div class="metric"><span class="label">Melting Temperature:</span> <span class="value">${result.melting_temperature_k.toFixed(2)} K</span></div>
    <div class="metric"><span class="label">Radius of Gyration:</span> <span class="value">${result.radius_of_gyration_A.toFixed(2)} Å</span></div>
    <p>Engine: ${result.engine} | Time: ${result.execution_time_ms.toFixed(2)} ms</p>
    </body></html>`;
}

function vqeHtml(result: PharmaVQEResult): string {
  return `
    <!DOCTYPE html><html><head><title>A.B.S.O.L.U.T.E. VQE v3.0</title>
    <style>
      body{font-family:monospace;padding:20px;background:#1e1e1e;color:#d4d4d4}
      h1{color:#569cd6;font-size:18px}
      .metric{background:#2d2d2d;padding:8px 12px;margin:4px 0;border-left:3px solid #569cd6}
      .label{color:#9cdcfe}
      .value{color:#ce9178;font-weight:bold}
      .success{color:#4ec9b0}
    </style></head><body>
    <h1>VQE Electronic Structure v3.0</h1>
    <div class="metric"><span class="label">Molecule:</span> <span class="value">${result.molecule}</span></div>
    <div class="metric"><span class="label">Basis Set:</span> <span class="value">${result.basis_set}</span></div>
    <div class="metric"><span class="label">Ground State Energy:</span> <span class="value">${result.ground_state_energy_hartree.toFixed(6)} Ha (${result.ground_state_energy_ev.toFixed(2)} eV)</span></div>
    <div class="metric"><span class="label">HOMO-LUMO Gap:</span> <span class="value">${result.homo_lumo_gap.toFixed(6)} Ha</span></div>
    <div class="metric"><span class="label">Converged:</span> <span class="value ${result.converged ? 'success' : ''}">${result.converged ? '✓ YES' : '✗ NO'} (${result.iterations} iterations)</span></div>
    <div class="metric"><span class="label">HOMO:</span> <span class="value">${result.molecular_orbitals.homo.toFixed(6)}</span></div>
    <div class="metric"><span class="label">LUMO:</span> <span class="value">${result.molecular_orbitals.lumo.toFixed(6)}</span></div>
    <p>Engine: ${result.engine} | Time: ${result.execution_time_ms.toFixed(2)} ms</p>
    </body></html>`;
}

function budgetHtml(result: BudgetResult): string {
  return `
    <!DOCTYPE html><html><head><title>A.B.S.O.L.U.T.E. Budget</title>
    <style>
      body{font-family:monospace;padding:20px;background:#1e1e1e;color:#d4d4d4}
      h1{color:#569cd6;font-size:18px}
      .metric{background:#2d2d2d;padding:8px 12px;margin:4px 0;border-left:3px solid #569cd6}
      .label{color:#9cdcfe}
      .value{color:#ce9178;font-weight:bold}
      .success{color:#4ec9b0}
    </style></head><body>
    <h1>Budget Optimization</h1>
    <div class="metric"><span class="label">Departments:</span> <span class="value">${result.departments_count}</span></div>
    <div class="metric"><span class="label">Efficiency Gain:</span> <span class="value success">${result.budget_efficiency_gain_pct.toFixed(2)}%</span></div>
    <div class="metric"><span class="label">Waste Reduction:</span> <span class="value success">${result.waste_reduction_pct.toFixed(2)}%</span></div>
    <div class="metric"><span class="label">Equity Index:</span> <span class="value">${result.equity_index.toFixed(2)}</span></div>
    </body></html>`;
}

function auditHtml(result: AuditResult): string {
  return `
    <!DOCTYPE html><html><head><title>A.B.S.O.L.U.T.E. Audit</title>
    <style>
      body{font-family:monospace;padding:20px;background:#1e1e1e;color:#d4d4d4}
      h1{color:#569cd6;font-size:18px}
      .metric{background:#2d2d2d;padding:8px 12px;margin:4px 0;border-left:3px solid #569cd6}
      .label{color:#9cdcfe}
      .value{color:#ce9178;font-weight:bold}
      .warning{color:#f44747;font-weight:bold}
    </style></head><body>
    <h1>Fraud Detection</h1>
    <div class="metric"><span class="label">Records Analyzed:</span> <span class="value">${result.records_analyzed}</span></div>
    <div class="metric"><span class="label">Flagged:</span> <span class="value warning">${result.flagged_count}</span></div>
    <div class="metric"><span class="label">Total Flagged Value:</span> <span class="value">$${result.total_flagged_value.toLocaleString()}</span></div>
    <div class="metric"><span class="label">Corruption Risk:</span> <span class="value">${result.corruption_risk_index.toFixed(2)}</span></div>
    </body></html>`;
}

function urbanPlanHtml(result: UrbanResult): string {
  return `
    <!DOCTYPE html><html><head><title>A.B.S.O.L.U.T.E. Urban Plan</title>
    <style>
      body{font-family:monospace;padding:20px;background:#1e1e1e;color:#d4d4d4}
      h1{color:#569cd6;font-size:18px}
      .metric{background:#2d2d2d;padding:8px 12px;margin:4px 0;border-left:3px solid #569cd6}
      .label{color:#9cdcfe}
      .value{color:#ce9178;font-weight:bold}
    </style></head><body>
    <h1>Urban Infrastructure Planning</h1>
    <div class="metric"><span class="label">Nodes Analyzed:</span> <span class="value">${result.nodes_analyzed}</span></div>
    <div class="metric"><span class="label">Overloaded:</span> <span class="value">${result.overloaded_nodes}</span></div>
    </body></html>`;
}

function emergencyHtml(result: EmergencyResult): string {
  const dispatch = result.dispatch_plan.slice(0, 10).map(d => `
    <tr><td>${d.incident_id}</td><td>${d.incident_type}</td><td>${d.assigned_unit}</td><td>${d.est_response_time_min.toFixed(1)} min</td><td>${d.priority}</td></tr>`).join('');
  return `
    <!DOCTYPE html><html><head><title>A.B.S.O.L.U.T.E. Emergency</title>
    <style>
      body{font-family:monospace;padding:20px;background:#1e1e1e;color:#d4d4d4}
      h1{color:#569cd6;font-size:18px}
      .metric{background:#2d2d2d;padding:8px 12px;margin:4px 0;border-left:3px solid #569cd6}
      .label{color:#9cdcfe}
      .value{color:#ce9178;font-weight:bold}
      table{width:100%;border-collapse:collapse;margin-top:10px}
      th,td{padding:4px 8px;text-align:left;border-bottom:1px solid #3c3c3c}
      th{color:#569cd6}
    </style></head><body>
    <h1>Emergency Dispatch Plan</h1>
    <div class="metric"><span class="label">Units:</span> <span class="value">${result.units_count}</span></div>
    <div class="metric"><span class="label">Incidents:</span> <span class="value">${result.incidents_count}</span></div>
    <div class="metric"><span class="label">Avg Response:</span> <span class="value">${result.avg_response_time_min.toFixed(1)} min</span></div>
    <h2>Dispatch Plan (showing ${Math.min(10, result.dispatch_plan.length)})</h2>
    <table><tr><th>Incident</th><th>Type</th><th>Unit</th><th>Response Time</th><th>Priority</th></tr>${dispatch}</table>
    </body></html>`;
}

function threatHtml(result: ThreatResult): string {
  return `
    <!DOCTYPE html><html><head><title>A.B.S.O.L.U.T.E. Threats</title>
    <style>
      body{font-family:monospace;padding:20px;background:#1e1e1e;color:#d4d4d4}
      h1{color:#569cd6;font-size:18px}
      .metric{background:#2d2d2d;padding:8px 12px;margin:4px 0;border-left:3px solid #569cd6}
      .label{color:#9cdcfe}
      .value{color:#ce9178;font-weight:bold}
      .danger{color:#f44747;font-weight:bold}
    </style></head><body>
    <h1>Threat Detection</h1>
    <div class="metric"><span class="label">Events Analyzed:</span> <span class="value">${result.events_analyzed}</span></div>
    <div class="metric"><span class="label">Threats Detected:</span> <span class="value danger">${result.threats_detected}</span></div>
    <div class="metric"><span class="label">Threat Level:</span> <span class="value">${result.threat_level}</span></div>
    <div class="metric"><span class="label">Detection Confidence:</span> <span class="value">${result.detection_confidence_pct.toFixed(2)}%</span></div>
    </body></html>`;
}

function energyGridHtml(result: EnergyGridResult): string {
  return `
    <!DOCTYPE html><html><head><title>A.B.S.O.L.U.T.E. Energy Grid</title>
    <style>
      body{font-family:monospace;padding:20px;background:#1e1e1e;color:#d4d4d4}
      h1{color:#569cd6;font-size:18px}
      .metric{background:#2d2d2d;padding:8px 12px;margin:4px 0;border-left:3px solid #569cd6}
      .label{color:#9cdcfe}
      .value{color:#ce9178;font-weight:bold}
      .success{color:#4ec9b0}
    </style></head><body>
    <h1>Energy Grid Optimization</h1>
    <div class="metric"><span class="label">Nodes Optimized:</span> <span class="value">${result.nodes_optimized}</span></div>
    <div class="metric"><span class="label">Load Balance:</span> <span class="value">${result.load_balance_score.toFixed(2)}%</span></div>
    <div class="metric"><span class="label">Renewable Integration:</span> <span class="value success">${result.renewable_integration_pct.toFixed(2)}%</span></div>
    <div class="metric"><span class="label">Cost Savings:</span> <span class="value">$${result.cost_savings_usd.toFixed(2)}</span></div>
    <div class="metric"><span class="label">Grid Stability:</span> <span class="value">${result.grid_stability_index.toFixed(2)}</span></div>
    </body></html>`;
}

function uitHtml(result: UITResult): string {
  return `
    <!DOCTYPE html><html><head><title>A.B.S.O.L.U.T.E. UIT</title>
    <style>
      body{font-family:monospace;padding:20px;background:#1e1e1e;color:#d4d4d4}
      h1{color:#569cd6;font-size:18px}
      .metric{background:#2d2d2d;padding:8px 12px;margin:4px 0;border-left:3px solid #569cd6}
      .label{color:#9cdcfe}
      .value{color:#ce9178;font-weight:bold}
      .success{color:#4ec9b0}
    </style></head><body>
    <h1>Universal Inverse Transducer</h1>
    <div class="metric"><span class="label">Input Channels:</span> <span class="value">${result.input_channels}</span></div>
    <div class="metric"><span class="label">Output Channels:</span> <span class="value">${result.output_channels}</span></div>
    <div class="metric"><span class="label">Efficiency:</span> <span class="value success">${(result.efficiency_score * 100).toFixed(2)}%</span></div>
    <div class="metric"><span class="label">Inverse Error:</span> <span class="value">${result.inverse_error.toExponential(2)}</span></div>
    </body></html>`;
}

// ─── Finance v3.0 HTML Helpers ───────────────────────────────────────────────

function bsmHtml(r: FinanceBSMResult, optType: string): string {
  const greeks = [
    ["Delta (Δ)", r.delta.toFixed(4)],
    ["Gamma (Γ)", r.gamma.toFixed(6)],
    ["Vega (ν)", r.vega.toFixed(4)],
    ["Theta (Θ)", r.theta.toFixed(4)],
    ["Rho (ρ)", r.rho.toFixed(4)],
  ].map(([k, v]) => `<div class="metric"><span class="label">${k}:</span> <span class="value">${v}</span></div>`).join("");
  return `<!DOCTYPE html><html><head><title>Black-Scholes</title><style>
    body{font-family:monospace;padding:20px;background:#1e1e1e;color:#d4d4d4}
    h1{color:#569cd6;font-size:18px}h2{color:#9cdcfe;font-size:14px;margin-top:16px}
    .metric{background:#2d2d2d;padding:8px 12px;margin:4px 0;border-left:3px solid #569cd6}
    .label{color:#9cdcfe}.value{color:#ce9178;font-weight:bold}.price{color:#4ec9b0;font-size:20px}
  </style></head><body>
    <h1>Black-Scholes Options — ${optType.toUpperCase()}</h1>
    <div class="metric"><span class="label">Option Price:</span> <span class="price">$${r.price.toFixed(4)}</span></div>
    <div class="metric"><span class="label">Moneyness:</span> <span class="value">${r.moneyness}</span></div>
    <h2>Greeks</h2>${greeks}
  </body></html>`;
}

function creditRiskHtml(r: FinanceCreditRiskResult, company: string): string {
  const ratingClass = r.credit_rating.startsWith("AAA") || r.credit_rating.startsWith("AA") ? "ok" : r.credit_rating.startsWith("B") ? "warn" : "error";
  return `<!DOCTYPE html><html><head><title>Credit Risk</title><style>
    body{font-family:monospace;padding:20px;background:#1e1e1e;color:#d4d4d4}
    h1{color:#569cd6;font-size:18px}
    .metric{background:#2d2d2d;padding:8px 12px;margin:4px 0;border-left:3px solid #569cd6}
    .label{color:#9cdcfe}.value{color:#ce9178;font-weight:bold}
    .ok{color:#4ec9b0}.warn{color:#ce9178}.error{color:#f44747}
  </style></head><body>
    <h1>Credit Risk — ${escHtml(company)}</h1>
    <div class="metric"><span class="label">Altman Z' Score:</span> <span class="value">${r.altman_z_score.toFixed(3)}</span></div>
    <div class="metric"><span class="label">PD:</span> <span class="value error">${r.probability_of_default_pct.toFixed(2)}%</span></div>
    <div class="metric"><span class="label">LGD:</span> <span class="value">${r.lgd_pct.toFixed(1)}%</span></div>
    <div class="metric"><span class="label">Expected Loss:</span> <span class="value error">$${r.expected_loss.toLocaleString()}</span></div>
    <div class="metric"><span class="label">Capital Requirement:</span> <span class="value">$${r.capital_requirement.toLocaleString()}</span></div>
    <div class="metric"><span class="label">Credit Rating:</span> <span class="value ${ratingClass}">${r.credit_rating}</span></div>
  </body></html>`;
}

function varHtml(r: FinanceVaRResult): string {
  const pv = r.portfolio_value;
  return `<!DOCTYPE html><html><head><title>VaR</title><style>
    body{font-family:monospace;padding:20px;background:#1e1e1e;color:#d4d4d4}
    h1{color:#569cd6;font-size:18px}h2{color:#9cdcfe;font-size:14px;margin-top:16px}
    .metric{background:#2d2d2d;padding:8px 12px;margin:4px 0;border-left:3px solid #f44747}
    .label{color:#9cdcfe}.value{color:#ce9178;font-weight:bold}.pct{color:#4ec9b0}
  </style></head><body>
    <h1>Monte Carlo VaR (Cornish-Fisher + Cholesky)</h1>
    <div class="metric"><span class="label">Portfolio Value:</span> <span class="value">$${pv.toLocaleString()}</span></div>
    <div class="metric"><span class="label">VaR 95% (1-day):</span> <span class="value">$${r.var_95.toFixed(2)}</span> <span class="pct">(${(r.var_95 / pv * 100).toFixed(2)}%)</span></div>
    <div class="metric"><span class="label">VaR 99% (1-day):</span> <span class="value">$${r.var_99.toFixed(2)}</span> <span class="pct">(${(r.var_99 / pv * 100).toFixed(2)}%)</span></div>
    <div class="metric"><span class="label">CVaR 95%:</span> <span class="value">$${r.cvar_95.toFixed(2)}</span></div>
    <div class="metric"><span class="label">CVaR 99%:</span> <span class="value">$${r.cvar_99.toFixed(2)}</span></div>
    ${r.stressed_var_99 !== undefined ? `<div class="metric"><span class="label">Stressed VaR 99%:</span> <span class="value error">$${r.stressed_var_99.toFixed(2)}</span></div>` : ""}
  </body></html>`;
}

// ─── Government v4.0 HTML Helpers ────────────────────────────────────────────

function debtHtml(r: GovernmentDebtResult): string {
  const riskClass = r.risk_level === "LOW" ? "ok" : r.risk_level === "MODERATE" ? "warn" : "error";
  return `<!DOCTYPE html><html><head><title>Sovereign Debt</title><style>
    body{font-family:monospace;padding:20px;background:#1e1e1e;color:#d4d4d4}
    h1{color:#569cd6;font-size:18px}
    .metric{background:#2d2d2d;padding:8px 12px;margin:4px 0;border-left:3px solid #569cd6}
    .label{color:#9cdcfe}.value{color:#ce9178;font-weight:bold}
    .ok{color:#4ec9b0}.warn{color:#ce9178}.error{color:#f44747}
  </style></head><body>
    <h1>Sovereign Debt Portfolio (IMF DSA)</h1>
    <div class="metric"><span class="label">Debt/GDP Ratio:</span> <span class="value">${r.debt_gdp_ratio_pct.toFixed(1)}%</span></div>
    <div class="metric"><span class="label">WAM:</span> <span class="value">${r.wam_years.toFixed(2)} years</span></div>
    <div class="metric"><span class="label">WAC:</span> <span class="value">${r.wac_pct.toFixed(3)}%</span></div>
    <div class="metric"><span class="label">Sustainability Score:</span> <span class="value">${r.sustainability_score.toFixed(1)}/100</span></div>
    <div class="metric"><span class="label">Refinancing Risk:</span> <span class="value">${(r.refinancing_risk * 100).toFixed(1)}%</span></div>
    <div class="metric"><span class="label">Risk Level:</span> <span class="value ${riskClass}">${r.risk_level}</span></div>
  </body></html>`;
}

// ─── Pharma v2.0 HTML Helper ──────────────────────────────────────────────────

function admetHtml(r: PharmaADMETResult): string {
  const riskColor = (v: string) => v === "HIGH" ? "error" : v === "MEDIUM" ? "warn" : "ok";
  return `<!DOCTYPE html><html><head><title>ADMET</title><style>
    body{font-family:monospace;padding:20px;background:#1e1e1e;color:#d4d4d4}
    h1{color:#569cd6;font-size:18px}h2{color:#9cdcfe;font-size:14px;margin-top:16px}
    .metric{background:#2d2d2d;padding:8px 12px;margin:4px 0;border-left:3px solid #569cd6}
    .label{color:#9cdcfe}.value{color:#ce9178;font-weight:bold}
    .ok{color:#4ec9b0}.warn{color:#ce9178}.error{color:#f44747}
    ul{margin:4px 0;padding-left:20px}li{font-size:12px}
  </style></head><body>
    <h1>ADMET Profile — ${escHtml(r.compound)}</h1>
    <h2>Absorption</h2>
    <div class="metric"><span class="label">Caco-2 Permeability:</span> <span class="value">${r.caco2_class}</span></div>
    <div class="metric"><span class="label">BCS Class:</span> <span class="value">${r.bcs_class}</span></div>
    <h2>Distribution</h2>
    <div class="metric"><span class="label">BBB:</span> <span class="value">${r.bbb_class}</span></div>
    <div class="metric"><span class="label">Plasma Binding:</span> <span class="value">${r.plasma_protein_binding_pct.toFixed(1)}%</span></div>
    <div class="metric"><span class="label">Vd:</span> <span class="value">${r.vd_l_kg.toFixed(2)} L/kg</span></div>
    <h2>Metabolism / Excretion</h2>
    <div class="metric"><span class="label">CYP3A4 Risk:</span> <span class="value ${riskColor(r.cyp3a4_risk)}">${r.cyp3a4_risk}</span></div>
    <div class="metric"><span class="label">Metabolic Stability:</span> <span class="value">${r.metabolic_stability}</span></div>
    <div class="metric"><span class="label">Half-life:</span> <span class="value">${r.estimated_half_life_h.toFixed(1)} h</span></div>
    <div class="metric"><span class="label">Excretion:</span> <span class="value">${r.excretion_route}</span></div>
    <h2>Toxicity</h2>
    <div class="metric"><span class="label">hERG Risk:</span> <span class="value ${riskColor(r.herg_risk)}">${r.herg_risk}</span></div>
    <div class="metric"><span class="label">Ames Mutagenicity:</span> <span class="value ${riskColor(r.ames_mutagenicity_risk)}">${r.ames_mutagenicity_risk}</span></div>
    <div class="metric"><span class="label">Hepatotoxicity:</span> <span class="value ${riskColor(r.hepatotoxicity_risk)}">${r.hepatotoxicity_risk}</span></div>
    ${r.improvement_suggestions.length > 0 ? `<h2>Improvement Suggestions</h2><ul>${r.improvement_suggestions.map((s) => `<li>${escHtml(s)}</li>`).join("")}</ul>` : ""}
  </body></html>`;
}

// ─── Defense v3.0 HTML Helpers ────────────────────────────────────────────────

function stanagHtml(r: DefenseSTANAGResult): string {
  return `<!DOCTYPE html><html><head><title>STANAG 4586</title><style>
    body{font-family:monospace;padding:20px;background:#1e1e1e;color:#d4d4d4}
    h1{color:#569cd6;font-size:18px}h2{color:#9cdcfe;font-size:14px;margin-top:16px}
    .metric{background:#2d2d2d;padding:8px 12px;margin:4px 0;border-left:3px solid #569cd6}
    .label{color:#9cdcfe}.value{color:#ce9178;font-weight:bold}
    .ok{color:#4ec9b0}.warn{color:#ce9178}.error{color:#f44747}
    ul{margin:4px 0;padding-left:20px}li{font-size:12px}
  </style></head><body>
    <h1>STANAG 4586 Ed.4 UCS Compliance</h1>
    <div class="metric"><span class="label">Interoperability Index:</span> <span class="value">${(r.interoperability_index * 100).toFixed(1)}%</span></div>
    <div class="metric"><span class="label">Systems Analyzed:</span> <span class="value">${r.systems_analyzed}</span></div>
    <div class="metric"><span class="label">NATO Certified:</span> <span class="value ok">${r.nato_certified_count}</span></div>
    <div class="metric"><span class="label">NATO Qualified:</span> <span class="value warn">${r.nato_qualified_count}</span></div>
    <div class="metric"><span class="label">Non-Compliant:</span> <span class="value error">${r.non_compliant_count}</span></div>
    ${r.recommendations.length > 0 ? `<h2>Recommendations</h2><ul>${r.recommendations.slice(0, 5).map((s) => `<li>${escHtml(s)}</li>`).join("")}</ul>` : ""}
  </body></html>`;
}

function ewHtml(r: DefenseEWResult): string {
  const effClass = r.ew_effectiveness === "HIGH" ? "ok" : r.ew_effectiveness === "MEDIUM" ? "warn" : "error";
  return `<!DOCTYPE html><html><head><title>EW Spectrum</title><style>
    body{font-family:monospace;padding:20px;background:#1e1e1e;color:#d4d4d4}
    h1{color:#569cd6;font-size:18px}
    .metric{background:#2d2d2d;padding:8px 12px;margin:4px 0;border-left:3px solid #569cd6}
    .label{color:#9cdcfe}.value{color:#ce9178;font-weight:bold}
    .ok{color:#4ec9b0}.warn{color:#ce9178}.error{color:#f44747}
  </style></head><body>
    <h1>EW Spectrum Analysis</h1>
    <div class="metric"><span class="label">Spectrum Congestion:</span> <span class="value">${r.spectrum_congestion_pct.toFixed(1)}%</span></div>
    <div class="metric"><span class="label">Hostile Emitters:</span> <span class="value error">${r.hostile_count}</span></div>
    <div class="metric"><span class="label">Avg Jamming Effectiveness:</span> <span class="value">${(r.avg_jamming_effectiveness * 100).toFixed(1)}%</span></div>
    <div class="metric"><span class="label">ELINT Value Score:</span> <span class="value">${r.elint_value_score.toFixed(3)}</span></div>
    <div class="metric"><span class="label">EW Effectiveness:</span> <span class="value ${effClass}">${r.ew_effectiveness}</span></div>
  </body></html>`;
}

// ─── Security Audit HTML Helper ───────────────────────────────────────────────

function secAuditHtml(r: SecurityAuditResult): string {
  const verdictClass = r.verdict === "SECURE" || r.verdict === "HARDENED" ? "ok" : r.verdict === "REVIEW_NEEDED" ? "warn" : "error";
  const agentRows = (r.agent_findings || []).map((a) =>
    `<tr><td>${escHtml(a.agent)}</td><td>${(a.score * 100).toFixed(1)}%</td><td>${escHtml(a.finding)}</td></tr>`
  ).join("");
  return `<!DOCTYPE html><html><head><title>Security Audit</title><style>
    body{font-family:monospace;padding:20px;background:#1e1e1e;color:#d4d4d4}
    h1{color:#569cd6;font-size:18px}h2{color:#9cdcfe;font-size:14px;margin-top:16px}
    .metric{background:#2d2d2d;padding:8px 12px;margin:4px 0;border-left:3px solid #569cd6}
    .label{color:#9cdcfe}.value{color:#ce9178;font-weight:bold}
    .ok{color:#4ec9b0}.warn{color:#ce9178}.error{color:#f44747}
    table{width:100%;border-collapse:collapse;margin-top:10px}
    th,td{padding:4px 8px;text-align:left;border-bottom:1px solid #3c3c3c;font-size:11px}
    th{color:#569cd6}
  </style></head><body>
    <h1>holomisha Security Audit — 7 Digital Specnaz Agents</h1>
    <div class="metric"><span class="label">Verdict:</span> <span class="value ${verdictClass}">${r.verdict}</span></div>
    <div class="metric"><span class="label">Aggregate Score:</span> <span class="value">${(r.aggregate_score * 100).toFixed(1)}%</span></div>
    <div class="metric"><span class="label">SHA-256 Proof:</span> <span class="value" style="font-size:10px">${r.sha256_proof}</span></div>
    <h2>Agent Findings</h2>
    <table><tr><th>Agent</th><th>Score</th><th>Finding</th></tr>${agentRows}</table>
  </body></html>`;
}

export function deactivate() {
  if (statusBarTimer) {
    clearInterval(statusBarTimer);
  }
}
