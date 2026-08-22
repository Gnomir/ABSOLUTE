/**
 * A.B.S.O.L.U.T.E. SDK — Main client
 * v4.0.0 — 19 industrial modules + PCS + expanded security + synergy pipeline + Quantum Credits
 *
 * Works in Node.js ≥18 and modern browsers.
 * Zero dependencies (uses native fetch).
 *
 * @example
 * ```ts
 * import { AbsoluteClient } from "absolute-sdk";
 *
 * // License key auth
 * const client = new AbsoluteClient({
 *   apiUrl: "http://localhost:8000",
 *   licenseKey: "ABS-PRO-2026-XXXXXXXX",
 * });
 *
 * // Developer API key auth (Open AQOE Platform)
 * const devClient = new AbsoluteClient({
 *   apiUrl: "http://localhost:8000",
 *   developerKey: "aqoe_live_abcdef1234567890abcdef1234567890",
 * });
 *
 * // Core compute — O(1) amplitude amplification
 * const result = await client.compute({ qubits: 1_000_000 });
 * console.log(result.probability, result.engine);
 *
 * // Synergy pipeline: O(1) → O(√N) → EU AI Act cert
 * const cert = await client.synergy({ qubits: 1024 });
 *
 * // Industry modules
 * const route     = await client.logistics.optimizeRoute({ nodes: 500 });
 * const portfolio = await client.finance.optimizePortfolio({ assets: 200 });
 * const screen    = await client.pharma.screenCompounds({ compounds: 10_000 });
 * const budget    = await client.government.optimizeBudget({ departments: 50, totalBudget: 1e9 });
 *
 * // Pharma v3.0 — 6 submodules
 * const screenResult = await client.pharma.screenCompounds({
 *   compounds: [
 *     { id: "Ibuprofen", molecular_weight: 206.3, logp: 3.97,
 *       hbd: 1, hba: 2, rotatable_bonds: 4 }
 *   ],
 *   targetProtein: "COX-2",
 *   bindingThresholdKcal: -8.0,
 *   includePains: true,
 *   referenceCompound: { name: "Celecoxib", ic50_nm: 40.0, binding_energy_kcal: -10.5 }
 * });
 * const admet      = await client.pharma.admet({ compounds: [...] });
 * const physchem   = await client.pharma.physchem({ compounds: [...], phTarget: 7.4 });
 * const fold       = await client.pharma.foldProtein({ sequence: "MKTLLILAVLQGSQASATEK" });
 * const vqe        = await client.pharma.vqe({ molecule: "H2O", basisSet: "sto-3g" });
 * const export     = await client.pharma.export({ hits: screenResult.hits, format: "csv" });
 *
 * // Finance v3.0 — Monte Carlo VaR
 * const varResult = await client.finance.var({ positions: [...], portfolioValue: 1_000_000 });
 *
 * // Defense v3.0 — STANAG 4586 / ISR / EW
 * const stanag = await client.defense.stanag({ systems: [...] });
 * const isr    = await client.defense.isrFusion({ sensors: [...] });
 * const ew     = await client.defense.ewAnalysis({ emitters: [...] });
 *
 * // Government v4.0 — COFOG/DEA/EGDI KPI + EU Dir.2014/24
 * const kpi  = await client.government.kpiDashboard({ agencies: [...] });
 * const proc = await client.government.procurement({ tenders: [...] });
 *
 * // Security audit — holomisha 7-agent Digital Specnaz
 * const audit = await client.security.audit();
 *
 * // Quantum Credits
 * const balance = await client.credits.getBalance();
 * ```
 */

import { HttpTransport } from "./http.js";
import { MathModule } from "./math_tools.js";
import {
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
  ModuleConfigModule,
  PharmaModule,
  SecurityModule,
  SovereignModule,
  UITModule,
} from "./modules.js";
import type {
  AmplitudeResult,
  BatchComputeResponse,
  BenchmarkResult,
  ClientOptions,
  HealthResult,
  PerformancePriority,
  SynergyResult,
} from "./types.js";

export class AbsoluteClient {
  private readonly transport: HttpTransport;

  /** Logistics: route + fleet + cost + multimodal */
  readonly logistics: LogisticsModule;
  /** Finance: portfolio + BSM + fixed income + credit risk + VaR */
  readonly finance: FinanceModule;
  /** Pharma: screening + ADMET + protein folding + VQE */
  readonly pharma: PharmaModule;
  /** Government: budget + tax gap + compliance + debt + RIA + KPI + procurement */
  readonly government: GovernmentModule;
  /** Defense: threat + PUF auth + sitrep + STANAG 4586 + ISR fusion + EW analysis */
  readonly defense: DefenseModule;
  /** Climate: prediction + ocean turbulence + urban heat */
  readonly climate: ClimateModule;
  /** Chemistry: VQE + bond analysis + mol properties + reaction kinetics */
  readonly chemistry: ChemistryModule;
  /** Universal Inverse Transducer — 5-domain industrial optimizer */
  readonly uit: UITModule;
  /** Military: IFF verification + force projection */
  readonly military: MilitaryModule;
  /** Energy grid optimization + renewable dispatch */
  readonly energy: EnergyModule;
  /** Sovereign Kit: threat assessment + kit provisioning + air-gap ring */
  readonly sovereign: SovereignModule;
  /** Coalition Orchestrator: 15 Digital Specnaz agents + 7 alliances */
  readonly coalition: CoalitionModule;
  /** Security: holomisha 7-agent audit pipeline */
  readonly security: SecurityModule;
  /** Lab Assistant: molecule resolver + AlphaFold + NL pipeline */
  readonly lab: LabModule;
  /** Quantum Credits: pay-as-you-go billing */
  readonly credits: CreditsModule;
  /** Mathematical tools (Poincaré, Ricci, Riemann) */
  readonly math: MathModule;
  /** EU AI Act Article 9 + Pre-Compliance Dry Run Toolkit (Etap 1-6) */
  readonly compliance: ComplianceModule;

