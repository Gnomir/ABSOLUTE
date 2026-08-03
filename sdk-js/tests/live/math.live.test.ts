/**
 * Live integration test — real HTTP calls against a running server, NOT mocked.
 * Run with: ABSOLUTE_LIVE_URL=http://127.0.0.1:8123 npm run test:live
 *
 * Found live 2026-08-03, fixed in src/math_tools.ts:
 * - RicciSmoothResult never returns grid_size/iterations at all.
 * - RiemannGradientResult never echoes back `theta` (an input param); real
 *   response has `amplitude`/`formula` instead.
 * - Also: api/middleware/license_checker.py's quantum_paths allowlist was
 *   missing "/api/v1/math" entirely — every call here unconditionally
 *   401'd regardless of a valid license key. Fixed there, not here.
 */
import { AbsoluteClient } from "../../src/client";

const LIVE_URL = process.env.ABSOLUTE_LIVE_URL;

const maybeDescribe = LIVE_URL ? describe : describe.skip;

maybeDescribe("LIVE: math (poincare/ricci/riemann) module against a real server", () => {
  const client = new AbsoluteClient({
    apiUrl: LIVE_URL,
    licenseKey: process.env.ABSOLUTE_LIVE_LICENSE_KEY ?? "UNLIMITED-TEST-KEY-DEV",
  });

  it("poincare.getRegime() returns the real PoincareRegimeResult shape", async () => {
    const r = await client.math.poincare.getRegime(1023);
    expect(r.qubits).toBe(1023);
    expect(typeof r.hyperbolic_radius).toBe("number");
    expect(typeof r.regime).toBe("string");
    expect(typeof r.selected_engine).toBe("string");
    expect(typeof r.formula).toBe("string");
  }, 15000);

  it("ricci.smoothLandscape() returns the real RicciSmoothResult shape", async () => {
    const r = await client.math.ricci.smoothLandscape({ gridSize: [10, 10] });
    expect(typeof r.convergence).toBe("boolean");
    expect(typeof r.initial_variance).toBe("number");
    expect(typeof r.final_variance).toBe("number");
    expect(typeof r.variance_reduction).toBe("number");
  }, 15000);

  it("riemann.computeGradient() returns the real RiemannGradientResult shape", async () => {
    const r = await client.math.riemann.computeGradient({ epsilon: 0.0, theta: 0.5 });
    expect(typeof r.epsilon).toBe("number");
    expect(typeof r.gradient).toBe("number");
    expect(typeof r.chart).toBe("string");
    expect(typeof r.amplitude).toBe("number");
    expect(typeof r.formula).toBe("string");
  }, 15000);
});
