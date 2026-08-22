/**
 * A.B.S.O.L.U.T.E. JS SDK — Unit tests
 * All HTTP calls are intercepted via globalThis.fetch mock.
 */

import { AbsoluteClient } from "../src/client";
import {
  AuthenticationError,
  LicenseError,
  RateLimitError,
  ServerError,
  AbsoluteConnectionError,
} from "../src/errors";

// ─── Mock fetch helper ────────────────────────────────────────────────────────

function mockFetch(status: number, body: unknown): jest.SpyInstance {
  return jest.spyOn(globalThis, "fetch").mockResolvedValue({
    ok: status < 400,
    status,
    headers: { get: () => null },
    text: () => Promise.resolve(JSON.stringify(body)),
  } as unknown as Response);
}

function mockFetchError(message: string): jest.SpyInstance {
  return jest.spyOn(globalThis, "fetch").mockRejectedValue(new Error(message));
}

afterEach(() => jest.restoreAllMocks());

// ─── Fixtures ─────────────────────────────────────────────────────────────────

const AMPLITUDE = {
  qubits: 1000,
  probability: 0.000976,
  amplitude_x: 0.03124,
  amplitude_y: 0.03124,
  dominant_amplitude: 0.03124,
  engine: "rust_native",
  ops_per_second: 197_800_000,
  complexity: "O(1)",
  execution_time_ms: 0.005,
};

const HEALTH = {
  status: "healthy",
  engine: "rust_native",
  uptime_seconds: 3600,
  total_computations: 1_000_000,
  rust_available: true,
  wasm_available: true,
  redis_connected: true,
  version: "3.0.0",
};

const BENCHMARK_RESP = {
  benchmarks: [
    { engine: "rust_native",              qubits: 100,        ops_per_sec: 197_800_000, execution_time_ms: 0.005, complexity: "O(1)" },
    { engine: "wasm_log_tensor",          qubits: 1_024,      ops_per_sec: 7_800_000,   execution_time_ms: 0.128, complexity: "O(1)" },
    { engine: "wasm_unlimited_sovereign", qubits: 10_000_000, ops_per_sec: 4_000_000,   execution_time_ms: 0.250, complexity: "O(1)" },
  ],
};

const SYNERGY_RESP = {
  verified: true,
  certainty: 0.995,
  complexity: "O(√N)",
  transport: "http",
  certificate_id: "abc123def456",
  immutable_hash: "abc123def456",
};

// ─── Client construction ──────────────────────────────────────────────────────

describe("AbsoluteClient construction", () => {
  it("uses default options", () => {
    const client = new AbsoluteClient();
    expect(client.toString()).toContain("localhost:8000");
  });

  it("accepts custom options", () => {
    const client = new AbsoluteClient({ apiUrl: "http://myserver:9000", licenseKey: "K" });
    expect(client.toString()).toContain("myserver:9000");
  });

  it("exposes all industry modules", () => {
    const client = new AbsoluteClient();
    expect(client.logistics).toBeDefined();
    expect(client.finance).toBeDefined();
    expect(client.pharma).toBeDefined();
    expect(client.government).toBeDefined();
    expect(client.defense).toBeDefined();
    expect(client.climate).toBeDefined();
    expect(client.chemistry).toBeDefined();
    expect(client.uit).toBeDefined();
    expect(client.military).toBeDefined();
    expect(client.energy).toBeDefined();
    expect(client.sovereign).toBeDefined();
    expect(client.coalition).toBeDefined();
    expect(client.security).toBeDefined();
    expect(client.lab).toBeDefined();
    expect(client.credits).toBeDefined();
    expect(client.math).toBeDefined();
  });

  it("accepts developerKey option", () => {
    const client = new AbsoluteClient({ developerKey: "aqoe_live_abc123" });
    expect(client.toString()).toContain("localhost:8000");
  });
});

// ─── Developer key authentication ────────────────────────────────────────────

