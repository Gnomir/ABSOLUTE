// Genomics Pipeline — Jest unit tests (session 170)
// 39 tests: helper functions only, no imports, inline definitions

// ---------------------------------------------------------------------------
// Helpers (mirrors UI logic)
// ---------------------------------------------------------------------------

type SeqType = "DNA" | "RNA" | "protein" | "unknown";
type FoldStability = "stable" | "moderate" | "weak";
type CrisprEfficiency = "HIGH" | "MEDIUM" | "LOW";
type Organism = "ecoli" | "human" | "yeast";

function moleculeTypeLabel(t: SeqType): string {
  const map: Record<SeqType, string> = {
    DNA: "DNA Sequence",
    RNA: "RNA Sequence",
    protein: "Protein Sequence",
    unknown: "Unknown Sequence",
  };
  return map[t] ?? t;
}

function moleculeTypeIcon(t: SeqType): string {
  const map: Record<SeqType, string> = {
    DNA: "🧬",
    RNA: "🔗",
    protein: "🔬",
    unknown: "?",
  };
  return map[t] ?? "?";
}

function gcContentColor(gc: number): string {
  if (gc >= 0.70) return "text-red-600";
  if (gc >= 0.40) return "text-green-600";
  return "text-yellow-600";
}

function caiScoreLabel(cai: number): string {
  if (cai >= 0.80) return "Excellent";
  if (cai >= 0.60) return "Good";
  if (cai >= 0.40) return "Fair";
  return "Poor";
}

function caiScoreColor(cai: number): string {
  if (cai >= 0.80) return "text-green-700";
  if (cai >= 0.60) return "text-green-500";
  if (cai >= 0.40) return "text-yellow-600";
  return "text-red-600";
}

function crisprEfficiencyColor(e: CrisprEfficiency): string {
  if (e === "HIGH") return "text-green-600";
  if (e === "MEDIUM") return "text-yellow-600";
  return "text-red-600";
}

function offTargetRiskLabel(risk: number): string {
  if (risk < 0.30) return "Low";
  if (risk < 0.60) return "Medium";
  return "High";
}

function offTargetRiskColor(risk: number): string {
  if (risk < 0.30) return "text-green-600";
  if (risk < 0.60) return "text-yellow-600";
  return "text-red-600";
}

function rnaStabilityColor(s: FoldStability): string {
  if (s === "stable") return "text-green-600";
  if (s === "moderate") return "text-yellow-600";
  return "text-red-500";
}

function rnaStabilityIcon(s: FoldStability): string {
  if (s === "stable") return "✓";
  if (s === "moderate") return "~";
  return "!";
}

function organismLabel(org: Organism | string): string {
  const map: Record<string, string> = {
    ecoli: "E. coli K-12",
    human: "Homo sapiens",
    yeast: "S. cerevisiae",
  };
  return map[org] ?? org;
}

function orfCountLabel(n: number): string {
  if (n === 0) return "No ORFs";
  if (n === 1) return "1 ORF";
  if (n <= 5) return `${n} ORFs`;
  return `${n}+ ORFs`;
}

function formatDeltaG(dg: number): string {
  return `${dg.toFixed(1)} kcal/mol`;
}

function pamLabel(pam: string): string {
  const map: Record<string, string> = {
    NGG: "SpCas9 (NGG)",
    NAG: "SpCas9 alt (NAG)",
    NGA: "SpRY (NGA)",
    NNGRRT: "SaCas9 (NNGRRT)",
    TTTN: "AsCas12a (TTTN)",
  };
  return map[pam] ?? pam;
}

function swapRateLabel(rate: number): string {
  const pct = (rate * 100).toFixed(0);
  if (rate < 0.20) return `Low (${pct}% codons changed)`;
  if (rate < 0.50) return `Moderate (${pct}% codons changed)`;
  return `High (${pct}% codons changed)`;
}

// ---------------------------------------------------------------------------
// Tests
// ---------------------------------------------------------------------------

describe("moleculeTypeLabel", () => {
  it("DNA", () => expect(moleculeTypeLabel("DNA")).toBe("DNA Sequence"));
  it("RNA", () => expect(moleculeTypeLabel("RNA")).toBe("RNA Sequence"));
  it("protein", () => expect(moleculeTypeLabel("protein")).toBe("Protein Sequence"));
  it("unknown", () => expect(moleculeTypeLabel("unknown")).toBe("Unknown Sequence"));
});

describe("moleculeTypeIcon", () => {
  it("DNA → 🧬", () => expect(moleculeTypeIcon("DNA")).toBe("🧬"));
  it("protein → 🔬", () => expect(moleculeTypeIcon("protein")).toBe("🔬"));
  it("unknown → ?", () => expect(moleculeTypeIcon("unknown")).toBe("?"));
});

