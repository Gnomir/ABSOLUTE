/**
 * Live integration test — real HTTP calls against a running server, NOT mocked.
 * Run with: ABSOLUTE_LIVE_URL=http://127.0.0.1:8123 npm run test:live
 *
 * Two real findings here, 2026-08-03:
 * 1. `region` is server-side constrained to a fixed enum (gulf_stream,
 *    el_nino, arctic, tropical_pacific, mediterranean, monsoon_asia,
 *    sahara, amazon, siberian, antarctic) — the SDK's `region: string`
 *    type doesn't reflect this; "Caribbean" (a plausible-looking value)
 *    422s. Using a valid value below, not changing the type (out of scope
 *    — would need product input on whether to add a union type).
 * 2. api/middleware/license_checker.py's quantum_paths allowlist was
 *    missing "/api/v1/climate" entirely — every call unconditionally
 *    401'd regardless of a valid X-License-Key, because the middleware
 *    skips validation (and thus never sets request.state.license) for any
 *    path not in that list. Fixed there, not here.
 */
import { AbsoluteClient } from "../../src/client";

const LIVE_URL = process.env.ABSOLUTE_LIVE_URL;

const maybeDescribe = LIVE_URL ? describe : describe.skip;

maybeDescribe("LIVE: climate module against a real server", () => {
  const client = new AbsoluteClient({
    apiUrl: LIVE_URL,
    licenseKey: process.env.ABSOLUTE_LIVE_LICENSE_KEY ?? "UNLIMITED-TEST-KEY-DEV",
  });

  it("predict() returns the real ClimatePredictionResult shape", async () => {
    const r = await client.climate.predict({ region: "gulf_stream", horizonHours: 48 });
    expect(r.region).toBe("gulf_stream");
    expect(r.horizon_hours).toBe(48);
    expect(Array.isArray(r.risk_assessments)).toBe(true);
    expect(typeof r.certification_valid).toBe("boolean");
    expect(typeof r.request_id).toBe("string");
  }, 15000);
});