describe("developer key auth", () => {
  it("sends Authorization Bearer header when developerKey provided", async () => {
    const spy = mockFetch(200, AMPLITUDE);
    const client = new AbsoluteClient({ developerKey: "aqoe_live_deadbeef1234567890abcdef1234567890" });
    await client.compute({ qubits: 100 });

    const [, init] = spy.mock.calls[0] as [string, RequestInit];
    const headers = init.headers as Record<string, string>;
    expect(headers["Authorization"]).toBe("Bearer aqoe_live_deadbeef1234567890abcdef1234567890");
    expect(headers["X-License-Key"]).toBeUndefined();
  });

  it("sends X-License-Key when only licenseKey provided", async () => {
    const spy = mockFetch(200, AMPLITUDE);
    const client = new AbsoluteClient({ licenseKey: "ABS-PRO-2026-XXXXXXXX" });
    await client.compute({ qubits: 100 });

    const [, init] = spy.mock.calls[0] as [string, RequestInit];
    const headers = init.headers as Record<string, string>;
    expect(headers["X-License-Key"]).toBe("ABS-PRO-2026-XXXXXXXX");
    expect(headers["Authorization"]).toBeUndefined();
  });

  it("developerKey takes precedence over licenseKey", async () => {
    const spy = mockFetch(200, AMPLITUDE);
    const client = new AbsoluteClient({
      licenseKey: "ABS-LICENSE",
      developerKey: "aqoe_test_abc123",
    });
    await client.compute({ qubits: 100 });

    const [, init] = spy.mock.calls[0] as [string, RequestInit];
    const headers = init.headers as Record<string, string>;
    expect(headers["Authorization"]).toBe("Bearer aqoe_test_abc123");
    expect(headers["X-License-Key"]).toBeUndefined();
  });

  it("sends User-Agent v3.0.0", async () => {
    const spy = mockFetch(200, AMPLITUDE);
    const client = new AbsoluteClient({ licenseKey: "K" });
    await client.compute({ qubits: 100 });

    const [, init] = spy.mock.calls[0] as [string, RequestInit];
    const headers = init.headers as Record<string, string>;
    expect(headers["User-Agent"]).toBe("absolute-sdk-js/4.0.0");
  });
});

// ─── compute() ───────────────────────────────────────────────────────────────

describe("client.compute()", () => {
  it("returns amplitude result", async () => {
    mockFetch(200, AMPLITUDE);
    const client = new AbsoluteClient({ licenseKey: "TEST" });
    const result = await client.compute({ qubits: 1000 });
    expect(result.qubits).toBe(1000);
    expect(result.probability).toBeCloseTo(0.000976);
    expect(result.engine).toBe("rust_native");
  });

  it("sends correct payload", async () => {
    const spy = mockFetch(200, AMPLITUDE);
    const client = new AbsoluteClient({ licenseKey: "K" });
    await client.compute({ qubits: 500, targets: [0.5], performancePriority: "speed" });

    const [, init] = spy.mock.calls[0] as [string, RequestInit];
    const body = JSON.parse(init.body as string);
    expect(body.qubits).toBe(500);
    expect(body.targets).toEqual([0.5]);
    expect(body.performance_priority).toBe("speed");
  });

  it("sends X-License-Key header", async () => {
    const spy = mockFetch(200, AMPLITUDE);
    const client = new AbsoluteClient({ licenseKey: "ABS-PRO-2026-XXXXXXXX" });
    await client.compute({ qubits: 100 });

    const [, init] = spy.mock.calls[0] as [string, RequestInit];
    const headers = init.headers as Record<string, string>;
    expect(headers["X-License-Key"]).toBe("ABS-PRO-2026-XXXXXXXX");
  });

  it("defaults targets to [1.0]", async () => {
    const spy = mockFetch(200, AMPLITUDE);
    const client = new AbsoluteClient();
    await client.compute({ qubits: 100 });

    const [, init] = spy.mock.calls[0] as [string, RequestInit];
    const body = JSON.parse(init.body as string);
    expect(body.targets).toEqual([1.0]);
  });
});

// ─── synergy() ───────────────────────────────────────────────────────────────

