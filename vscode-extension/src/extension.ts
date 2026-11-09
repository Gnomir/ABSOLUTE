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

// Real shape of POST /api/v1/optimize (api/routes/optimize.py::OptimizeResponse).
// The "general" engine's result payload carries the raw amplitude/phase
// components; there is no ops_per_second/complexity on this endpoint (that
// data lives on /benchmark instead — see runBenchmark()).
interface OptimizeResult {
  status: string;
  engine: string;
  qubit_count: number;
  result: {
    type: string;
    quantum_engine: string;
    amplitude: number;
    probability: number;
    x_component?: number;
    y_component?: number;
  };
  computation_time: number;
  confidence: number;
}

// Real shape of GET /health (api/gateway.py::health_check()) — no
// uptime_seconds, no rust_available/wasm_available booleans (engine
// status is a single "initialized"/"not_initialized" string), and
// total_computations lives under kernel_stats, not top-level.
interface HealthResult {
  status: string;
  system: string;
  aqoe_version: string;
  version: string;
  engine: string; // "initialized" | "not_initialized"
  kernel: string; // "initialized" | "not_initialized"
  websocket_connections: number;
  timestamp: number;
  redis?: {
    status: string;
    mode?: string;
    fallback_enabled?: boolean;
    connected_clients?: number;
    used_memory?: string;
    total_keys?: number;
    error?: string;
  };
  kernel_stats?: {
    total_computations?: number;
    error?: string;
  };
}

// Real shape of GET /api/v1/benchmark (api/routes/benchmark.py::BenchmarkResponse) —
// GET, not POST, no request body, and per-engine stats live in metrics.engines
// (a Dict keyed by tier name), not a flat "benchmarks" array.
interface BenchmarkEngineMetric {
  status: string;
  engine?: string;
  iterations?: number;
  elapsed_s?: number;
  ops_per_sec?: number;
  peak_ops_per_sec?: number;
  avg_time_ms?: number;
  min_time_ms?: number;
  max_time_ms?: number;
  error?: string;
}

interface BenchmarkResult {
  status: string;
  metrics: {
    engines: Record<string, BenchmarkEngineMetric>;
    unitarity: unknown;
    best_ops_per_sec: number;
    best_peak_ops_per_sec: number;
    benchmark_elapsed_s: number;
    iterations_per_engine: number;
    run_id: string | number;
  };
  timestamp: number;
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
  region: string; // ClimateRegion enum value, e.g. "gulf_stream"
  spiral_deviation: number;
  phi_resonance: number;
  turbulence_intensity: number;
  anomaly_detected: boolean;
  vortex_center: { lat: number; lon: number } | null;
  vortex_radius_km: number | null;
  rotation_speed_ms: number | null;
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
    grid_level: number;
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
  quantum_engine: string;
  compounds_analyzed: number;
  results: PharmaPhysChemCompound[];
  computation_time_ms: number;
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
  records_audited: number;
  qubits_used: number;
  flagged_count: number;
  total_flagged_value: number;
  audit_confidence_pct: number;
  corruption_risk_index: number;
  computation_time_ms: number;
}

