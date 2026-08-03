/**
 * Live integration test — real HTTP calls against a running server, NOT mocked.
 * Run with: ABSOLUTE_LIVE_URL=http://127.0.0.1:8123 npm run test:live
 *
 * Found live 2026-08-03, NOT fixed: assess() doesn't send `threat_vectors`,
 * required by the real server (api/routes/sovereign.py). Shape/semantics of
 * threat_vectors need product input — documented rather than guessed at.
 */
import { AbsoluteClient } from "../../src/client";
import { AbsoluteError } from "../../src/errors";

const LIVE_URL = process.env.ABSOLUTE_LIVE_URL;

const maybeDescribe = LIVE_URL ? describe : describe.skip;

maybeDescribe("LIVE: sovereign module against a real server", () => {
  const client = new AbsoluteClient({
    apiUrl: LIVE_URL,
    licenseKey: process.env.ABSOLUTE_LIVE_LICENSE_KEY ?? "UNLIMITED-TEST-KEY-DEV",
  });

  it("assess() confirms the known request-shape gap (422, missing threat_vectors)", async () => {
    await expect(client.sovereign.assess({ threatLevel: 3 })).rejects.toMatchObject({
      statusCode: 422,
    } as Partial<AbsoluteError>);
  }, 15000);
});