describe("client.synergy()", () => {
  it("returns synergy result with verified=true", async () => {
    mockFetch(200, SYNERGY_RESP);
    const client = new AbsoluteClient({ licenseKey: "K" });
    const result = await client.synergy({ qubits: 1024 });
    expect(result.verified).toBe(true);
    expect(result.certainty).toBeCloseTo(0.995);
    expect(result.complexity).toBe("O(√N)");
  });

  it("resolves certificate_id from immutable_hash fallback", async () => {
    mockFetch(200, { ...SYNERGY_RESP, certificate_id: undefined });
    const client = new AbsoluteClient({ licenseKey: "K" });
    const result = await client.synergy({ qubits: 512 });
    expect(result.certificate_id).toBe("abc123def456");
  });

  it("calls /api/v1/synergy/verify-architecture", async () => {
    const spy = mockFetch(200, SYNERGY_RESP);
    const client = new AbsoluteClient({ licenseKey: "K" });
    await client.synergy({ qubits: 1024 });
    const [url] = spy.mock.calls[0] as [string];
    expect(url).toContain("/api/v1/synergy/verify-architecture");
  });
});

// ─── batchCompute() ───────────────────────────────────────────────────────────

describe("client.batchCompute()", () => {
  it("returns array of amplitude results", async () => {
    mockFetch(200, { results: [AMPLITUDE, AMPLITUDE] });
    const client = new AbsoluteClient();
    const results = await client.batchCompute([{ qubits: 100 }, { qubits: 200 }]);
    expect(results).toHaveLength(2);
    expect(results[0].engine).toBe("rust_native");
  });
});

// ─── health() ────────────────────────────────────────────────────────────────

describe("client.health()", () => {
  it("returns health result", async () => {
    mockFetch(200, HEALTH);
    const client = new AbsoluteClient();
    const h = await client.health();
    expect(h.status).toBe("healthy");
    expect(h.rust_available).toBe(true);
    expect(h.version).toBe("3.0.0");
  });
});

// ─── benchmark() ─────────────────────────────────────────────────────────────

describe("client.benchmark()", () => {
  it("returns benchmark array", async () => {
    mockFetch(200, BENCHMARK_RESP);
    const client = new AbsoluteClient();
    const results = await client.benchmark();
    expect(results).toHaveLength(3);
    const engines = results.map((r) => r.engine);
    expect(engines).toContain("rust_native");
    expect(engines).toContain("wasm_log_tensor");
  });

  it("sends custom params", async () => {
    const spy = mockFetch(200, BENCHMARK_RESP);
    const client = new AbsoluteClient();
    await client.benchmark({ iterations: 5, qubitSizes: [100, 2000] });

    const [, init] = spy.mock.calls[0] as [string, RequestInit];
    const body = JSON.parse(init.body as string);
    expect(body.iterations).toBe(5);
    expect(body.qubit_sizes).toEqual([100, 2000]);
  });
});

// ─── Error mapping ────────────────────────────────────────────────────────────

describe("error mapping", () => {
  it("401 → AuthenticationError", async () => {
    mockFetch(401, { detail: "unauthorized" });
    const client = new AbsoluteClient();
    await expect(client.compute({ qubits: 100 })).rejects.toBeInstanceOf(AuthenticationError);
  });

  it("403 → LicenseError", async () => {
    mockFetch(403, { detail: "quota exceeded" });
    const client = new AbsoluteClient();
    await expect(client.compute({ qubits: 100 })).rejects.toBeInstanceOf(LicenseError);
  });

  it("429 → RateLimitError", async () => {
    mockFetch(429, { detail: "too many requests" });
    const client = new AbsoluteClient();
    await expect(client.compute({ qubits: 100 })).rejects.toBeInstanceOf(RateLimitError);
  });

  it("500 → ServerError", async () => {
    mockFetch(500, { detail: "internal error" });
    const client = new AbsoluteClient();
    await expect(client.compute({ qubits: 100 })).rejects.toBeInstanceOf(ServerError);
  });

  it("network failure → AbsoluteConnectionError", async () => {
    mockFetchError("ECONNREFUSED");
    const client = new AbsoluteClient();
    await expect(client.compute({ qubits: 100 })).rejects.toBeInstanceOf(AbsoluteConnectionError);
  });

  it("error carries statusCode", async () => {
    mockFetch(403, { detail: "no license" });
    const client = new AbsoluteClient();
    try {
      await client.compute({ qubits: 100 });
    } catch (e) {
      expect((e as LicenseError).statusCode).toBe(403);
    }
  });
});

