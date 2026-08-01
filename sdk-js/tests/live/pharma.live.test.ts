/**
 * Live integration test — real HTTP calls against a running server, NOT mocked.
 *
 * Excluded from the default `npm test` run (see jest.testPathIgnorePatterns in
 * package.json) because it requires a live A.B.S.O.L.U.T.E. server. Run with:
 *
 *   ABSOLUTE_LIVE_URL=http://127.0.0.1:8123 npm run test:live
 *
 * Why this file exists: 2026-08-01 audit found that PharmaScreenResult and
 * PharmaADMETResult in src/types.ts declared field names that do not exist
 * anywhere in the real server's JSON response (e.g. `hits_count`, `engine`,
 * `execution_time_ms` were all `undefined` at runtime; the real fields are
 * `compounds_screened`, `quantum_engine`, `computation_time_ms`). The mocked
 * unit tests in tests/client.test.ts could not have caught this — a mock
 * returns whatever shape the test author invents, which is exactly what went
 * stale here. This file exists so that drift between the SDK's declared types
 * and the real backend is caught by running code against a real response,
 * not by re-reading either side in isolation.
 */
import { AbsoluteClient } from "../../src/client";

const LIVE_URL = process.env.ABSOLUTE_LIVE_URL;

const maybeDescribe = LIVE_URL ? describe : describe.skip;

maybeDescribe("LIVE: pharma module against a real server", () => {
  const client = new AbsoluteClient({
    apiUrl: LIVE_URL,
    licenseKey: process.env.ABSOLUTE_LIVE_LICENSE_KEY ?? "UNLIMITED-TEST-KEY-DEV",
  });

  it("screenCompounds() returns the real ScreenResponse shape", async () => {
    const r = await client.pharma.screenCompounds({
      compounds: [
        { id: "Ibuprofen", molecular_weight: 206.3, logp: 3.97, hbd: 1, hba: 2, rotatable_bonds: 4 },
      ],
      targetProtein: "COX-2",
    });
    // These are the fields the real server actually returns (api/routes/pharma.py::ScreenResponse).
    expect(typeof r.compounds_screened).toBe("number");
    expect(typeof r.quantum_engine).toBe("string");
    expect(typeof r.hit_rate_pct).toBe("number");
    expect(typeof r.computation_time_ms).toBe("number");
    expect(Array.isArray(r.hits)).toBe(true);
  }, 15000);

  it("admet() returns the real ADMETResponse shape", async () => {
    const r = await client.pharma.admet({
      compounds: [
        { id: "Ibuprofen", molecular_weight: 206.3, logp: 3.97, hbd: 1, hba: 2, rotatable_bonds: 4 },
      ],
    });
    expect(typeof r.compounds_analyzed).toBe("number");
    expect(Array.isArray(r.results)).toBe(true);
    const entry = r.results[0];
    expect(typeof entry.caco2_class).toBe("string");
    expect(typeof entry.overall_drug_likeness).toBe("number");
    expect(["PROMISING", "BORDERLINE", "POOR"]).toContain(entry.verdict);
  }, 15000);
});
