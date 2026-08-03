/**
 * Live integration test — real HTTP calls against a running server, NOT mocked.
 * Run with: ABSOLUTE_LIVE_URL=http://127.0.0.1:8123 npm run test:live
 *
 * Found live 2026-08-03: api/routes/defense.py does not exist in this repo
 * at all (no router mounted in api/gateway.py) — like military.py, it was
 * split into the private military repo (CLAUDE.md, session 214-216).
 * DefenseModule.pufAuth() in the SDK still points at /api/v1/defense/puf;
 * this test makes that gap explicit rather than silently 404ing in whatever
 * app happens to consume the SDK. ARCHITECTURE.md's "Six industry modules"
 * table still lists defense as civilian — that doc is stale on this point.
 */
import { AbsoluteClient } from "../../src/client";
import { AbsoluteError } from "../../src/errors";

const LIVE_URL = process.env.ABSOLUTE_LIVE_URL;

const maybeDescribe = LIVE_URL ? describe : describe.skip;

maybeDescribe("LIVE: defense module against a real server", () => {
  const client = new AbsoluteClient({
    apiUrl: LIVE_URL,
    licenseKey: process.env.ABSOLUTE_LIVE_LICENSE_KEY ?? "UNLIMITED-TEST-KEY-DEV",
  });

  it("pufAuth() confirms the endpoint no longer exists in this repo (404)", async () => {
    await expect(client.defense.pufAuth({})).rejects.toMatchObject({
      statusCode: 404,
    } as Partial<AbsoluteError>);
  }, 15000);
});