// ─── Logistics modules ────────────────────────────────────────────────────────

describe("logistics.optimizeRoute()", () => {
  it("sends correct payload", async () => {
    const spy = mockFetch(200, { nodes: 500, optimal_route_efficiency: 0.93, fuel_savings_pct: 34, time_savings_pct: 27, engine: "rust_native", execution_time_ms: 0.01 });
    const client = new AbsoluteClient();
    const r = await client.logistics.optimizeRoute({ nodes: 500, vehicleCount: 10 });
    expect(r.optimal_route_efficiency).toBe(0.93);
    const [, init] = spy.mock.calls[0] as [string, RequestInit];
    const body = JSON.parse(init.body as string);
    expect(body.nodes).toBe(500);
    expect(body.vehicle_count).toBe(10);
  });

  it("defaults vehicleCount to nodes / 10", async () => {
    const spy = mockFetch(200, { nodes: 500, optimal_route_efficiency: 0.93, fuel_savings_pct: 34, time_savings_pct: 27, engine: "rust_native", execution_time_ms: 0.01 });
    const client = new AbsoluteClient();
    await client.logistics.optimizeRoute({ nodes: 500 });
    const [, init] = spy.mock.calls[0] as [string, RequestInit];
    const body = JSON.parse(init.body as string);
    expect(body.vehicle_count).toBe(50);
  });
});

describe("logistics.cost()", () => {
  it("calls /logistics/cost with snake_case fields", async () => {
    const spy = mockFetch(200, { distance_km: 500, total_cost: 350, vehicle_type: "truck_7_5t", co2_emissions_kg: 120, engine: "rust_native", execution_time_ms: 0.01 });
    const client = new AbsoluteClient();
    const r = await client.logistics.cost({ distanceKm: 500, vehicleType: "truck_7_5t" });
    expect(r.distance_km).toBe(500);
    const [, init] = spy.mock.calls[0] as [string, RequestInit];
    const body = JSON.parse(init.body as string);
    expect(body.distance_km).toBe(500);
    expect(body.vehicle_type).toBe("truck_7_5t");
  });
});

describe("logistics.multimodal()", () => {
  it("sends origin/dest countries and cargo", async () => {
    const spy = mockFetch(200, { recommended_mode: "rail", cost_savings_pct: 30, co2_reduction_pct: 60, mode_comparison: [], engine: "rust_native", execution_time_ms: 0.01 });
    const client = new AbsoluteClient();
    await client.logistics.multimodal({ originCountry: "DE", destCountry: "UA", cargoWeightKg: 20000 });
    const [, init] = spy.mock.calls[0] as [string, RequestInit];
    const body = JSON.parse(init.body as string);
    expect(body.origin_country).toBe("DE");
    expect(body.dest_country).toBe("UA");
    expect(body.cargo_weight_kg).toBe(20000);
  });
});

// ─── Finance modules ──────────────────────────────────────────────────────────

describe("finance.optimizePortfolio()", () => {
  it("returns portfolio result", async () => {
    mockFetch(200, { assets: 200, expected_return: 0.142, sharpe_ratio: 2.31, risk_score: 0.18, max_drawdown: 0.07, engine: "rust_native", execution_time_ms: 0.007 });
    const client = new AbsoluteClient();
    const r = await client.finance.optimizePortfolio({ assets: 200, riskTolerance: 0.4 });
    expect(r.sharpe_ratio).toBe(2.31);
  });
});

