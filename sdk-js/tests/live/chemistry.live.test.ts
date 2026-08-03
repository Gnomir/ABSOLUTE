/**
 * Live integration test — real HTTP calls against a running server, NOT mocked.
 * Run with: ABSOLUTE_LIVE_URL=http://127.0.0.1:8123 npm run test:live
 *
 * ChemistryModule's methods all declare Promise<Record<string, unknown>> (no
 * typed interface in src/types.ts to drift against), so this test checks the
 * real response envelope shape against api/routes/chemistry.py's
 * ChemistryResponse model directly: {status, operation, result,
 * computation_time, confidence, quantum_engine, qubits_used, regulatory}.
 */
import { AbsoluteClient } from "../../src/client";

const LIVE_URL = process.env.ABSOLUTE_LIVE_URL;

const maybeDescribe = LIVE_URL ? describe : describe.skip;

maybeDescribe("LIVE: chemistry module against a real server", () => {
  const client = new AbsoluteClient({
    apiUrl: LIVE_URL,
    licenseKey: process.env.ABSOLUTE_LIVE_LICENSE_KEY ?? "UNLIMITED-TEST-KEY-DEV",
  });

  it("vqe() returns the real ChemistryResponse envelope", async () => {
    const r = await client.chemistry.vqe({ molecule: "H2", basisSet: "sto-3g" });
    expect(r.status).toBe("success");
    expect(r.operation).toBe("vqe_compute");
    expect(typeof r.result).toBe("object");
    expect(typeof r.computation_time).toBe("number");
    expect(typeof r.quantum_engine).toBe("string");
  }, 15000);

  it("molProperties() returns the real ChemistryResponse envelope", async () => {
    const r = await client.chemistry.molProperties({ molecule: "H2O" });
    expect(r.status).toBe("success");
    expect(r.operation).toBe("mol_properties");
    expect(typeof r.result).toBe("object");
  }, 15000);
});
