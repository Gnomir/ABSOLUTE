/**
 * Live integration test — real HTTP calls against a running server, NOT mocked.
 * Run with: ABSOLUTE_LIVE_URL=http://127.0.0.1:8123 npm run test:live
 *
 * Found live 2026-08-03: SecurityAuditResult in src/types.ts declared
 * verdict/aggregate_score/agent_findings/sha256_proof/engine/execution_time_ms
 * — none of these exist in the real response. Fixed to match the real
 * 7-agent Digital Specnaz audit shape (security_verdict/overall_risk_score/
 * summary/audit_proof/elapsed_ms, no `engine` field at all).
 */
import { AbsoluteClient } from "../../src/client";

const LIVE_URL = process.env.ABSOLUTE_LIVE_URL;

const maybeDescribe = LIVE_URL ? describe : describe.skip;

maybeDescribe("LIVE: security module against a real server", () => {
  const client = new AbsoluteClient({
    apiUrl: LIVE_URL,
    licenseKey: process.env.ABSOLUTE_LIVE_LICENSE_KEY ?? "UNLIMITED-TEST-KEY-DEV",
  });

  it("audit() returns the real SecurityAuditResult shape", async () => {
    const r = await client.security.audit({ scope: ["authentication"] });
    expect(typeof r.security_verdict).toBe("string");
    expect(typeof r.overall_risk_score).toBe("number");
    expect(Array.isArray(r.summary)).toBe(true);
    expect(typeof r.audit_proof).toBe("string");
    expect(typeof r.elapsed_ms).toBe("number");
  }, 15000);

  it("hardeningLevels() (public GET) responds without auth error", async () => {
    const r = await client.security.hardeningLevels();
    expect(typeof r).toBe("object");
  }, 15000);
});