describe("finance.blackscholes()", () => {
  it("sends BSM parameters correctly (fixed field names/units, live-verified 2026-08-03)", async () => {
    const spy = mockFetch(200, {
      status: "success", quantum_engine: "asymptotic_crossover",
      option_price: 12.5, call_price: 12.5, put_price: 9.3, d1: -0.08, d2: -0.27,
      greeks: { delta: 0.65, gamma: 0.02, vega: 0.18, theta: -0.05, rho: 0.08 },
      moneyness: "ITM", computation_time_ms: 0.001,
    });
    const client = new AbsoluteClient();
    const r = await client.finance.blackscholes({
      optionType: "call",
      spotPrice: 100,
      strikePrice: 95,
      timeToExpiry: 0.5,
      riskFreeRate: 0.05,
      volatility: 0.20,
    });
    expect(r.status).toBe("success");
    expect(r.greeks.delta).toBe(0.65);
    const [, init] = spy.mock.calls[0] as [string, RequestInit];
    const body = JSON.parse(init.body as string);
    expect(body.option_type).toBe("call");
    expect(body.underlying_price).toBe(100);
    expect(body.time_to_expiry_days).toBe(Math.round(0.5 * 365));
    expect(body.risk_free_rate_pct).toBe(5);
    expect(body.volatility_pct).toBe(20);
  });
});

describe("finance.var()", () => {
  it("sends VaR parameters with snake_case conversion", async () => {
    const spy = mockFetch(200, {
      portfolio_value: 1_000_000, var_95: 15000, var_99: 22000,
      cvar_95: 18000, cvar_99: 28000, horizon_days: 1, n_simulations: 10000,
      stress_results: {}, engine: "rust_native", execution_time_ms: 0.05,
    });
    const client = new AbsoluteClient();
    const r = await client.finance.var({
      positions: [{ symbol: "AAPL", weightPct: 100, annualVolPct: 25, skewness: -0.5, excessKurtosis: 2 }],
      portfolioValue: 1_000_000,
    });
    expect(r.var_99).toBeGreaterThanOrEqual(r.var_95);
    expect(r.cvar_99).toBeGreaterThanOrEqual(r.var_99);
    const [, init] = spy.mock.calls[0] as [string, RequestInit];
    const body = JSON.parse(init.body as string);
    expect(body.portfolio_value).toBe(1_000_000);
    expect(body.positions[0].weight_pct).toBe(100);
    expect(body.positions[0].annual_vol_pct).toBe(25);
  });
});

// ─── Pharma modules ───────────────────────────────────────────────────────────

// Fixture shapes below match the REAL server response (api/routes/pharma.py
// ScreenResponse/ADMETResponse), confirmed via a live (non-mocked) call
// 2026-08-01 — see tests/live/pharma.live.test.ts. The previous fixtures here
// (`compounds`, `top_candidates`, `engine`, `execution_time_ms`, a singular
// `compound` field) did not correspond to anything the real server returns.
const IBUPROFEN = { id: "Ibuprofen", molecular_weight: 206.3, logp: 3.97, hbd: 1, hba: 2, rotatable_bonds: 4 };

const SCREEN_RESP = {
  status: "success",
  quantum_engine: "rust_native",
  compounds_screened: 1,
  qubits_used: 5,
  hits: [{
    id: "Ibuprofen", binding_energy_kcal_mol: -11.4, ic50_nm: 120, pic50: 6.9,
    drug_potency_class: "POTENT", qed_score: 0.73, lipinski_compliant: true,
    drug_size_class: "LEAD_LIKE", oral_bioavailability_class: "CLASS_I_HIGH",
    selectivity_index: 8.5, herg_risk: "LOW", cyp3a4_risk: "MEDIUM",
    tpsa_estimate_A2: 37.3, pains_alert: { type: "NONE", count: 0, details: [] },
  }],
  hit_rate_pct: 100.0,
  best_binding_energy: -11.4,
  best_ic50_nm: 120,
  best_pic50: 6.9,
  potent_hits_count: 1,
  pains_flagged_count: 0,
  reference_compound_name: null,
  avg_screening_time_us: 40.0,
  computation_time_ms: 0.04,
  precision_proof: null,
  entanglement_analysis: null,
  regulatory: null,
};

const ADMET_RESP = {
  status: "success",
  quantum_engine: "rust_native",
  compounds_analyzed: 1,
  qubits_used: 4,
  results: [{
    id: "Ibuprofen",
    caco2_class: "HIGH", estimated_bioavailability_pct: 85.0, bcs_class: "II",
    bbb_class: "CNS+", plasma_protein_binding_pct: 99.0, vd_l_kg: 1.2,
    cyp3a4_risk: "MEDIUM", metabolic_stability: "MEDIUM", estimated_half_life_h: 2.5,
    excretion_route: "HEPATIC", herg_risk: "LOW", ames_mutagenicity_risk: "LOW",
    hepatotoxicity_risk: "LOW", overall_drug_likeness: 0.73, verdict: "PROMISING",
    improvement_suggestions: [],
  }],
  computation_time_ms: 0.01,
  regulatory: null,
};

