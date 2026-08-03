/**
 * Live integration test — real HTTP calls against a running server, NOT mocked.
 * Run with: ABSOLUTE_LIVE_URL=http://127.0.0.1:8123 npm run test:live
 *
 * Found live 2026-08-03: CreditsModule.estimate() previously POSTed
 * {operation_type, quantity} to /billing/credits/estimate — the real server
 * (api/routes/credits.py:59) only accepts GET with query params
 * calls_per_day/days. Every call would have 405'd. Fixed in src/modules.ts;
 * this test proves the fixed version actually works against a real server.
 *
 * getBalance()/getHistory() are not covered here: they require a real JWT
 * (api/middleware/jwt_auth.py::get_current_user, Depends-based), which the
 * SDK's licenseKey/developerKey auth modes don't produce — there is no SDK
 * login flow. Only the two public, unauthenticated endpoints are tested.
 */
import { AbsoluteClient } from "../../src/client";

const LIVE_URL = process.env.ABSOLUTE_LIVE_URL;

const maybeDescribe = LIVE_URL ? describe : describe.skip;

maybeDescribe("LIVE: credits module against a real server", () => {
  const client = new AbsoluteClient({
    apiUrl: LIVE_URL,
    licenseKey: process.env.ABSOLUTE_LIVE_LICENSE_KEY ?? "UNLIMITED-TEST-KEY-DEV",
  });

  it("getPackages() returns the real package list shape", async () => {
    const r = await client.credits.getPackages();
    expect(Array.isArray(r.packages)).toBe(true);
  }, 15000);

  it("estimate() (GET, fixed) returns a recommendation against real usage numbers", async () => {
    const r = await client.credits.estimate({ callsPerDay: 500, days: 30 });
    expect(r.estimated_calls).toBe(500 * 30);
    expect(typeof r.recommended_package).toBe("string");
    expect(Array.isArray(r.alternatives)).toBe(true);
  }, 15000);
});