  constructor(options: ClientOptions = {}) {
    const {
      apiUrl = "http://localhost:8000",
      licenseKey = "",
      developerKey = "",
      timeout = 30_000,
    } = options;

    this.transport = new HttpTransport(apiUrl, licenseKey, timeout, developerKey);

    this.logistics = new LogisticsModule(this.transport);
    this.finance = new FinanceModule(this.transport);
    this.pharma = new PharmaModule(this.transport);
    this.government = new GovernmentModule(this.transport);
    this.defense = new DefenseModule(this.transport);
    this.climate = new ClimateModule(this.transport);
    this.chemistry = new ChemistryModule(this.transport);
    this.uit = new UITModule(this.transport);
    this.military = new MilitaryModule(this.transport);
    this.energy = new EnergyModule(this.transport);
    this.sovereign = new SovereignModule(this.transport);
    this.coalition = new CoalitionModule(this.transport);
    this.security = new SecurityModule(this.transport);
    this.lab = new LabModule(this.transport);
    this.credits = new CreditsModule(this.transport);
    this.math = new MathModule(this.transport);
    this.compliance = new ComplianceModule(this.transport);
  }

  // ─── Core compute ──────────────────────────────────────────────────────────

  /**
   * Compute quantum amplitude amplification for a given search space.
   *
   * Engine routing is automatic:
   * - ≤ 1,023 qubits → Rust Native (197M+ ops/sec)
   * - 1,024 – 5B    → WASM Log-Tensor (IEEE-754 bypass)
   * - > 5B           → WASM Unlimited Sovereign
   */
  compute(options: {
    qubits: number;
    targets?: number[];
    performancePriority?: PerformancePriority;
  }): Promise<AmplitudeResult> {
    const { qubits, targets = [1.0], performancePriority = "balanced" } = options;
    return this.transport.post<AmplitudeResult>("/api/v1/optimize/compute", {
      qubits,
      targets,
      performance_priority: performancePriority,
    });
  }

  /**
   * Synergy pipeline: O(1) amplitude amplification → O(√N) holomisha verification → EU AI Act cert.
   *
   * Calls `POST /api/v1/synergy/verify-architecture`.
   */
  async synergy(options: {
    qubits: number;
    targets?: number[];
    performancePriority?: PerformancePriority;
  }): Promise<SynergyResult> {
    const { qubits, targets = [1.0], performancePriority = "accuracy" } = options;
    const data = await this.transport.post<Record<string, unknown>>(
      "/api/v1/synergy/verify-architecture",
      { qubits, targets, performance_priority: performancePriority }
    );
    return {
      verified: Boolean(data["verified"]),
      certainty: Number(data["certainty"] ?? 0),
      complexity: String(data["complexity"] ?? "O(√N)"),
      transport: String(data["transport"] ?? ""),
      certificate_id: String(
        data["certificate_id"] ?? data["immutable_hash"] ?? ""
      ),
      ...data,
    };
  }

  /**
   * Batch compute multiple amplitude requests in a single API call.
   */
  async batchCompute(
    items: Array<{ qubits: number; targets?: number[]; performancePriority?: PerformancePriority }>
  ): Promise<AmplitudeResult[]> {
    const payload = items.map((item) => ({
      qubits: item.qubits,
      targets: item.targets ?? [1.0],
      performance_priority: item.performancePriority ?? "balanced",
    }));
    const data = await this.transport.post<BatchComputeResponse>(
      "/api/v1/batch/compute",
      { items: payload }
    );
    return data.results;
  }

  // ─── Diagnostics ───────────────────────────────────────────────────────────

  /** Check API server health and engine availability. */
  health(): Promise<HealthResult> {
    return this.transport.get<HealthResult>("/health");
  }

  /** Run three-engine benchmark. */
  async benchmark(options: {
    iterations?: number;
    qubitSizes?: number[];
  } = {}): Promise<BenchmarkResult[]> {
    const { iterations = 3, qubitSizes = [100, 1_024, 10_000_000] } = options;
    const data = await this.transport.post<{ benchmarks: BenchmarkResult[] }>(
      "/api/v1/benchmark",
      { iterations, qubit_sizes: qubitSizes }
    );
    return data.benchmarks;
  }

  /** Raw metrics endpoint. */
  metrics(): Promise<Record<string, unknown>> {
    return this.transport.get("/metrics");
  }

  toString(): string {
    return `AbsoluteClient(${this.transport.baseUrl})`;
  }
}