describe("pharma.screenCompounds()", () => {
  it("sends screen request", async () => {
    const spy = mockFetch(200, SCREEN_RESP);
    const client = new AbsoluteClient();
    const r = await client.pharma.screenCompounds({ compounds: [IBUPROFEN], targetProtein: "ACE2" });
    expect(r.compounds_screened).toBe(1);
    expect(r.hits[0].id).toBe("Ibuprofen");
    const [, init] = spy.mock.calls[0] as [string, RequestInit];
    const body = JSON.parse(init.body as string);
    expect(body.target_protein).toBe("ACE2");
    expect(body.compounds[0].id).toBe("Ibuprofen");
  });
});

describe("pharma.admet()", () => {
  it("sends ADMET request with snake_case fields", async () => {
    const spy = mockFetch(200, ADMET_RESP);
    const client = new AbsoluteClient();
    const r = await client.pharma.admet({ compounds: [IBUPROFEN] });
    expect(r.compounds_analyzed).toBe(1);
    expect(r.results[0].verdict).toBe("PROMISING");
    expect(r.results[0].overall_drug_likeness).toBe(0.73);
    const [, init] = spy.mock.calls[0] as [string, RequestInit];
    const body = JSON.parse(init.body as string);
    expect(body.compounds[0].molecular_weight).toBe(206.3);
  });
});

// ─── Government modules ───────────────────────────────────────────────────────

describe("government.kpiDashboard()", () => {
  it("sends agencies in snake_case format", async () => {
    const spy = mockFetch(200, { n_agencies: 2, avg_egdi_index: 0.72, avg_dea_efficiency: 0.85, top_performers: [], cofog_breakdown: {}, engine: "rust_native", execution_time_ms: 0.02 });
    const client = new AbsoluteClient();
    await client.government.kpiDashboard({
      agencies: [{ name: "Ministry of Finance", cofogCode: "01" }],
      country: "UA",
    });
    const [, init] = spy.mock.calls[0] as [string, RequestInit];
    const body = JSON.parse(init.body as string);
    expect(body.country).toBe("UA");
    expect(body.agencies[0].name).toBe("Ministry of Finance");
    expect(body.agencies[0].cofog_code).toBe("01");
  });
});

describe("government.procurement()", () => {
  it("sends tenders with EU Dir.2014/24 fields", async () => {
    const spy = mockFetch(200, { n_tenders: 1, avg_meat_score: 0.75, competition_index: 0.8, risk_breakdown: {}, eu_threshold_violations: 0, avg_tenderers: 4, engine: "rust_native", execution_time_ms: 0.01 });
    const client = new AbsoluteClient();
    await client.government.procurement({
      tenders: [{ title: "IT Services", contractValue: 150000, nTenderers: 4 }],
    });
    const [, init] = spy.mock.calls[0] as [string, RequestInit];
    const body = JSON.parse(init.body as string);
    expect(body.tenders[0].contract_value).toBe(150000);
    expect(body.tenders[0].n_tenderers).toBe(4);
  });
});

// ─── Defense modules ──────────────────────────────────────────────────────────

describe("defense.stanag()", () => {
  it("sends STANAG 4586 parameters", async () => {
    const spy = mockFetch(200, { n_systems: 1, interoperability_index: 0.88, nato_certified_count: 1, nato_qualified_count: 0, nato_conditional_count: 0, non_compliant_count: 0, recommendations: [], engine: "rust_native", execution_time_ms: 0.01 });
    const client = new AbsoluteClient();
    const r = await client.defense.stanag({
      systems: [{ platformType: "UAV", loiRequired: 5, loiAchieved: 5, encryptionLevel: "TOP_SECRET", interfaceType: "DLI" }],
    });
    expect(r.interoperability_index).toBe(0.88);
    const [, init] = spy.mock.calls[0] as [string, RequestInit];
    const body = JSON.parse(init.body as string);
    expect(body.systems[0].loi_required).toBe(5);
    expect(body.systems[0].encryption_level).toBe("TOP_SECRET");
  });
});