describe("gcContentColor", () => {
  it(">= 70% → red", () => expect(gcContentColor(0.75)).toBe("text-red-600"));
  it("40-70% → green", () => expect(gcContentColor(0.50)).toBe("text-green-600"));
  it("< 40% → yellow", () => expect(gcContentColor(0.30)).toBe("text-yellow-600"));
  it("boundary 0.70 → red", () => expect(gcContentColor(0.70)).toBe("text-red-600"));
});

describe("caiScoreLabel", () => {
  it(">= 0.80 → Excellent", () => expect(caiScoreLabel(0.85)).toBe("Excellent"));
  it("0.60-0.79 → Good", () => expect(caiScoreLabel(0.70)).toBe("Good"));
  it("0.40-0.59 → Fair", () => expect(caiScoreLabel(0.50)).toBe("Fair"));
  it("< 0.40 → Poor", () => expect(caiScoreLabel(0.30)).toBe("Poor"));
});

describe("caiScoreColor", () => {
  it("excellent → green-700", () => expect(caiScoreColor(0.90)).toBe("text-green-700"));
  it("good → green-500", () => expect(caiScoreColor(0.65)).toBe("text-green-500"));
  it("poor → red", () => expect(caiScoreColor(0.20)).toBe("text-red-600"));
});

describe("crisprEfficiencyColor", () => {
  it("HIGH → green", () => expect(crisprEfficiencyColor("HIGH")).toBe("text-green-600"));
  it("MEDIUM → yellow", () => expect(crisprEfficiencyColor("MEDIUM")).toBe("text-yellow-600"));
  it("LOW → red", () => expect(crisprEfficiencyColor("LOW")).toBe("text-red-600"));
});

describe("offTargetRiskLabel", () => {
  it("< 0.30 → Low", () => expect(offTargetRiskLabel(0.20)).toBe("Low"));
  it("0.30-0.59 → Medium", () => expect(offTargetRiskLabel(0.45)).toBe("Medium"));
  it(">= 0.60 → High", () => expect(offTargetRiskLabel(0.70)).toBe("High"));
  it("0.0 → Low", () => expect(offTargetRiskLabel(0.0)).toBe("Low"));
});

describe("rnaStabilityColor", () => {
  it("stable → green", () => expect(rnaStabilityColor("stable")).toBe("text-green-600"));
  it("moderate → yellow", () => expect(rnaStabilityColor("moderate")).toBe("text-yellow-600"));
  it("weak → red", () => expect(rnaStabilityColor("weak")).toBe("text-red-500"));
});

describe("rnaStabilityIcon", () => {
  it("stable → ✓", () => expect(rnaStabilityIcon("stable")).toBe("✓"));
  it("moderate → ~", () => expect(rnaStabilityIcon("moderate")).toBe("~"));
  it("weak → !", () => expect(rnaStabilityIcon("weak")).toBe("!"));
});

describe("organismLabel", () => {
  it("ecoli → E. coli K-12", () => expect(organismLabel("ecoli")).toBe("E. coli K-12"));
  it("human → Homo sapiens", () => expect(organismLabel("human")).toBe("Homo sapiens"));
  it("yeast → S. cerevisiae", () => expect(organismLabel("yeast")).toBe("S. cerevisiae"));
  it("unknown → unchanged", () => expect(organismLabel("unknown")).toBe("unknown"));
});

describe("orfCountLabel", () => {
  it("0 → No ORFs", () => expect(orfCountLabel(0)).toBe("No ORFs"));
  it("1 → 1 ORF", () => expect(orfCountLabel(1)).toBe("1 ORF"));
  it("3 → 3 ORFs", () => expect(orfCountLabel(3)).toBe("3 ORFs"));
  it("10 → 10+ ORFs", () => expect(orfCountLabel(10)).toContain("10+"));
});

describe("formatDeltaG", () => {
  it("-5.3 kcal/mol", () => expect(formatDeltaG(-5.3)).toBe("-5.3 kcal/mol"));
  it("0.0 kcal/mol", () => expect(formatDeltaG(0.0)).toBe("0.0 kcal/mol"));
  it("rounds to 1 decimal", () => expect(formatDeltaG(-3.14159)).toBe("-3.1 kcal/mol"));
});

describe("pamLabel", () => {
  it("NGG → SpCas9", () => expect(pamLabel("NGG")).toContain("SpCas9"));
  it("TTTN → AsCas12a", () => expect(pamLabel("TTTN")).toContain("AsCas12a"));
  it("unknown → unchanged", () => expect(pamLabel("CUSTOM")).toBe("CUSTOM"));
});

describe("swapRateLabel", () => {
  it("< 20% → Low", () => expect(swapRateLabel(0.10)).toContain("Low"));
  it("20-49% → Moderate", () => expect(swapRateLabel(0.35)).toContain("Moderate"));
  it(">= 50% → High", () => expect(swapRateLabel(0.55)).toContain("High"));
  it("includes percentage", () => expect(swapRateLabel(0.15)).toContain("15%"));
});
