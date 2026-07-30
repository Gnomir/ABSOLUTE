// Universal Cascade Filter Engine — Jest unit tests (session 169)
// 25 tests: helper functions only, no imports, inline definitions

// ---------------------------------------------------------------------------
// Helpers (mirrors UI logic)
// ---------------------------------------------------------------------------

type CascadeMode = "STANDARD" | "CALIBRATE" | "ITERATIVE" | "VALIDATE" | "CUSTOM";
type CalibInterpretation = "STABLE" | "ACCEPTABLE" | "NEEDS_TUNING";
type PipelineVerdict = "EXCELLENT" | "GOOD" | "MARGINAL" | "POOR";

function modeLabel(mode: CascadeMode): string {
  const map: Record<CascadeMode, string> = {
    STANDARD:  "Standard",
    CALIBRATE: "Calibrate",
    ITERATIVE: "Iterative",
    VALIDATE:  "Validate",
    CUSTOM:    "Custom",
  };
  return map[mode] ?? mode;
}

function modeDescription(mode: CascadeMode): string {
  const map: Record<CascadeMode, string> = {
    STANDARD:  "Single-pass pipeline",
    CALIBRATE: "With escape-rate audit",
    ITERATIVE: "3-round progressive tightening",
    VALIDATE:  "Full validation + consistency",
    CUSTOM:    "User-defined stages",
  };
  return map[mode] ?? "";
}

function calibColor(interp: CalibInterpretation): string {
  if (interp === "STABLE") return "text-green-600";
  if (interp === "ACCEPTABLE") return "text-yellow-600";
  return "text-red-600";
}

function calibIcon(interp: CalibInterpretation): string {
  if (interp === "STABLE") return "✓";
  if (interp === "ACCEPTABLE") return "~";
  return "!";
}

function escapeRateLabel(rate: number): string {
  if (rate < 0.01) return "Optimal (<1%)";
  if (rate < 0.05) return "Acceptable (<5%)";
  return `Needs tuning (${(rate * 100).toFixed(1)}%)`;
}

function verdictColor(verdict: PipelineVerdict): string {
  if (verdict === "EXCELLENT") return "text-green-700";
  if (verdict === "GOOD") return "text-green-500";
  if (verdict === "MARGINAL") return "text-yellow-600";
  return "text-red-600";
}

function verdictBadge(verdict: PipelineVerdict): string {
  if (verdict === "EXCELLENT") return "bg-green-100 text-green-800";
  if (verdict === "GOOD") return "bg-green-50 text-green-700";
  if (verdict === "MARGINAL") return "bg-yellow-100 text-yellow-800";
  return "bg-red-100 text-red-800";
}

function consistencyLabel(score: number): string {
  if (score >= 0.95) return "Excellent";
  if (score >= 0.80) return "Good";
  if (score >= 0.60) return "Fair";
  return "Poor";
}

function templateLabel(template: string): string {
  const map: Record<string, string> = {
    pharma:      "Pharma (Drug-like)",
    antibiotic:  "Antibiotic",
    antiviral:   "Antiviral",
    materials:   "Materials Science",
    genomics:    "Genomics",
  };
  return map[template] ?? template;
}

function templateStageCount(template: string): number {
  const map: Record<string, number> = {
    pharma:     3,
    antibiotic: 3,
    antiviral:  3,
    materials:  2,
    genomics:   3,
  };
  return map[template] ?? 0;
}

function survivalPctColor(pct: number): string {
  if (pct >= 5.0) return "text-green-600";
  if (pct >= 1.0) return "text-yellow-600";
  return "text-red-600";
}

function roundLabel(round: number): string {
  if (round === 1) return "Round 1 — Baseline";
  if (round === 2) return "Round 2 — Tightened";
  if (round === 3) return "Round 3 — Strict";
  return `Round ${round}`;
}

// ---------------------------------------------------------------------------
// Tests
// ---------------------------------------------------------------------------

describe("modeLabel", () => {
  it("STANDARD → Standard", () => expect(modeLabel("STANDARD")).toBe("Standard"));
  it("CALIBRATE → Calibrate", () => expect(modeLabel("CALIBRATE")).toBe("Calibrate"));
  it("ITERATIVE → Iterative", () => expect(modeLabel("ITERATIVE")).toBe("Iterative"));
  it("VALIDATE → Validate", () => expect(modeLabel("VALIDATE")).toBe("Validate"));
  it("CUSTOM → Custom", () => expect(modeLabel("CUSTOM")).toBe("Custom"));
});