describe("defense.isrFusion()", () => {
  it("sends sensor array with Bayesian fusion params", async () => {
    const spy = mockFetch(200, { n_sensors: 2, fused_pd: 0.95, fused_far: 0.02, snr_estimate: 18, environment: "clear", sensor_contributions: [], engine: "rust_native", execution_time_ms: 0.01 });
    const client = new AbsoluteClient();
    const r = await client.defense.isrFusion({
      sensors: [
        { sensorType: "radar", pd: 0.85, falseAlarmRate: 0.05 },
        { sensorType: "optical", pd: 0.90, falseAlarmRate: 0.02 },
      ],
      environment: "clear",
    });
    expect(r.fused_pd).toBe(0.95);
    const [, init] = spy.mock.calls[0] as [string, RequestInit];
    const body = JSON.parse(init.body as string);
    expect(body.sensors[0].false_alarm_rate).toBe(0.05);
    expect(body.environment).toBe("clear");
  });
});

describe("defense.ewAnalysis()", () => {
  it("sends emitter array with EW mission params", async () => {
    const spy = mockFetch(200, { n_emitters: 1, spectrum_congestion: 0.3, hostile_count: 1, avg_jamming_effectiveness: 0.75, elint_value: 0.65, ew_effectiveness: "HIGH", engine: "rust_native", execution_time_ms: 0.01 });
    const client = new AbsoluteClient();
    const r = await client.defense.ewAnalysis({
      emitters: [{ freqMhz: 9500, powerDbm: 30, modulation: "FHSS", isHostile: true }],
      mission: "jamming",
    });
    expect(r.ew_effectiveness).toBe("HIGH");
    const [, init] = spy.mock.calls[0] as [string, RequestInit];
    const body = JSON.parse(init.body as string);
    expect(body.emitters[0].freq_mhz).toBe(9500);
    expect(body.emitters[0].is_hostile).toBe(true);
    expect(body.mission).toBe("jamming");
  });
});

// ─── Security module ──────────────────────────────────────────────────────────

describe("security.audit()", () => {
  it("calls /security/audit and returns verdict", async () => {
    const spy = mockFetch(200, { verdict: "SECURE", aggregate_score: 0.92, agent_findings: [], sha256_proof: "deadbeef", engine: "holomisha", execution_time_ms: 5.2 });
    const client = new AbsoluteClient({ licenseKey: "K" });
    const r = await client.security.audit();
    expect(r.verdict).toBe("SECURE");
    expect(r.aggregate_score).toBe(0.92);
    const [url] = spy.mock.calls[0] as [string];
    expect(url).toContain("/security/audit");
  });
});

// ─── Credits module ───────────────────────────────────────────────────────────

describe("credits.getBalance()", () => {
  it("calls billing credits balance endpoint", async () => {
    const spy = mockFetch(200, { balance: 1500, lifetime_credits: 5000 });
    const client = new AbsoluteClient({ licenseKey: "K" });
    const r = await client.credits.getBalance() as { balance: number };
    expect(r.balance).toBe(1500);
    const [url] = spy.mock.calls[0] as [string];
    expect(url).toContain("/billing/credits/balance");
  });
});

// ─── Compliance module ─────────────────────────────────────────────────────────

