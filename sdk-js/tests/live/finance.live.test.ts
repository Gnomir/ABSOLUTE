/**
 * Live integration test — real HTTP calls against a running server, NOT mocked.
 * Run with: ABSOLUTE_LIVE_URL=http://127.0.0.1:8123 npm run test:live
 *
 * Found live 2026-08-03: blackscholes() previously sent
 * spot_price/risk_free_rate/volatility/time_to_expiry (wrong names AND
 * wrong units — fractions/years vs the real percent/days contract), so
 * every call 422'd. Fixed in src/modules.ts. FinanceBSMResult was also
 * entirely wrong (no option_type/engine/price fields exist; Greeks are
 * nested under `greeks`, not top-level) — fixed in src/types.ts.
 */
import { AbsoluteClient } from "../../src/client";

const LIVE_URL = process.env.ABSOLUTE_LIVE_URL;

const maybeDescribe = LIVE_URL ? describe : describe.skip;

maybeDescribe("LIVE: finance module against a real server", () => {
  const client = new AbsoluteClient({
    apiUrl: LIVE_URL,
    licenseKey: process.env.ABSOLUTE_LIVE_LICENSE_KEY ?? "UNLIMITED-TEST-KEY-DEV",
  });

  it("blackscholes() (fixed fields/units) returns the real FinanceBSMResult shape", async () => {
    const r = await client.finance.blackscholes({
      optionType: "call",
      spotPrice: 100,
      strikePrice: 105,
      timeToExpiry: 0.5,
      riskFreeRate: 0.03,
      volatility: 0.25,
    });
    expect(r.status).toBe("success");
    expect(typeof r.quantum_engine).toBe("string");
    expect(typeof r.option_price).toBe("number");
    expect(typeof r.call_price).toBe("number");
    expect(typeof r.put_price).toBe("number");
    expect(typeof r.greeks).toBe("object");
    expect(typeof r.greeks.delta).toBe("number");
    expect(typeof r.greeks.gamma).toBe("number");
    expect(typeof r.moneyness).toBe("string");
    expect(typeof r.computation_time_ms).toBe("number");
  }, 15000);
});
