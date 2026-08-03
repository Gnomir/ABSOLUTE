/**
 * Live integration test — real HTTP calls against a running server, NOT mocked.
 * Run with: ABSOLUTE_LIVE_URL=http://127.0.0.1:8123 npm run test:live
 *
 * LabModule methods return Record<string, unknown> — no typed interface to
 * drift against; this is a smoke check that the endpoint and request shape
 * are still real.
 */
import { AbsoluteClient } from "../../src/client";

const LIVE_URL = process.env.ABSOLUTE_LIVE_URL;

const maybeDescribe = LIVE_URL ? describe : describe.skip;

maybeDescribe("LIVE: lab module against a real server", () => {
  const client = new AbsoluteClient({
    apiUrl: LIVE_URL,
    licenseKey: process.env.ABSOLUTE_LIVE_LICENSE_KEY ?? "UNLIMITED-TEST-KEY-DEV",
  });

  it("startSession() responds successfully with an object result", async () => {
    const r = await client.lab.startSession({ mode: "semi_auto", userLevel: "professional" });
    expect(typeof r).toBe("object");
  }, 15000);
});
