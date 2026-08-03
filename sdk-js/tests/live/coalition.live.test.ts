/**
 * Live integration test — real HTTP calls against a running server, NOT mocked.
 * Run with: ABSOLUTE_LIVE_URL=http://127.0.0.1:8123 npm run test:live
 *
 * Found live 2026-08-03, NOT fixed: capabilities() points at
 * /api/v1/coalition/capabilities, which doesn't exist — api/routes/
 * coalition.py only has /coalition/alliance/execute, /coalition/custom/
 * execute, /coalition/alliances, /coalition/agents, /coalition/status (none
 * of which are exposed as SDK methods on CoalitionModule at all). Not
 * repointed to one of those — "capabilities" and "status" aren't the same
 * thing, and guessing the wrong equivalence would just trade one bug for a
 * quieter one. Documented as a real gap for a deliberate decision.
 */
import { AbsoluteClient } from "../../src/client";
import { AbsoluteError } from "../../src/errors";

const LIVE_URL = process.env.ABSOLUTE_LIVE_URL;

const maybeDescribe = LIVE_URL ? describe : describe.skip;

maybeDescribe("LIVE: coalition module against a real server", () => {
  const client = new AbsoluteClient({
    apiUrl: LIVE_URL,
    licenseKey: process.env.ABSOLUTE_LIVE_LICENSE_KEY ?? "UNLIMITED-TEST-KEY-DEV",
  });

  it("capabilities() confirms the endpoint does not exist (404)", async () => {
    await expect(client.coalition.capabilities()).rejects.toMatchObject({
      statusCode: 404,
    } as Partial<AbsoluteError>);
  }, 15000);
});
