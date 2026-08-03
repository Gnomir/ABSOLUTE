/**
 * Live integration test — real HTTP calls against a running server, NOT mocked.
 * Run with: ABSOLUTE_LIVE_URL=http://127.0.0.1:8123 npm run test:live
 *
 * CLAUDE.md (session 214-216, 2026-07-30) records that the entire military/
 * direction (military/, api/routes/military.py, defense.py, defense_demo.py)
 * was split out of this civilian repo into a separate private repository.
 * api/gateway.py no longer imports an api.routes.military module at all.
 * MilitaryModule.iffVerify() in the SDK still points at
 * /api/v1/military/iff/verify — this test exists to make that gap explicit
 * rather than silently 404ing in whatever app happens to consume the SDK.
 */
import { AbsoluteClient } from "../../src/client";

const LIVE_URL = process.env.ABSOLUTE_LIVE_URL;

const maybeDescribe = LIVE_URL ? describe : describe.skip;

maybeDescribe("LIVE: military module against a real server", () => {
  const client = new AbsoluteClient({
    apiUrl: LIVE_URL,
    licenseKey: process.env.ABSOLUTE_LIVE_LICENSE_KEY ?? "UNLIMITED-TEST-KEY-DEV",
  });

  it("iffVerify() confirms the endpoint no longer exists in this repo (404)", async () => {
    await expect(client.military.iffVerify({})).rejects.toMatchObject({
      statusCode: 404,
    });
  }, 15000);
});
