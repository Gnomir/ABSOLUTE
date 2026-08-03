/**
 * Live integration test — real HTTP calls against a running server, NOT mocked.
 * Run with: ABSOLUTE_LIVE_URL=http://127.0.0.1:8123 npm run test:live
 *
 * Found live 2026-08-03, NOT fixed: optimizeRoute() sends {nodes, qubits,
 * vehicle_count, performance_priority}, but the real server contract
 * (api/routes/logistics.py::RouteRequest) requires `locations`: a list of
 * ≥2 {lat, lon, ...} points — the whole concept of "just a node count"
 * doesn't match how the endpoint evolved. This isn't a rename, it's a
 * genuine SDK/API shape gap requiring a real redesign decision (does the
 * SDK need a geocoding/synthetic-locations helper, or should callers always
 * supply real coordinates?) — documented here rather than guessed at.
 */
import { AbsoluteClient } from "../../src/client";
import { AbsoluteError } from "../../src/errors";

const LIVE_URL = process.env.ABSOLUTE_LIVE_URL;

const maybeDescribe = LIVE_URL ? describe : describe.skip;

maybeDescribe("LIVE: logistics module against a real server", () => {
  const client = new AbsoluteClient({
    apiUrl: LIVE_URL,
    licenseKey: process.env.ABSOLUTE_LIVE_LICENSE_KEY ?? "UNLIMITED-TEST-KEY-DEV",
  });

  it("optimizeRoute() confirms the known request-shape gap (422, missing `locations`)", async () => {
    await expect(client.logistics.optimizeRoute({ nodes: 20 })).rejects.toMatchObject({
      statusCode: 422,
    } as Partial<AbsoluteError>);
  }, 15000);
});