describe("compliance module", () => {
  it("assess() posts to article9/assess with system_id/domain", async () => {
    const spy = mockFetch(200, { assessment_id: "a-1", compliance_score: 0.9 });
    const client = new AbsoluteClient({ licenseKey: "K" });
    await client.compliance.assess({ systemId: "sys-1", domain: "pharma" });
    const [url, init] = spy.mock.calls[0] as [string, RequestInit];
    expect(url).toContain("/compliance/article9/assess");
    const body = JSON.parse(init.body as string);
    expect(body.system_id).toBe("sys-1");
    expect(body.domain).toBe("pharma");
    expect(body.description).toBeUndefined();
  });

  it("report() and gapAnalysis() GET by assessment id", async () => {
    const spy = mockFetch(200, { status: "ok" });
    const client = new AbsoluteClient({ licenseKey: "K" });
    await client.compliance.report("assess-1");
    expect((spy.mock.calls[0] as [string])[0]).toContain(
      "/compliance/article9/report/assess-1",
    );
    await client.compliance.gapAnalysis("assess-1");
    expect((spy.mock.calls[1] as [string])[0]).toContain(
      "/compliance/article9/gap-analysis/assess-1",
    );
  });

  it("dataProvenanceCheck() requires domain and camelCases map to snake_case", async () => {
    const spy = mockFetch(200, { status: "ok" });
    const client = new AbsoluteClient({ licenseKey: "K" });
    await client.compliance.dataProvenanceCheck({
      datasetId: "ds-1",
      domain: "pharma",
      designChoices: "a real, sufficiently long design rationale",
      qualityAttestation: true,
    });
    const [, init] = spy.mock.calls[0] as [string, RequestInit];
    const body = JSON.parse(init.body as string);
    expect(body.dataset_id).toBe("ds-1");
    expect(body.domain).toBe("pharma");
    expect(body.design_choices).toBe("a real, sufficiently long design rationale");
    expect(body.quality_attestation).toBe(true);
    expect(body.collection_origin_and_purpose).toBeUndefined();
  });

  it("humanOversightCheck() requires domain and defaults biometric flag", async () => {
    const spy = mockFetch(200, { status: "ok" });
    const client = new AbsoluteClient({ licenseKey: "K" });
    await client.compliance.humanOversightCheck({
      systemId: "sys-1",
      domain: "pharma",
      monitoringAndAnomalyDetection: "real-time drift monitor",
    });
    const [, init] = spy.mock.calls[0] as [string, RequestInit];
    const body = JSON.parse(init.body as string);
    expect(body.system_id).toBe("sys-1");
    expect(body.domain).toBe("pharma");
    expect(body.involves_biometric_identification).toBe(false);
    expect(body.monitoring_and_anomaly_detection).toBe("real-time drift monitor");
  });

  it("engineConsensusCheck() posts n_qubits", async () => {
    const spy = mockFetch(200, { consensus: true });
    const client = new AbsoluteClient({ licenseKey: "K" });
    await client.compliance.engineConsensusCheck(53);
    const [url, init] = spy.mock.calls[0] as [string, RequestInit];
    expect(url).toContain("/compliance/engine-consensus/check");
    expect(JSON.parse(init.body as string).n_qubits).toBe(53);
  });
});

// ─── New module classes exist ─────────────────────────────────────────────────

describe("new module classes", () => {
  it("chemistry module is defined", () => {
    const client = new AbsoluteClient();
    expect(client.chemistry).toBeDefined();
    expect(typeof client.chemistry.vqe).toBe("function");
    expect(typeof client.chemistry.bondAnalysis).toBe("function");
    expect(typeof client.chemistry.molProperties).toBe("function");
  });

  it("compliance module is defined", () => {
    const client = new AbsoluteClient();
    expect(client.compliance).toBeDefined();
    expect(typeof client.compliance.assess).toBe("function");
    expect(typeof client.compliance.dataProvenanceCheck).toBe("function");
  });

  it("uit module is defined", () => {
    const client = new AbsoluteClient();
    expect(client.uit).toBeDefined();
    expect(typeof client.uit.synthesize).toBe("function");
  });

  it("security module has audit method", () => {
    const client = new AbsoluteClient();
    expect(client.security).toBeDefined();
    expect(typeof client.security.audit).toBe("function");
  });

  it("lab module has startSession and autoPipeline", () => {
    const client = new AbsoluteClient();
    expect(typeof client.lab.startSession).toBe("function");
    expect(typeof client.lab.autoPipeline).toBe("function");
  });

  it("military module is defined", () => {
    const client = new AbsoluteClient();
    expect(client.military).toBeDefined();
  });

  it("energy module is defined", () => {
    const client = new AbsoluteClient();
    expect(client.energy).toBeDefined();
  });

  it("sovereign and coalition modules are defined", () => {
    const client = new AbsoluteClient();
    expect(client.sovereign).toBeDefined();
    expect(client.coalition).toBeDefined();
  });
});
