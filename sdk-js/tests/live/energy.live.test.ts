/**
 * Live integration test — real HTTP calls against a running server, NOT mocked.
 * Run with: ABSOLUTE_LIVE_URL=http://127.0.0.1:8123 npm run test:live
 *
 * Found live 2026-08-03: optimizeGrid() previously posted to the wrong path
 * (/energy/optimize) with wrong field names/units. Fixed in src/modules.ts
 * to match api/routes/energy_grid.py::GridOptRequest exactly. capabilities()
 * is NOT tested here — no GET route exists anywhere in energy_grid.py, so it
 * always 404s; left broken pending a decision (see modules.ts comment).
 */
import { AbsoluteClient } from "../../src/client";

const LIVE_URL = process.env.ABSOLUTE_LIVE_URL;

const maybeDescribe = LIVE_URL ? describe : describe.skip;

maybeDescribe("LIVE: energy module against a real server", () => {
  const client = new AbsoluteClient({
    apiUrl: LIVE_URL,
    licenseKey: process.env.ABSOLUTE_LIVE_LICENSE_KEY ?? "UNLIMITED-TEST-KEY-DEV",
  });

  it("optimizeGrid() (fixed path + fields) succeeds against the real endpoint", async () => {
    const r = await client.energy.optimizeGrid({ nodes: 500, renewableFraction: 0.6 });
    expect(typeof r).toBe("object");
    expect(r.sovereign_note).toBeDefined();
  }, 15000);
});
