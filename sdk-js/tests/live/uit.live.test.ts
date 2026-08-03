/**
 * Live integration test — real HTTP calls against a running server, NOT mocked.
 * Run with: ABSOLUTE_LIVE_URL=http://127.0.0.1:8123 npm run test:live
 *
 * Found live 2026-08-03, NOT fixed: synthesize() doesn't send `target_type`
 * or `target_value`, both required by the real server (api/routes/uit.py).
 * `domain` is also constrained server-side to a fixed enum
 * (['pharma','materials','chemical','defense','energy']) that isn't
 * reflected in the SDK's `domain: string` type. Documented rather than
 * guessed at — target_type/target_value semantics need product input.
 */
import { AbsoluteClient } from "../../src/client";
import { AbsoluteError } from "../../src/errors";

const LIVE_URL = process.env.ABSOLUTE_LIVE_URL;

const maybeDescribe = LIVE_URL ? describe : describe.skip;

maybeDescribe("LIVE: uit module against a real server", () => {
  const client = new AbsoluteClient({
    apiUrl: LIVE_URL,
    licenseKey: process.env.ABSOLUTE_LIVE_LICENSE_KEY ?? "UNLIMITED-TEST-KEY-DEV",
  });

  it("synthesize() confirms the known request-shape gap (422, missing target_type/target_value)", async () => {
    await expect(
      client.uit.synthesize({ domain: "pharma", dimensions: 5 })
    ).rejects.toMatchObject({ statusCode: 422 } as Partial<AbsoluteError>);
  }, 15000);
});
