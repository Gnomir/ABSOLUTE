/**
 * Live integration test — real HTTP calls against a running server, NOT mocked.
 * Run with: ABSOLUTE_LIVE_URL=http://127.0.0.1:8123 npm run test:live
 *
 * Found live 2026-08-03, NOT fixed: optimizeBudget() sends `departments` as
 * a bare integer count, but the real server contract
 * (api/routes/government.py::BudgetRequest) requires `departments` to be a
 * list of ≥2 department/ministry objects (BudgetItem). Same class of gap as
 * logistics.optimizeRoute() — a real redesign decision, not a rename.
 * Documented rather than guessed at.
 */
import { AbsoluteClient } from "../../src/client";
import { AbsoluteError } from "../../src/errors";

const LIVE_URL = process.env.ABSOLUTE_LIVE_URL;

const maybeDescribe = LIVE_URL ? describe : describe.skip;

maybeDescribe("LIVE: government module against a real server", () => {
  const client = new AbsoluteClient({
    apiUrl: LIVE_URL,
    licenseKey: process.env.ABSOLUTE_LIVE_LICENSE_KEY ?? "UNLIMITED-TEST-KEY-DEV",
  });

  it("optimizeBudget() confirms the known request-shape gap (422, `departments` must be a list)", async () => {
    await expect(
      client.government.optimizeBudget({ departments: 10, totalBudget: 50_000_000 })
    ).rejects.toMatchObject({ statusCode: 422 } as Partial<AbsoluteError>);
  }, 15000);
});