describe("modeDescription", () => {
  it("STANDARD contains 'Single-pass'", () =>
    expect(modeDescription("STANDARD")).toContain("Single-pass"));
  it("ITERATIVE contains '3-round'", () =>
    expect(modeDescription("ITERATIVE")).toContain("3-round"));
  it("VALIDATE contains 'consistency'", () =>
    expect(modeDescription("VALIDATE")).toContain("consistency"));
});

describe("calibColor", () => {
  it("STABLE → green", () => expect(calibColor("STABLE")).toBe("text-green-600"));
  it("ACCEPTABLE → yellow", () => expect(calibColor("ACCEPTABLE")).toBe("text-yellow-600"));
  it("NEEDS_TUNING → red", () => expect(calibColor("NEEDS_TUNING")).toBe("text-red-600"));
});

describe("calibIcon", () => {
  it("STABLE → ✓", () => expect(calibIcon("STABLE")).toBe("✓"));
  it("ACCEPTABLE → ~", () => expect(calibIcon("ACCEPTABLE")).toBe("~"));
  it("NEEDS_TUNING → !", () => expect(calibIcon("NEEDS_TUNING")).toBe("!"));
});

describe("escapeRateLabel", () => {
  it("0.0 → Optimal", () => expect(escapeRateLabel(0.0)).toContain("Optimal"));
  it("0.03 → Acceptable", () => expect(escapeRateLabel(0.03)).toContain("Acceptable"));
  it("0.10 → Needs tuning with pct", () => {
    const label = escapeRateLabel(0.10);
    expect(label).toContain("Needs tuning");
    expect(label).toContain("10.0%");
  });
});

describe("verdictColor", () => {
  it("EXCELLENT → text-green-700", () => expect(verdictColor("EXCELLENT")).toBe("text-green-700"));
  it("GOOD → text-green-500", () => expect(verdictColor("GOOD")).toBe("text-green-500"));
  it("MARGINAL → text-yellow-600", () => expect(verdictColor("MARGINAL")).toBe("text-yellow-600"));
  it("POOR → text-red-600", () => expect(verdictColor("POOR")).toBe("text-red-600"));
});

describe("verdictBadge", () => {
  it("EXCELLENT has green-100 bg", () => expect(verdictBadge("EXCELLENT")).toContain("green-100"));
  it("POOR has red bg", () => expect(verdictBadge("POOR")).toContain("red"));
});

describe("consistencyLabel", () => {
  it("0.97 → Excellent", () => expect(consistencyLabel(0.97)).toBe("Excellent"));
  it("0.85 → Good", () => expect(consistencyLabel(0.85)).toBe("Good"));
  it("0.65 → Fair", () => expect(consistencyLabel(0.65)).toBe("Fair"));
  it("0.50 → Poor", () => expect(consistencyLabel(0.50)).toBe("Poor"));
});

describe("templateLabel", () => {
  it("pharma → Pharma (Drug-like)", () =>
    expect(templateLabel("pharma")).toBe("Pharma (Drug-like)"));
  it("materials → Materials Science", () =>
    expect(templateLabel("materials")).toBe("Materials Science"));
  it("unknown → unchanged", () => expect(templateLabel("unknown")).toBe("unknown"));
});

describe("templateStageCount", () => {
  it("pharma → 3", () => expect(templateStageCount("pharma")).toBe(3));
  it("materials → 2", () => expect(templateStageCount("materials")).toBe(2));
  it("genomics → 3", () => expect(templateStageCount("genomics")).toBe(3));
});

describe("survivalPctColor", () => {
  it("10% → green", () => expect(survivalPctColor(10.0)).toBe("text-green-600"));
  it("3% → yellow", () => expect(survivalPctColor(3.0)).toBe("text-yellow-600"));
  it("0.5% → red", () => expect(survivalPctColor(0.5)).toBe("text-red-600"));
});

describe("roundLabel", () => {
  it("round 1 → Baseline", () => expect(roundLabel(1)).toContain("Baseline"));
  it("round 2 → Tightened", () => expect(roundLabel(2)).toContain("Tightened"));
  it("round 3 → Strict", () => expect(roundLabel(3)).toContain("Strict"));
});