interface UrbanResult {
  status: string;
  quantum_engine: string;
  nodes_analyzed: number;
  qubits_used: number;
  urban_efficiency_score: number;
  overloaded_nodes: unknown[];
  accessibility_index: number;
  load_balance_score: number;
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


// Energy Grid Module types
// Real shape of POST /api/v1/energy/grid/optimize
// (api/routes/energy_grid.py::run_grid_optimization) — a plain dict, not a
// Pydantic response_model. n_nodes is a count, not a node list.
interface EnergyGridResult {
  pipeline_id: string;
  status: string;
  grid_topology: { total_nodes: number; nodes_analyzed: number; savings_pct: number };
  grid_health: {
    total_capacity_mw: number;
    total_load_mw: number;
    utilization_pct: number;
    avg_renewable_pct: number;
    avg_carbon_g_kwh: number;
    frequency_max_deviation_hz: number;
    critical_nodes_count: number;
  };
  amplitude_engine: string;
  holomisha_certainty: number;
  total_time_ms: number;
}

// UIT Module types
// Real shape of POST /api/v1/uit/synthesize (api/routes/uit.py::synthesize())
// — a plain dict, not a Pydantic response_model.
interface UITResult {
  synthesis_id: string;
  domain: string;
  target_type: string;
  target_value: number;
  status: string; // CONVERGED | MAX_ITER_REACHED
  synthesized_parameters: Record<string, number>;
  achieved_value: number;
  p_success: number;
  iterations: number;
  amplitude: number;
  engine: string;
  total_time_ms: number;
  brute_force_search_space: string;
}

// ─── Government v4.0 types ────────────────────────────────────────────────────

interface GovernmentTaxResult {
  status: string;
  tax_gap_pct: number;
  tax_gap_b: number;
  optimization_potential_b: number;
  high_risk_sectors: unknown[];
  computation_time_ms: number;
}

interface GovernmentComplianceResult {
  status: string;
  overall_compliance_score: number;
  certification_status: string;
  domain_scores: Record<string, number>;
  recommendations: string[];
  computation_time_ms: number;
}

interface GovernmentDebtResult {
  status: string;
  weighted_avg_maturity_years: number;
  weighted_avg_coupon_pct: number;
  debt_gdp_ratio_pct: number;
  sustainability_score: number;
  risk_level: string;
  refinancing_risk_score: number;
  computation_time_ms: number;
}

interface GovernmentRIAResult {
  status: string;
  benefit_cost_ratio: number;
  ria_score: number;
  net_benefit_b: number;
  implementation_risk: string;
  eu_ai_act_applies: boolean;
  ai_risk_classification: string;
  computation_time_ms: number;
}

interface GovernmentKPIResult {
  status: string;
  avg_egdi_index: number;
  avg_dea_efficiency: number;
  agencies_analyzed: number;
  egdi_gap_to_target: number;
  computation_time_ms: number;
}

interface GovernmentProcurementResult {
  status: string;
  tenders_analyzed: number;
  compliant_count: number;
  non_compliant_count: number;
  competition_index: number;
  risk_breakdown: Record<string, number>;
  avg_meat_score: number;
  computation_time_ms: number;
}

// ─── Pharma v2.0 types ────────────────────────────────────────────────────────

// Real shape of POST /api/v1/pharma/admet (api/routes/pharma.py::ADMETRequest/
// ADMETResponse) — takes a `compounds` array (even for a single compound)
// and returns one result item per compound in `results`.
interface PharmaADMETItem {
  id: string;
  caco2_class: string;
  estimated_bioavailability_pct: number;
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
  overall_drug_likeness: string;
  verdict: string;
  improvement_suggestions: string[];
}

interface PharmaADMETResult {
  status: string;
  quantum_engine: string;
  compounds_analyzed: number;
  qubits_used: number;
  results: PharmaADMETItem[];
  computation_time_ms: number;
}

// ─── Security Audit types ─────────────────────────────────────────────────────

// Real shape of POST /api/v1/security/audit
// (api/routes/security.py::SecurityAuditRequest/Response).
interface SecurityAuditResult {
  audit_id: string;
  agents_deployed: string[];
  overall_risk_score: number;
  holomisha_certainty: number;
  security_verdict: string;
  controls_validated: number;
  controls_total: number;
  audit_proof: string;
  findings_count: number;
  summary: Array<{
    agent: string; role: string; status: string;
    risk_score: number; certainty: number; findings_count: number;
  }>;
  elapsed_ms: number;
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
      "User-Agent": "absolute-vscode/4.0.0",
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
                // FastAPI's standard error shape is {"detail": "..."} — this
                // is what every 402 (out of free-tier credits) and 403
                // (qubit-limit exceeded, invalid license) response actually
                // looks like. Surface that message directly instead of the
                // raw truncated JSON body.
                let detail: string | undefined;
                try {
                  const parsed = JSON.parse(data);
                  detail = parsed?.detail || parsed?.error || parsed?.message;
                } catch {
                  // not JSON — fall through to raw body below
                }
                const errorMsg = detail
                  ? `HTTP ${res.statusCode}: ${detail}`
                  : `HTTP ${res.statusCode}: ${data.slice(0, 200)}`;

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

/**
 * Like apiRequest(), but for endpoints that stream a raw file body
 * (e.g. POST /pharma/export returns text/csv, not JSON) — returns the
 * response text as-is instead of JSON.parse-ing it.
 */
function apiRequestRaw(
  method: "GET" | "POST" | "PUT",
  path: string,
  body?: object
): Promise<string> {
  return new Promise((resolve, reject) => {
    const cfg = getConfig();
    const url = new URL(path, cfg.apiUrl);
    const isHttps = url.protocol === "https:";
    const lib = isHttps ? https : http;

    const payload = body ? JSON.stringify(body) : undefined;
    const headers: Record<string, string> = {
      "Content-Type": "application/json",
      "User-Agent": "absolute-vscode/4.0.0",
    };
    if (cfg.developerKey) {
      headers["Authorization"] = `Bearer ${cfg.developerKey}`;
    } else if (cfg.licenseKey) {
      headers["X-License-Key"] = cfg.licenseKey;
    }
    if (payload) {
      headers["Content-Length"] = Buffer.byteLength(payload).toString();
    }

    const req = lib.request(
      {
        hostname: url.hostname,
        port: url.port || (isHttps ? 443 : 80),
        path: url.pathname + url.search,
        method,
        headers,
        timeout: 15_000,
      },
      (res) => {
        let data = "";
        res.on("data", (chunk) => (data += chunk));
        res.on("end", () => {
          if (res.statusCode && res.statusCode >= 400) {
            let detail: string | undefined;
            try {
              const parsed = JSON.parse(data);
              detail = parsed?.detail || parsed?.error || parsed?.message;
            } catch {
              // not JSON — fall through to raw body below
            }
            reject(new Error(detail ? `HTTP ${res.statusCode}: ${detail}` : `HTTP ${res.statusCode}: ${data.slice(0, 200)}`));
          } else {
            resolve(data);
          }
        });
      }
    );
    req.on("error", reject);
    req.on("timeout", () => {
      req.destroy();
      reject(new Error("Request timed out (15s)"));
    });
    if (payload) {
      req.write(payload);
    }
    req.end();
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
        const result = await apiRequest<OptimizeResult>(
          "POST",
          "/api/v1/optimize",
          { engine: "general", qubit_count: qubits }
        );

        const r = result.result;
        const prob = (r.probability * 100).toFixed(4);
        const amp = r.amplitude.toExponential(4);
        const label = `P=${prob}% amp=${amp} [${r.quantum_engine}]`;

        if (cfg.inlineDecorationsEnabled) {
          setInlineDecoration(editor, selection, label);
          // Auto-clear after 8 seconds
          setTimeout(() => clearDecorations(editor), 8_000);
        }

        vscode.window
          .showInformationMessage(
            `⟨ψ| qubits=${qubits} → P=${prob}% amp=${amp} via ${r.quantum_engine} (${(result.computation_time * 1000).toFixed(3)}ms)`,
            "Copy"
          )
          .then((action) => {
            if (action === "Copy") {
              vscode.env.clipboard.writeText(
                `qubits=${qubits} probability=${r.probability} amplitude=${r.amplitude} engine=${r.quantum_engine}`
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
    // GET, no body: run_benchmark() takes no parameters — it always runs a
    // fixed 1,000-iteration full three-engine sweep server-side.
    const results = await apiRequest<BenchmarkResult>("GET", "/api/v1/benchmark");
    panel.webview.html = benchmarkHtml(results);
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
        const result = await apiRequest<ClimatePredictionResult>(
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
        panel.webview.html = climatePredictionHtml(result);
      } catch (err: unknown) {
        const msg = err instanceof Error ? err.message : String(err);
        vscode.window.showErrorMessage(`Climate prediction failed: ${msg}`);
      }
    }
  );
}

async function computeOceanTurbulence() {
  // Real endpoint (api/routes/climate.py::OceanTurbulenceRequest) keys off
  // a named ClimateRegion enum, not raw lat/lon coordinates.
  const region = await vscode.window.showQuickPick(
    ["gulf_stream", "el_nino", "arctic", "tropical_pacific", "mediterranean",
      "monsoon_asia", "sahara", "amazon", "siberian", "antarctic"],
    { title: "A.B.S.O.L.U.T.E.: Ocean Turbulence Analysis — Region" }
  );
  if (!region) {
    return;
  }
  const sensorInput = await vscode.window.showInputBox({
    title: "A.B.S.O.L.U.T.E.: Ocean Turbulence Analysis",
    prompt: "Sensor count (100-10,000,000)",
    value: "5000",
    validateInput: (v) => {
      const n = parseInt(v, 10);
      return isNaN(n) || n < 100 || n > 10_000_000 ? "Enter 100-10,000,000" : null;
    },
  });
  if (!sensorInput) {
    return;
  }
  const sensorCount = parseInt(sensorInput, 10);
  await vscode.window.withProgress(
    {
      location: vscode.ProgressLocation.Notification,
      title: `A.B.S.O.L.U.T.E.: Analyzing ocean turbulence for ${region}…`,
    },
    async () => {
      try {
        const result = await apiRequest<OceanTurbulenceResult>(
          "POST",
          "/api/v1/climate/ocean_turbulence",
          {
            region,
            sensor_count: sensorCount,
            analysis_depth_km: 1.0,
          }
        );
        const panel = vscode.window.createWebviewPanel(
          "absoluteOcean",
          "A.B.S.O.L.U.T.E. Ocean Turbulence Analysis",
          vscode.ViewColumn.Two,
          { enableScripts: false }
        );
        panel.webview.html = oceanTurbulenceHtml(result);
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
        const result = await apiRequest<UrbanHeatResult>(
          "POST",
          "/api/v1/climate/urban_heat",
          {
            city_name: city,
            city_area_km2: area,
            population,
            budget_usd: 5000000,
            existing_green_zones: 150,
          }
        );
        const panel = vscode.window.createWebviewPanel(
          "absoluteUrban",
          `A.B.S.O.L.U.T.E. Urban Heat — ${city}`,
          vscode.ViewColumn.Two,
          { enableScripts: false }
        );
        panel.webview.html = urbanHeatHtml(result);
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
    const result = await apiRequest<PharmaScreenResult>(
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
    panel.webview.html = pharmaScreenHtml(result);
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
    const result = await apiRequest<PharmaFoldResult>(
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
    panel.webview.html = proteinFoldHtml(result);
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
    const result = await apiRequest<PharmaVQEResult>(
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
    panel.webview.html = vqeHtml(result);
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

    const result = await apiRequest<PharmaPhysChemResult>(
      "POST",
      "/api/v1/pharma/physicochemistry",
      { compounds, ph_target: parseFloat(phTarget || "7.4") }
    );

    const r = result.results[0];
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
      
      <p style="margin-top:30px;color:#808080">Engine: ${result.quantum_engine} | Time: ${result.computation_time_ms.toFixed(2)} ms</p>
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
    // Real /pharma/export (api/routes/pharma.py::export_hits) streams a raw
    // CSV/TSV file body (StreamingResponse) — there is no JSON wrapper with
    // content/row_count/column_count/engine fields, so this uses the raw
    // text client instead of the JSON apiRequest().
    const content = await apiRequestRaw(
      "POST",
      "/api/v1/pharma/export",
      { hits, format, filename }
    );

    const lines = content.trimEnd().split("\n");
    const rowCount = Math.max(0, lines.length - 1); // minus header
    const columnCount = lines.length > 0 ? lines[0].split(format === "csv" ? "," : "\t").length : 0;
    const preview = lines.slice(0, 5).join("\n");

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
      <div class="metric"><span class="label">Format:</span> <span class="value">${format.toUpperCase()}</span></div>
      <div class="metric"><span class="label">Filename:</span> <span class="value">${escHtml(filename)}.${format}</span></div>
      <div class="metric"><span class="label">Rows:</span> <span class="value">${rowCount}</span></div>
      <div class="metric"><span class="label">Columns:</span> <span class="value">${columnCount}</span></div>
      <h2>Preview (first 5 rows)</h2>
      <pre>${escHtml(preview)}</pre>
      </body></html>`;

    const panel = vscode.window.createWebviewPanel(
      "absoluteExport",
      `Export v3.0 — ${filename}`,
      vscode.ViewColumn.Two,
      { enableScripts: false }
    );
    panel.webview.html = html;

    // Offer to save file
    const savePath = await vscode.window.showSaveDialog({
      filters: { [format.toUpperCase()]: [format] },
      saveLabel: "Save Export",
    });

    if (savePath) {
      const fs = require('fs');
      fs.writeFileSync(savePath.fsPath, content);
      vscode.window.showInformationMessage(`Exported ${rowCount} hits to ${savePath.fsPath}`);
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

// ─── Pharma-Chem Commands (api/routes/pharma_chem.py) ────────────────────────
// Lab-facing lookups: write a name/SMILES/gene, get a full profile back via
// live PubChem/AlphaFold/UniProt resolution + the shared VITAEngine.

async function computePharmaChemLookup() {
  const molecule = await vscode.window.showInputBox({
    title: "A.B.S.O.L.U.T.E.: Molecule Lookup (PubChem)",
    prompt: "Name, SMILES, formula, or PubChem CID",
    value: "Ibuprofen",
    placeHolder: "Ibuprofen | CC(C)CC1=CC=C(C=C1)C(C)C(=O)O | C13H18O2 | 3672",
    validateInput: (v) => (v.trim().length === 0 ? "Required" : null),
  });
  if (!molecule) return;
  try {
    const result = await apiRequest<{
      status: string; query: string;
      resolved: { name: string; formula: string; smiles: string; mw: number; cid: number | null; source: string };
      aqoe_computation: { amplitude: number; engine: string; qubits: number; ground_state_energy_hartree: number | null; homo_lumo_gap_ev: number | null };
      chemistry: { electronegativity: number | null; ionization_potential_ev: number | null; chemical_hardness_ev: number | null };
      pubchem_url: string | null;
      computation_ms: number;
    }>("POST", "/api/v1/pharma-chem/lookup", { molecule, run_admet: false });

    vscode.window.showInformationMessage(
      `${result.resolved.name} (${result.resolved.formula}, MW=${result.resolved.mw.toFixed(2)}) | EN=${result.chemistry.electronegativity?.toFixed(3) ?? "N/A"} | Engine=${result.aqoe_computation.engine} | ${result.computation_ms.toFixed(1)}ms`,
      ...(result.pubchem_url ? ["Open in PubChem"] : [])
    ).then((action) => {
      if (action === "Open in PubChem" && result.pubchem_url) {
        vscode.env.openExternal(vscode.Uri.parse(result.pubchem_url));
      }
    });
  } catch (err: unknown) {
    vscode.window.showErrorMessage(`Molecule lookup failed: ${err instanceof Error ? err.message : String(err)}`);
  }
}

async function computePharmaChemBatchLookup() {
  const namesInput = await vscode.window.showInputBox({
    title: "A.B.S.O.L.U.T.E.: Batch Molecule Lookup",
    prompt: "Comma-separated names or SMILES (max 200)",
    value: "Ibuprofen, Aspirin, Paracetamol",
    validateInput: (v) => (v.trim().length === 0 ? "Required" : null),
  });
  if (!namesInput) return;
  const molecules = namesInput.split(",").map((s) => s.trim()).filter(Boolean);
  try {
    const result = await apiRequest<{
      status: string; queried: number; found: number; not_found: number;
      top_drug_like: Array<{ query: string; cid: number; mw: number | null }>;
      computation_ms: number;
    }>("POST", "/api/v1/pharma-chem/batch-lookup", { molecules, top_n: 10 });

    const preview = result.top_drug_like.map((m) => `${m.query} (${m.mw?.toFixed(1) ?? "?"} Da)`).join(", ");
    vscode.window.showInformationMessage(
      `Found ${result.found}/${result.queried} | Top drug-like: ${preview || "none"} | ${result.computation_ms.toFixed(1)}ms`
    );
  } catch (err: unknown) {
    vscode.window.showErrorMessage(`Batch lookup failed: ${err instanceof Error ? err.message : String(err)}`);
  }
}

async function computePharmaChemProtein() {
  const protein = await vscode.window.showInputBox({
    title: "A.B.S.O.L.U.T.E.: Protein Lookup (AlphaFold / UniProt)",
    prompt: "Name, gene, or UniProt ID",
    value: "insulin",
    placeHolder: "insulin | BRCA1 | P01308",
    validateInput: (v) => (v.trim().length === 0 ? "Required" : null),
  });
  if (!protein) return;
  try {
    const result = await apiRequest<{
      status: string; query: string;
      protein: { protein_name: string; uniprot_id: string | null; sequence_length: number; plddt_score: number | null };
      sequence_preview: string;
      function: string | null;
      go_terms: string[];
      uniprot_url: string | null;
      computation_ms: number;
    }>("POST", "/api/v1/pharma-chem/protein", { protein });

    const panel = vscode.window.createWebviewPanel(
      "absoluteProteinLookup", `Protein — ${result.protein.protein_name || protein}`,
      vscode.ViewColumn.Two, { enableScripts: false }
    );
    panel.webview.html = `<!DOCTYPE html><html><head><title>Protein Lookup</title><style>
      body{font-family:monospace;padding:20px;background:#1e1e1e;color:#d4d4d4}
      h1{color:#569cd6;font-size:18px}
      .metric{background:#2d2d2d;padding:8px 12px;margin:4px 0;border-left:3px solid #569cd6}
      .label{color:#9cdcfe}.value{color:#ce9178;font-weight:bold}
      pre{background:#2d2d2d;padding:12px;overflow-x:auto;white-space:pre-wrap;word-break:break-all}
    </style></head><body>
      <h1>${escHtml(result.protein.protein_name || protein)}</h1>
      <div class="metric"><span class="label">UniProt ID:</span> <span class="value">${result.protein.uniprot_id ?? "N/A"}</span></div>
      <div class="metric"><span class="label">Sequence Length:</span> <span class="value">${result.protein.sequence_length} aa</span></div>
      <div class="metric"><span class="label">AlphaFold pLDDT:</span> <span class="value">${result.protein.plddt_score?.toFixed(1) ?? "N/A"}</span></div>
      <div class="metric"><span class="label">Function:</span> <span class="value">${escHtml(result.function ?? "N/A")}</span></div>
      <h2 style="color:#9cdcfe;font-size:14px">Sequence Preview</h2>
      <pre>${escHtml(result.sequence_preview)}</pre>
      <p style="margin-top:20px;color:#808080">${result.computation_ms.toFixed(1)}ms</p>
    </body></html>`;
  } catch (err: unknown) {
    vscode.window.showErrorMessage(`Protein lookup failed: ${err instanceof Error ? err.message : String(err)}`);
  }
}

// ─── Pharma Discovery / Cascade / Chemistry / Toxicity Commands ──────────────

async function computePharmaDiscoveryScreen() {
  const target = await vscode.window.showInputBox({
    title: "A.B.S.O.L.U.T.E.: Drug Discovery Pipeline",
    prompt: "Drug target (e.g. EGFR, BCL-2, SARS-CoV-2 main protease)",
    value: "EGFR",
    validateInput: (v) => (v.trim().length < 2 ? "Enter a target name" : null),
  });
  if (!target) return;
  const nCompounds = await vscode.window.showInputBox({
    title: "Synthetic Demo Library Size",
    prompt: "Ignored if you later enable real-library mode via the web portal",
    value: "1000000",
    validateInput: (v) => { const n = parseInt(v); return n >= 100 ? null : "Enter >= 100"; },
  });
  if (!nCompounds) return;
  await vscode.window.withProgress(
    { location: vscode.ProgressLocation.Notification, title: `A.B.S.O.L.U.T.E.: Running discovery pipeline for ${target}…` },
    async () => {
      try {
        const result = await apiRequest<{
          pipeline_id: string; status: string; data_source: string;
          n_screened: number; n_evaluated: number; savings_pct: number;
          best_compound: { binding_affinity_kcal_mol: number; qed_score?: number };
          holomisha_certainty: number; total_time_ms: number;
          breakthrough_note: string;
        }>("POST", "/api/v1/pharma/discovery/screen", {
          target, n_compounds: parseInt(nCompounds), qubits: 1023,
          certify: false, system_id: "vscode-discovery", top_k: 10,
        });
        const panel = vscode.window.createWebviewPanel(
          "absoluteDiscovery", `Drug Discovery — ${target}`, vscode.ViewColumn.Two, { enableScripts: false }
        );
        panel.webview.html = `<!DOCTYPE html><html><head><title>Drug Discovery</title><style>
          body{font-family:monospace;padding:20px;background:#1e1e1e;color:#d4d4d4}
          h1{color:#569cd6;font-size:18px}
          .metric{background:#2d2d2d;padding:8px 12px;margin:4px 0;border-left:3px solid #569cd6}
          .label{color:#9cdcfe}.value{color:#ce9178;font-weight:bold}.success{color:#4ec9b0}
          p{font-size:12px;color:#808080;margin-top:20px}
        </style></head><body>
          <h1>Drug Discovery Pipeline — ${escHtml(target)}</h1>
          <div class="metric"><span class="label">Status:</span> <span class="value">${result.status}</span></div>
          <div class="metric"><span class="label">Data Source:</span> <span class="value">${result.data_source}</span></div>
          <div class="metric"><span class="label">Screened / Evaluated:</span> <span class="value">${result.n_screened.toLocaleString()} / ${result.n_evaluated.toLocaleString()} (${result.savings_pct.toFixed(2)}% savings)</span></div>
          <div class="metric"><span class="label">Best Binding Affinity:</span> <span class="value success">${result.best_compound.binding_affinity_kcal_mol.toFixed(2)} kcal/mol</span></div>
          <div class="metric"><span class="label">holomisha Certainty:</span> <span class="value">${(result.holomisha_certainty * 100).toFixed(2)}%</span></div>
          <div class="metric"><span class="label">Total Time:</span> <span class="value">${result.total_time_ms.toFixed(1)} ms</span></div>
          <p>${escHtml(result.breakthrough_note)}</p>
        </body></html>`;
      } catch (err: unknown) {
        vscode.window.showErrorMessage(`Discovery pipeline failed: ${err instanceof Error ? err.message : String(err)}`);
      }
    }
  );
}

async function computePharmaCascadeScreen() {
  const target = await vscode.window.showInputBox({
    title: "A.B.S.O.L.U.T.E.: Multi-Stage Cascade Screening",
    prompt: "Target protein",
    value: "ACE2",
    validateInput: (v) => (v.trim().length === 0 ? "Required" : null),
  });
  if (!target) return;
  const nCompounds = await vscode.window.showInputBox({
    title: "Compound Library Size",
    value: "10000",
    validateInput: (v) => { const n = parseInt(v); return n >= 100 && n <= 1_000_000 ? null : "Enter 100-1,000,000"; },
  });
  if (!nCompounds) return;
  try {
    const result = await apiRequest<{
      cascade_id: string; target: string; total_input: number; precognition_sample: number;
      cascade_efficiency: { final_candidates: number; final_pct_of_library: number; reduction_factor: string };
      processing_ms: number;
    }>("POST", "/api/v1/pharma/cascade-screen", {
      n_compounds: parseInt(nCompounds), qubits: 1000, target, top_k_final: 20, certify: false,
    });
    vscode.window.showInformationMessage(
      `Cascade ${result.cascade_id}: ${result.total_input.toLocaleString()} → ${result.precognition_sample.toLocaleString()} (Precognition) → ${result.cascade_efficiency.final_candidates} final (${result.cascade_efficiency.reduction_factor} reduction) | ${result.processing_ms.toFixed(1)}ms`
    );
  } catch (err: unknown) {
    vscode.window.showErrorMessage(`Cascade screening failed: ${err instanceof Error ? err.message : String(err)}`);
  }
}

async function computeChemistry() {
  const operation = await vscode.window.showQuickPick(
    ["vqe_compute", "bond_analysis", "reaction_kinetics", "protein_folding",
      "reaction_enthalpy", "electronegativity", "ionization_potential"],
    { title: "A.B.S.O.L.U.T.E.: Unified Chemistry Engine — Operation" }
  );
  if (!operation) return;

  const body: Record<string, unknown> = { operation };
  if (["vqe_compute", "bond_analysis", "electronegativity", "ionization_potential"].includes(operation)) {
    const molecule = await vscode.window.showInputBox({ title: "Molecule Formula", value: "H2O", validateInput: (v) => v.trim().length === 0 ? "Required" : null });
    if (!molecule) return;
    body.molecule = molecule;
  } else if (operation === "reaction_kinetics") {
    const reaction = await vscode.window.showInputBox({ title: "Reaction (e.g. CH4+O2)", value: "CH4+O2", validateInput: (v) => v.trim().length === 0 ? "Required" : null });
    if (!reaction) return;
    body.reaction = reaction;
  } else if (operation === "protein_folding") {
    const sequence = await vscode.window.showInputBox({ title: "Amino Acid Sequence", value: "MKTAYIAKQRQ", validateInput: (v) => v.trim().length === 0 ? "Required" : null });
    if (!sequence) return;
    body.sequence = sequence;
  } else if (operation === "reaction_enthalpy") {
    const reactants = await vscode.window.showInputBox({ title: "Reactants (comma-separated formulas)", value: "CH4,O2" });
    const products = await vscode.window.showInputBox({ title: "Products (comma-separated formulas)", value: "CO2,H2O" });
    if (!reactants || !products) return;
    body.reactants = reactants.split(",").map((s) => s.trim());
    body.products = products.split(",").map((s) => s.trim());
  }

  try {
    const result = await apiRequest<{
      status: string; operation: string; result: Record<string, unknown>;
      computation_time: number; quantum_engine: string | null; qubits_used: number | null;
    }>("POST", "/api/v1/chemistry", body);

    const panel = vscode.window.createWebviewPanel(
      "absoluteChemistry", `Chemistry — ${operation}`, vscode.ViewColumn.Two, { enableScripts: false }
    );
    const rows = Object.entries(result.result)
      .filter(([, v]) => typeof v === "number" || typeof v === "string" || typeof v === "boolean")
      .map(([k, v]) => `<div class="metric"><span class="label">${escHtml(k)}:</span> <span class="value">${escHtml(String(v))}</span></div>`)
      .join("");
    panel.webview.html = `<!DOCTYPE html><html><head><title>Chemistry</title><style>
      body{font-family:monospace;padding:20px;background:#1e1e1e;color:#d4d4d4}
      h1{color:#569cd6;font-size:18px}
      .metric{background:#2d2d2d;padding:8px 12px;margin:4px 0;border-left:3px solid #569cd6}
      .label{color:#9cdcfe}.value{color:#ce9178;font-weight:bold}
    </style></head><body>
      <h1>Chemistry — ${escHtml(operation)}</h1>
      ${rows}
      <div class="metric"><span class="label">Engine:</span> <span class="value">${result.quantum_engine ?? "N/A"} | Qubits: ${result.qubits_used ?? "N/A"} | ${result.computation_time.toFixed(2)}ms</span></div>
    </body></html>`;
  } catch (err: unknown) {
    vscode.window.showErrorMessage(`Chemistry computation failed: ${err instanceof Error ? err.message : String(err)}`);
  }
}

async function computePharmaToxicityPredict() {
  const smiles = await vscode.window.showInputBox({
    title: "A.B.S.O.L.U.T.E.: Toxicity Prediction (Tox21, AQUA transformer)",
    prompt: "SMILES string",
    value: "CC(=O)OC1=CC=CC=C1C(=O)O",
    placeHolder: "Aspirin: CC(=O)OC1=CC=CC=C1C(=O)O",
    validateInput: (v) => (v.trim().length === 0 ? "Required" : null),
  });
  if (!smiles) return;
  try {
    const result = await apiRequest<{
      status: string; smiles: string;
      predictions: Record<string, number>;
      model_info: { checkpoint?: string; roc_auc?: number };
      computation_time_ms: number;
    }>("POST", "/api/v1/pharma/toxicity-predict", { smiles });

    const panel = vscode.window.createWebviewPanel(
      "absoluteToxicity", "Toxicity Prediction (Tox21)", vscode.ViewColumn.Two, { enableScripts: false }
    );
    const rows = Object.entries(result.predictions)
      .sort(([, a], [, b]) => b - a)
      .map(([task, prob]) => {
        const cls = prob >= 0.5 ? "error" : prob >= 0.3 ? "warn" : "ok";
        return `<div class="metric"><span class="label">${escHtml(task)}:</span> <span class="value ${cls}">${(prob * 100).toFixed(1)}%</span></div>`;
      }).join("");
    panel.webview.html = `<!DOCTYPE html><html><head><title>Toxicity</title><style>
      body{font-family:monospace;padding:20px;background:#1e1e1e;color:#d4d4d4}
      h1{color:#569cd6;font-size:18px}
      .metric{background:#2d2d2d;padding:8px 12px;margin:4px 0;border-left:3px solid #569cd6}
      .label{color:#9cdcfe}.value{font-weight:bold}
      .ok{color:#4ec9b0}.warn{color:#ce9178}.error{color:#f44747}
    </style></head><body>
      <h1>Tox21 Toxicity Prediction</h1>
      <div class="metric"><span class="label">SMILES:</span> <span class="value">${escHtml(result.smiles)}</span></div>
      ${rows}
      <p style="margin-top:20px;color:#808080">${result.computation_time_ms.toFixed(1)}ms</p>
    </body></html>`;
  } catch (err: unknown) {
    vscode.window.showErrorMessage(`Toxicity prediction failed: ${err instanceof Error ? err.message : String(err)}`);
  }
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
    const result = await apiRequest<BudgetResult>(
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
    panel.webview.html = budgetHtml(result);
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
    ["low", "balanced", "high"],
    { title: "Detection Sensitivity" }
  );
  if (!sensitivity) return;
  try {
    const result = await apiRequest<AuditResult>(
      "POST",
      "/api/v1/government/audit",
      {
        records: Array(parseInt(recordCount)).fill({
          contract_id: "proc_1",
          supplier: "Supplier Co.",
          amount: 100000,
          department: "Ministry",
          category: "Construction",
          num_bidders: 3,
          days_to_award: 30,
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
    panel.webview.html = auditHtml(result);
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
    const result = await apiRequest<UrbanResult>(
      "POST",
      "/api/v1/government/urban",
      {
        nodes: Array.from({ length: parseInt(nodeCount) }, (_, i) => ({
          node_id: `node_${i + 1}`,
          node_type: "transport",
          lat: 50.45 + (Math.random() - 0.5) * 0.3,
          lon: 30.52 + (Math.random() - 0.5) * 0.3,
          capacity: 1000,
          current_load_pct: 80.0,
        })),
        population: 1000000,
        optimization_goals: ["accessibility", "load_balance", "maintenance"],
        budget_available_m: 500,
      }
    );
    const panel = vscode.window.createWebviewPanel(
      "absoluteUrbanPlan",
      "A.B.S.O.L.U.T.E. Urban Planning",
      vscode.ViewColumn.Two,
      { enableScripts: false }
    );
    panel.webview.html = urbanPlanHtml(result);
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
    const result = await apiRequest<EmergencyResult>(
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
    panel.webview.html = emergencyHtml(result);
  } catch (err: unknown) {
    const msg = err instanceof Error ? err.message : String(err);
    vscode.window.showErrorMessage(`Emergency dispatch failed: ${msg}`);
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
  const targetRenewable = await vscode.window.showInputBox({
    title: "A.B.S.O.L.U.T.E.: Energy Grid Optimization",
    prompt: "Target renewable integration (%)",
    value: "60",
    validateInput: (v) => { const n = parseFloat(v); return n >= 0 && n <= 100 ? null : "Enter 0-100"; },
  });
  if (!targetRenewable) return;
  try {
    const result = await apiRequest<EnergyGridResult>(
      "POST",
      "/api/v1/energy/grid/optimize",
      {
        n_nodes: parseInt(nodeCount),
        qubits: 1023,
        certify: false,
        system_id: "vscode-energy-grid",
        target_renewable_pct: parseFloat(targetRenewable),
      }
    );
    const panel = vscode.window.createWebviewPanel(
      "absoluteEnergy",
      "A.B.S.O.L.U.T.E. Energy Grid Optimization",
      vscode.ViewColumn.Two,
      { enableScripts: false }
    );
    panel.webview.html = energyGridHtml(result);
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
  // Real endpoint (api/routes/uit.py::UITRequest) is a Universal Inverse
  // Transducer: given a target property value, it synthesizes the
  // parameter recipe (e.g. molecular descriptors) that achieves it —
  // not a generic "channel count" signal-processing op.
  const domain = await vscode.window.showQuickPick(
    ["pharma", "materials", "chemical", "defense", "energy"],
    { title: "A.B.S.O.L.U.T.E.: UIT Synthesis — Domain" }
  );
  if (!domain) return;
  const targetTypesByDomain: Record<string, string[]> = {
    pharma: ["binding_affinity_kcal_mol", "solubility_mg_l", "oral_bioavailability"],
    materials: ["tensile_strength_mpa", "hardness_hv", "thermal_conductivity_w_mk"],
    chemical: ["reaction_yield_pct", "selectivity_pct", "space_time_yield_g_l_h"],
    defense: ["rcs_reduction_db", "thermal_reduction_pct", "acoustic_reduction_db"],
    energy: ["energy_density_wh_kg", "power_density_w_kg", "cycle_life"],
  };
  const targetType = await vscode.window.showQuickPick(targetTypesByDomain[domain], { title: "Target Property" });
  if (!targetType) return;
  const targetValue = await vscode.window.showInputBox({
    title: "Target Value", value: "-10.5",
    validateInput: (v) => (isNaN(parseFloat(v)) ? "Number required" : null),
  });
  if (!targetValue) return;
  try {
    const result = await apiRequest<UITResult>(
      "POST",
      "/api/v1/uit/synthesize",
      {
        domain, target_type: targetType, target_value: parseFloat(targetValue),
        qubits: 512, max_iterations: 300, convergence_tolerance: 1e-3,
        certify: false, system_id: "vscode-uit",
      }
    );
    const panel = vscode.window.createWebviewPanel(
      "absoluteUIT",
      "A.B.S.O.L.U.T.E. UIT Synthesis",
      vscode.ViewColumn.Two,
      { enableScripts: false }
    );
    panel.webview.html = uitHtml(result);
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

// ─── Government v4.0 Commands ─────────────────────────────────────────────────

async function computeGovTaxGap() {
  const sectors = await vscode.window.showInputBox({ title: "Number of Tax Sectors", value: "10", validateInput: (v) => { const n = parseInt(v); return n >= 2 ? null : "Enter >= 2"; } });
  if (!sectors) return;
  const taxSystem = await vscode.window.showQuickPick(["vat", "income", "corporate", "mixed", "wealth"], { title: "Tax System" });
  if (!taxSystem) return;
  try {
    const result = await apiRequest<GovernmentTaxResult>("POST", "/api/v1/government/tax", {
      sectors: Array(parseInt(sectors)).fill({
        sector_name: "sector_1", expected_tax_rate_pct: 25.0, actual_collection_rate_pct: 80.0,
        num_taxpayers: 10000, avg_income_usd: 50000,
      }),
      tax_system: taxSystem,
      total_gdp_b: 200,
    });
    const r = result;
    vscode.window.showInformationMessage(
      `Tax Gap: ${r.tax_gap_pct.toFixed(1)}% ($${r.tax_gap_b.toFixed(2)}B) | Recovery Potential: $${r.optimization_potential_b.toFixed(2)}B | High-Risk Sectors: ${r.high_risk_sectors.length}`
    );
  } catch (err: unknown) {
    vscode.window.showErrorMessage(`Tax Gap failed: ${err instanceof Error ? err.message : String(err)}`);
  }
}

async function computeGovCompliance() {
  const agencyName = await vscode.window.showInputBox({ title: "Agency Name", value: "Ministry of Finance", validateInput: (v) => v.trim().length === 0 ? "Required" : null });
  if (!agencyName) return;
  const jurisdiction = await vscode.window.showQuickPick(["EU", "USA", "NATO", "Ukraine", "Global"], { title: "Jurisdiction" });
  if (!jurisdiction) return;
  try {
    const result = await apiRequest<GovernmentComplianceResult>("POST", "/api/v1/government/compliance", {
      agency_name: agencyName,
      jurisdiction,
      agency_type: "ministry",
      checks: [
        { domain: "gdpr", has_policy: true, last_audit_days_ago: 90, audit_score_0_100: 80, incidents_last_year: 1, staff_trained_pct: 85 },
        { domain: "aml", has_policy: true, last_audit_days_ago: 180, audit_score_0_100: 70, incidents_last_year: 0, staff_trained_pct: 90 },
      ],
    });
    const r = result;
    vscode.window.showInformationMessage(
      `Compliance: ${r.overall_compliance_score.toFixed(1)}% (${r.certification_status})`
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
    const result = await apiRequest<GovernmentDebtResult>("POST", "/api/v1/government/debt", {
      bonds: Array.from({ length: n }, (_, i) => ({
        bond_id: `bond_${i + 1}`, face_value_m: 1000, maturity_years: 5, coupon_rate_pct: 5.0,
        currency: "USD", holder_type: "domestic",
      })),
      gdp_b: parseFloat(gdp),
    });
    const r = result;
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
    const result = await apiRequest<GovernmentRIAResult>("POST", "/api/v1/government/ria", {
      regulation_title: title,
      regulation_type: regType,
      impacts: [
        { sector: "tech", affected_entities: 5000, compliance_cost_m: 100, benefit_estimate_m: 250 },
        { sector: "finance", affected_entities: 1000, compliance_cost_m: 50, benefit_estimate_m: 120 },
      ],
      timeline_years: 3,
      discount_rate_pct: 5.0,
      ai_systems_affected: regType === "digital" || regType === "security",
    });
    const r = result;
    vscode.window.showInformationMessage(
      `RIA: BCR=${r.benefit_cost_ratio.toFixed(2)} Score=${r.ria_score.toFixed(1)} Risk=${r.implementation_risk}${r.eu_ai_act_applies ? " | EU AI Act applies!" : ""}`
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
    const result = await apiRequest<GovernmentKPIResult>("POST", "/api/v1/government/kpi", {
      agencies: Array(n).fill({
        agency_name: "Ministry", cofog_code: "01", budget_allocated_m: 500, budget_spent_m: 460,
        staff_count: 200, services_digital_pct: 70, open_data_score_0_100: 75, avg_processing_days: 5,
        services_count: 30, citizen_satisfaction_0_100: 72,
      }),
      country: country.toUpperCase(),
    });
    const r = result;
    vscode.window.showInformationMessage(
      `Avg EGDI Index=${r.avg_egdi_index.toFixed(3)} (gap to target: ${r.egdi_gap_to_target.toFixed(3)}) | Avg DEA Efficiency=${(r.avg_dea_efficiency * 100).toFixed(1)}% | Agencies: ${r.agencies_analyzed}`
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
    const result = await apiRequest<GovernmentProcurementResult>("POST", "/api/v1/government/procurement", {
      tenders: Array.from({ length: n }, (_, i) => ({
        tender_id: `tender_${i + 1}`, contract_value_eur: 500000, contract_type: contractType,
        authority_type: "central", num_tenderers: 4, award_duration_days: 30, standstill_days: 10,
        sole_source: false, ojeu_published: true, price_score: 60, quality_score: 70,
      })),
      authority_name: "National Procurement Agency",
      meat_weights: { price_pct: 40, quality_pct: 25, technical_pct: 20, environmental_pct: 10, social_pct: 5, lifecycle_pct: 0 },
    });
    const r = result;
    vscode.window.showInformationMessage(
      `Procurement: ${r.compliant_count}/${r.tenders_analyzed} compliant | Critical: ${r.risk_breakdown["CRITICAL"] ?? 0} | MEAT avg: ${r.avg_meat_score.toFixed(2)}`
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
    const result = await apiRequest<PharmaADMETResult>("POST", "/api/v1/pharma/admet", {
      compounds: [{
        id: compound, molecular_weight: parseFloat(mw), logp: parseFloat(logp),
        hbd: 1, hba: 2, rotatable_bonds: 3,
      }],
    });
    const r = result.results[0];
    const panel = vscode.window.createWebviewPanel("absoluteADMET", `A.B.S.O.L.U.T.E. ADMET — ${compound}`, vscode.ViewColumn.Two, { enableScripts: false });
    panel.webview.html = admetHtml(r, compound);
  } catch (err: unknown) {
    vscode.window.showErrorMessage(`ADMET failed: ${err instanceof Error ? err.message : String(err)}`);
  }
}

// ─── Security Audit Command ───────────────────────────────────────────────────

async function computeSecurityAudit() {
  const auditDepth = await vscode.window.showQuickPick(
    ["quick", "standard", "full"],
    { title: "A.B.S.O.L.U.T.E.: Security Audit — Depth" }
  );
  if (!auditDepth) return;
  await vscode.window.withProgress({ location: vscode.ProgressLocation.Notification, title: "A.B.S.O.L.U.T.E.: Running holomisha Security Audit…" }, async () => {
    try {
      const result = await apiRequest<SecurityAuditResult>("POST", "/api/v1/security/audit", {
        audit_depth: auditDepth, include_route_scan: true,
      });
      const r = result;
      const panel = vscode.window.createWebviewPanel("absoluteSecAudit", `A.B.S.O.L.U.T.E. Security Audit — ${auditDepth}`, vscode.ViewColumn.Two, { enableScripts: false });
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
    // Real endpoint (api/routes/credits.py::credits_balance) is JWT-only
    // (Depends(get_current_user)) — it does NOT accept X-License-Key or a
    // developer API key, unlike every other endpoint this extension calls.
    // There's no login flow in this extension, so this command only works
    // if a valid session cookie/Bearer JWT happens to be present.
    const result = await apiRequest<{
      balance: number; estimated_calls_remaining: number; low_balance_warning: boolean;
    }>("GET", "/api/v1/billing/credits/balance");
    const warn = result.low_balance_warning ? " ⚠ LOW BALANCE" : "";
    vscode.window.showInformationMessage(
      `Quantum Credits: ${result.balance.toLocaleString()} QC remaining${warn}`
    );
  } catch (err: unknown) {
    vscode.window.showErrorMessage(`Credits check failed (requires a logged-in JWT session, not a license/developer key): ${err instanceof Error ? err.message : String(err)}`);
  }
}

// ─── EU AI Act Compliance Commands (api/routes/compliance.py) ────────────────

// Remembers the last assessment so "Certify" can chain off "Assess" without
// re-prompting — mirrors POST /assess -> POST /certify's real two-step flow.
let lastComplianceAssessment: { system_id: string; assessment_id: string } | undefined;

async function computeComplianceAssess() {
  const systemId = await vscode.window.showInputBox({
    title: "A.B.S.O.L.U.T.E.: EU AI Act Article 9 Assessment",
    prompt: "System ID",
    value: "vscode-test-system",
    validateInput: (v) => (v.trim().length === 0 ? "Required" : null),
  });
  if (!systemId) return;
  const domain = await vscode.window.showQuickPick(
    ["defense", "pharma", "government", "chemistry", "neural_architecture_search", "generic"],
    { title: "AI System Domain" }
  );
  if (!domain) return;
  const qubitsInput = await vscode.window.showInputBox({
    title: "Qubits (mathematical dimensionality, 1 - 5B)",
    value: "1023",
    validateInput: (v) => { const n = parseInt(v); return n >= 1 && n <= 5_000_000_000 ? null : "Enter 1-5,000,000,000"; },
  });
  if (!qubitsInput) return;
  try {
    const result = await apiRequest<{
      assessment_id: string; system_id: string; domain: string; risk_level: string;
      overall_score: number; compliant: boolean; checks_passed: number; checks_total: number;
    }>("POST", "/api/v1/compliance/article9/assess", {
      system_id: systemId, domain, qubits: parseInt(qubitsInput),
      has_logging: true, has_human_oversight: true, energy_kwh: 0.0001,
    });
    lastComplianceAssessment = { system_id: result.system_id, assessment_id: result.assessment_id };
    const badge = result.compliant ? "✓ COMPLIANT" : "✗ NON-COMPLIANT";
    vscode.window.showInformationMessage(
      `${badge} | Risk: ${result.risk_level} | Score: ${(result.overall_score * 100).toFixed(1)}% | Checks: ${result.checks_passed}/${result.checks_total} | assessment_id=${result.assessment_id}`,
      ...(result.compliant ? ["Issue Certificate"] : [])
    ).then((action) => {
      if (action === "Issue Certificate") computeComplianceCertify();
    });
  } catch (err: unknown) {
    vscode.window.showErrorMessage(`Article 9 assessment failed: ${err instanceof Error ? err.message : String(err)}`);
  }
}

async function computeComplianceCertify() {
  if (!lastComplianceAssessment) {
    vscode.window.showWarningMessage("Run 'EU AI Act Assessment' first — certification requires a prior assessment_id.");
    return;
  }
  try {
    const result = await apiRequest<{
      certificate_id: string; system_id: string; domain: string; risk_level: string;
      compliance_standards: string[]; overall_score: number; issued_at: string; valid_until: string;
      amplitude_engine: string; holomisha_certainty: number; immutable_hash: string;
      checks_passed: number; checks_total: number;
    }>("POST", "/api/v1/compliance/article9/certify", lastComplianceAssessment);

    const panel = vscode.window.createWebviewPanel(
      "absoluteCompliance", `EU AI Act Certificate — ${result.system_id}`, vscode.ViewColumn.Two, { enableScripts: false }
    );
    panel.webview.html = `<!DOCTYPE html><html><head><title>EU AI Act Certificate</title><style>
      body{font-family:monospace;padding:20px;background:#1e1e1e;color:#d4d4d4}
      h1{color:#569cd6;font-size:18px}
      .metric{background:#2d2d2d;padding:8px 12px;margin:4px 0;border-left:3px solid #4ec9b0}
      .label{color:#9cdcfe}.value{color:#ce9178;font-weight:bold}.success{color:#4ec9b0}
    </style></head><body>
      <h1>EU AI Act Article 9 Certificate</h1>
      <div class="metric"><span class="label">Certificate ID:</span> <span class="value">${result.certificate_id}</span></div>
      <div class="metric"><span class="label">System / Domain:</span> <span class="value">${escHtml(result.system_id)} / ${result.domain}</span></div>
      <div class="metric"><span class="label">Risk Level:</span> <span class="value">${result.risk_level}</span></div>
      <div class="metric"><span class="label">Overall Score:</span> <span class="value success">${(result.overall_score * 100).toFixed(1)}%</span></div>
      <div class="metric"><span class="label">Checks Passed:</span> <span class="value">${result.checks_passed}/${result.checks_total}</span></div>
      <div class="metric"><span class="label">holomisha Certainty:</span> <span class="value">${(result.holomisha_certainty * 100).toFixed(2)}%</span></div>
      <div class="metric"><span class="label">Standards:</span> <span class="value">${result.compliance_standards.join(", ")}</span></div>
      <div class="metric"><span class="label">Valid:</span> <span class="value">${result.issued_at} → ${result.valid_until}</span></div>
      <div class="metric"><span class="label">Immutable Hash (SHA-256):</span> <span class="value" style="font-size:10px">${result.immutable_hash}</span></div>
    </body></html>`;
  } catch (err: unknown) {
    vscode.window.showErrorMessage(`Certificate issuance failed: ${err instanceof Error ? err.message : String(err)}`);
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
    // Real /health (api/gateway.py::health_check()) reports engine/kernel as
    // "initialized"/"not_initialized" status strings, not a specific active
    // tier (rust_native/wasm/...) — that per-request tier only appears in
    // individual compute responses (e.g. /optimize's result.quantum_engine).
    const health = await apiRequest<HealthResult>("GET", "/health");
    const statusShort = health.status === "healthy" ? "OK" : health.status;

    statusBarItem.text = `$(zap) ABSOLUTE [${statusShort}${modeDisplay}]`;
    statusBarItem.tooltip = [
      `A.B.S.O.L.U.T.E. — ${health.status}`,
      `Engine/Kernel : ${health.engine} / ${health.kernel}`,
      `Mode override : ${cfg.engineMode === "auto" ? "auto (Poincaré)" : cfg.engineMode}`,
      `Computations  : ${(health.kernel_stats?.total_computations ?? 0).toLocaleString()}`,
      `Redis         : ${health.redis?.status === "healthy" ? "✓ " + (health.redis?.mode ?? "") : "✗"}`,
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
  const redisOk = h.redis?.status === "healthy";
  const rows: [string, string][] = [
    ["Status", `<span class="${statusClass} badge badge-${statusClass}">${h.status}</span>`],
    ["System", `${h.system} v${h.aqoe_version}`],
    ["Engine", h.engine === "initialized" ? '<span class="ok">✓ initialized</span>' : '<span class="warn">✗ not initialized</span>'],
    ["Kernel", h.kernel === "initialized" ? '<span class="ok">✓ initialized</span>' : '<span class="warn">✗ not initialized</span>'],
    ["Redis", redisOk ? `<span class="ok">✓ ${h.redis?.mode ?? "connected"}</span>` : `<span class="warn">✗ ${h.redis?.status ?? "unknown"}</span>`],
    ["Total Computations", (h.kernel_stats?.total_computations ?? 0).toLocaleString()],
    ["WebSocket Connections", h.websocket_connections.toLocaleString()],
    ["Version", h.version],
  ];

  const tableRows = rows
    .map(([k, v]) => `<tr><th>${k}</th><td>${v}</td></tr>`)
    .join("");

  return `<!DOCTYPE html><html><head>${baseStyle()}</head><body>
    <h1>A.B.S.O.L.U.T.E. System Health</h1>
    <table>${tableRows}</table>
  </body></html>`;
}

function benchmarkHtml(result: BenchmarkResult): string {
  const engines = result?.metrics?.engines;
  if (!engines || Object.keys(engines).length === 0) {
    return errorHtml("No benchmark data", "Server returned empty results.");
  }

  const rows = Object.entries(engines)
    .map(([key, e]) => `<tr>
      <td>${escHtml(e.engine ?? key)}</td>
      <td><span class="badge ${e.status === "ok" ? "badge-ok" : "badge-warn"}">${escHtml(e.status)}</span></td>
      <td>${e.ops_per_sec !== undefined ? e.ops_per_sec.toLocaleString() : "—"}</td>
      <td>${e.peak_ops_per_sec !== undefined ? e.peak_ops_per_sec.toLocaleString() : "—"}</td>
      <td>${e.avg_time_ms !== undefined ? e.avg_time_ms.toFixed(4) + " ms" : "—"}</td>
    </tr>`)
    .join("");

  return `<!DOCTYPE html><html><head>${baseStyle()}</head><body>
    <h1>A.B.S.O.L.U.T.E. Engine Benchmark</h1>
    <p>Best avg: ${result.metrics.best_ops_per_sec.toLocaleString()} ops/sec | Best peak: ${result.metrics.best_peak_ops_per_sec.toLocaleString()} ops/sec | ${result.metrics.iterations_per_engine.toLocaleString()} iterations/engine | ${result.metrics.benchmark_elapsed_s.toFixed(2)}s total</p>
    <table>
      <thead><tr>
        <th>Engine</th><th>Status</th><th>Avg Ops/sec</th><th>Peak Ops/sec</th><th>Avg Latency</th>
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
    // Energy Grid Module
    ["absolute.optimizeEnergyGrid", optimizeEnergyGrid],
    ["absolute.benchmarkEnergyGrid", benchmarkEnergyGrid],
    // UIT Module
    ["absolute.synthesizeUIT", synthesizeUIT],
    ["absolute.benchmarkUIT", benchmarkUIT],
    // Engine Mode + Developer Key
    ["absolute.setEngineMode", setEngineMode],
    ["absolute.setDeveloperKey", setDeveloperKey],
    // Government v4.0
    ["absolute.computeGovTaxGap", computeGovTaxGap],
    ["absolute.computeGovCompliance", computeGovCompliance],
    ["absolute.computeGovDebt", computeGovDebt],
    ["absolute.computeGovRIA", computeGovRIA],
    ["absolute.computeGovKPI", computeGovKPI],
    ["absolute.computeGovProcurement", computeGovProcurement],
    // Pharma v3.0 — remaining submodules + Help
    // (computePharmaScreen/Fold/VQE already registered above under their
    // original IDs — computePharmaFold/computePharmaVQE were unreachable
    // duplicates: never declared in package.json's contributes.commands,
    // so invisible in the Command Palette, and computePharmaScreen was
    // registered a second time here — vscode.commands.registerCommand()
    // throws on a duplicate ID, which broke activation for every command
    // registered after this point (Security, Credits, etc).)
    ["absolute.computePharmaADMET", computePharmaADMET],
    ["absolute.computePharmaPhysChem", computePhysChem],
    ["absolute.computePharmaExport", computeExport],
    ["absolute.showPharmaHelp", showPharmaHelp],
    // Pharma-Chem (lab lookups)
    ["absolute.computePharmaChemLookup", computePharmaChemLookup],
    ["absolute.computePharmaChemBatchLookup", computePharmaChemBatchLookup],
    ["absolute.computePharmaChemProtein", computePharmaChemProtein],
    // Pharma Discovery / Cascade / Chemistry / Toxicity
    ["absolute.computePharmaDiscoveryScreen", computePharmaDiscoveryScreen],
    ["absolute.computePharmaCascadeScreen", computePharmaCascadeScreen],
    ["absolute.computeChemistry", computeChemistry],
    ["absolute.computePharmaToxicityPredict", computePharmaToxicityPredict],
    // Security + Credits
    ["absolute.computeSecurityAudit", computeSecurityAudit],
    ["absolute.checkCreditsBalance", checkCreditsBalance],
    // EU AI Act Compliance
    ["absolute.computeComplianceAssess", computeComplianceAssess],
    ["absolute.computeComplianceCertify", computeComplianceCertify],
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
    <div class="metric"><span class="label">Region:</span> <span class="value">${result.region}</span></div>
    <div class="metric"><span class="label">φ-Resonance:</span> <span class="value">${result.phi_resonance.toFixed(4)}</span></div>
    <div class="metric"><span class="label">Spiral Deviation:</span> <span class="value">${result.spiral_deviation.toFixed(4)}</span></div>
    <div class="metric"><span class="label">Turbulence:</span> <span class="value">${result.turbulence_intensity.toFixed(2)}</span></div>
    <div class="metric"><span class="label">Anomaly:</span> <span class="value ${result.anomaly_detected ? 'warning' : ''}">${result.anomaly_detected ? '⚠ DETECTED' : '✓ Normal'}</span></div>
    ${result.vortex_center ? `<div class="metric"><span class="label">Vortex Center:</span> <span class="value">${result.vortex_center.lat.toFixed(2)}, ${result.vortex_center.lon.toFixed(2)} (r=${(result.vortex_radius_km ?? 0).toFixed(1)}km)</span></div>` : ''}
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
    <div class="metric"><span class="label">Records Analyzed:</span> <span class="value">${result.records_audited}</span></div>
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
    <div class="metric"><span class="label">Efficiency Score:</span> <span class="value">${(result.urban_efficiency_score * 100).toFixed(1)}%</span></div>
    <div class="metric"><span class="label">Accessibility Index:</span> <span class="value">${(result.accessibility_index * 100).toFixed(1)}%</span></div>
    <div class="metric"><span class="label">Load Balance Score:</span> <span class="value">${(result.load_balance_score * 100).toFixed(1)}%</span></div>
    <div class="metric"><span class="label">Overloaded Nodes:</span> <span class="value">${result.overloaded_nodes.length}</span></div>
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
    <h1>Energy Grid Optimization — ${result.status}</h1>
    <div class="metric"><span class="label">Nodes:</span> <span class="value">${result.grid_topology.total_nodes.toLocaleString()} total, ${result.grid_topology.nodes_analyzed.toLocaleString()} analyzed (${result.grid_topology.savings_pct.toFixed(1)}% pruned)</span></div>
    <div class="metric"><span class="label">Grid Utilization:</span> <span class="value">${result.grid_health.utilization_pct.toFixed(1)}%</span></div>
    <div class="metric"><span class="label">Renewable Integration:</span> <span class="value success">${result.grid_health.avg_renewable_pct.toFixed(2)}%</span></div>
    <div class="metric"><span class="label">Avg Carbon:</span> <span class="value">${result.grid_health.avg_carbon_g_kwh.toFixed(1)} gCO₂/kWh</span></div>
    <div class="metric"><span class="label">Critical Nodes:</span> <span class="value">${result.grid_health.critical_nodes_count}</span></div>
    <div class="metric"><span class="label">holomisha Certainty:</span> <span class="value">${result.holomisha_certainty}</span></div>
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
    <h1>Universal Inverse Transducer — ${result.domain} / ${result.target_type}</h1>
    <div class="metric"><span class="label">Status:</span> <span class="value ${result.status === "CONVERGED" ? "success" : ""}">${result.status}</span></div>
    <div class="metric"><span class="label">Target / Achieved:</span> <span class="value">${result.target_value} / ${result.achieved_value}</span></div>
    <div class="metric"><span class="label">Iterations:</span> <span class="value">${result.iterations}</span></div>
    <div class="metric"><span class="label">P(success):</span> <span class="value success">${(result.p_success * 100).toFixed(2)}%</span></div>
    <div class="metric"><span class="label">Brute-force search space:</span> <span class="value">${result.brute_force_search_space}</span></div>
    <h2 style="color:#9cdcfe;font-size:14px;margin-top:16px">Synthesized Parameters</h2>
    ${Object.entries(result.synthesized_parameters).map(([k, v]) => `<div class="metric"><span class="label">${escHtml(k)}:</span> <span class="value">${v}</span></div>`).join("")}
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
    <div class="metric"><span class="label">WAM:</span> <span class="value">${r.weighted_avg_maturity_years.toFixed(2)} years</span></div>
    <div class="metric"><span class="label">WAC:</span> <span class="value">${r.weighted_avg_coupon_pct.toFixed(3)}%</span></div>
    <div class="metric"><span class="label">Sustainability Score:</span> <span class="value">${r.sustainability_score.toFixed(1)}/100</span></div>
    <div class="metric"><span class="label">Refinancing Risk:</span> <span class="value">${(r.refinancing_risk_score * 100).toFixed(1)}%</span></div>
    <div class="metric"><span class="label">Risk Level:</span> <span class="value ${riskClass}">${r.risk_level}</span></div>
  </body></html>`;
}

// ─── Pharma v2.0 HTML Helper ──────────────────────────────────────────────────

function admetHtml(r: PharmaADMETItem, compound: string): string {
  const riskColor = (v: string) => v === "HIGH" ? "error" : v === "MEDIUM" ? "warn" : "ok";
  return `<!DOCTYPE html><html><head><title>ADMET</title><style>
    body{font-family:monospace;padding:20px;background:#1e1e1e;color:#d4d4d4}
    h1{color:#569cd6;font-size:18px}h2{color:#9cdcfe;font-size:14px;margin-top:16px}
    .metric{background:#2d2d2d;padding:8px 12px;margin:4px 0;border-left:3px solid #569cd6}
    .label{color:#9cdcfe}.value{color:#ce9178;font-weight:bold}
    .ok{color:#4ec9b0}.warn{color:#ce9178}.error{color:#f44747}
    ul{margin:4px 0;padding-left:20px}li{font-size:12px}
  </style></head><body>
    <h1>ADMET Profile — ${escHtml(compound)}</h1>
    <div class="metric"><span class="label">Verdict:</span> <span class="value ${riskColor(r.verdict === "POOR" ? "HIGH" : "")}">${r.verdict} (${r.overall_drug_likeness})</span></div>
    <h2>Absorption</h2>
    <div class="metric"><span class="label">Caco-2 Permeability:</span> <span class="value">${r.caco2_class}</span></div>
    <div class="metric"><span class="label">Bioavailability (F):</span> <span class="value">${r.estimated_bioavailability_pct.toFixed(1)}%</span></div>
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

// ─── Security Audit HTML Helper ───────────────────────────────────────────────

function secAuditHtml(r: SecurityAuditResult): string {
  const verdictClass = r.security_verdict === "SECURE" || r.security_verdict === "HARDENED" ? "ok" : r.security_verdict === "REVIEW_NEEDED" ? "warn" : "error";
  const agentRows = (r.summary || []).map((a) =>
    `<tr><td>${escHtml(a.agent)}</td><td>${escHtml(a.role)}</td><td>${escHtml(a.status)}</td><td>${(a.risk_score * 100).toFixed(1)}%</td><td>${a.findings_count}</td></tr>`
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
    <h1>holomisha Security Audit — ${r.agents_deployed.length} Digital Specnaz Agents</h1>
    <div class="metric"><span class="label">Verdict:</span> <span class="value ${verdictClass}">${r.security_verdict}</span></div>
    <div class="metric"><span class="label">Overall Risk Score:</span> <span class="value">${(r.overall_risk_score * 100).toFixed(1)}%</span></div>
    <div class="metric"><span class="label">Controls Validated:</span> <span class="value">${r.controls_validated}/${r.controls_total}</span></div>
    <div class="metric"><span class="label">holomisha Certainty:</span> <span class="value">${(r.holomisha_certainty * 100).toFixed(1)}%</span></div>
    <div class="metric"><span class="label">Audit Proof:</span> <span class="value" style="font-size:10px">${escHtml(r.audit_proof)}</span></div>
    <h2>Agent Summary</h2>
    <table><tr><th>Agent</th><th>Role</th><th>Status</th><th>Risk</th><th>Findings</th></tr>${agentRows}</table>
  </body></html>`;
}

export function deactivate() {
  if (statusBarTimer) {
    clearInterval(statusBarTimer);
  }
}
