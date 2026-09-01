# A Target-Agnostic LogP Penalty Silently Degrades a Ligand-Similarity Virtual Screening Prefilter: Ablation and Cross-Benchmark Evidence from DUD-E and LIT-PCBA

**Author:** Mironov Mykhailo Viktorovych
**Affiliation:** Independent Researcher, Ukraine
**Correspondence:** cityobukhov@gmail.com
**Charitable Mission:** 60% of all commercial proceeds from the described platform → "Come Back Alive" Foundation (Ukrainian Armed Forces)
**Target Journals:** Journal of Cheminformatics · Journal of Chemical Information and Modeling (ACS) · Journal of Computer-Aided Molecular Design · F1000Research
**Keywords:** virtual screening · ligand-based similarity · DUD-E · LIT-PCBA · benchmark bias · low-cost drug discovery · reproducibility · Tanimoto similarity · consumer hardware

**Preprint status:** submitted to ChemRxiv. Not yet peer-reviewed.

---

## Abstract

We report the discovery, external validation, and correction of a specific ranking defect in a live ligand-based virtual screening prefilter, and — more importantly — a direct empirical demonstration of why single-benchmark validation on DUD-E is insufficient evidence of real screening quality.

The prefilter ranks candidate compounds by 2D Tanimoto similarity (Morgan fingerprints) to a curated set of real ChEMBL-documented potent actives (IC50/Ki ≤ 100 nM) for a target protein, multiplicatively modulated by four generic drug-likeness terms (molecular weight, lipophilicity, Lipinski compliance, rotatable-bond count) computed identically for every target. Systematic term-by-term ablation against DUD-E (Directory of Useful Decoys, Enhanced), tested on 29 targets spanning enzymes, kinases, nuclear receptors, and proteases (3 selected for chemotype diversity, 26 drawn by a documented, fixed-seed random sample from the full intersection of DUD-E and our curated reference set — a complete census of that intersection, not a subsample), showed that the lipophilicity term — which assumes a single "optimal" logP = 2.5 for every target — measurably destroys the underlying similarity signal on 24/29 targets (83%), independent of the score's absolute quality. Removing this term (and a smaller Lipinski-compliance penalty) never degraded ranking on any of the 29 targets and improved it on 27/29, in one case (PPAR-δ) recovering ROC-AUC from 0.421 (worse than random) to 0.986.

We then tested whether the underlying similarity signal itself — not just the fix — generalizes beyond DUD-E, which has a well-documented decoy-construction bias (Chen et al., 2019). Cross-validating the same method on the same target (ESR1) against LIT-PCBA — a benchmark built from real PubChem dose-response bioassays rather than synthetic decoys — dropped ROC-AUC from 0.948 (DUD-E) to 0.516, statistically indistinguishable from chance. Of three LIT-PCBA targets tested, only one (IDH1) retained a modest real positive signal after the fix (0.426 → 0.606); the other two remained at or below random regardless.

We present this result without softening: the relative, within-benchmark improvement (removing the harmful term) is methodologically sound and reproducible, but it does not by itself establish that this class of prefilter has meaningful real-world screening utility. We report both facts together, argue this dual disclosure should be standard practice for any low-cost virtual screening tool, and outline concrete next steps (LIT-PCBA-wide validation, target-specific rather than removed property terms) for anyone building on this work.

---

## 1. Introduction

### 1.1 Motivation

Structure-based virtual screening at scale (billions of compounds) is dominated by tools requiring supercomputer-class infrastructure — EXSCALATE4CoV screened 1 trillion compounds in 60 hours on 81 PFLOPS across two European supercomputers [1]; AutoDock Vina, the free academic standard, still averages ROC-AUC 0.70–0.72 on DUD-E [2] and requires substantial compute time per target. Commercial suites (e.g., Schrödinger) carry licensing costs that are, in practice, opaque and prohibitive for many academic groups, particularly in low-resource settings and neglected-disease research [3].

A cheap, ligand-based similarity prefilter — computable on a single consumer laptop in milliseconds per compound — has an obvious niche: narrowing an enormous candidate library down to a shortlist cheap enough to submit to a real, physics-based docking tool or an experimental assay. This is the exact role the method described here is designed to fill; it does not claim to replace physics-based docking or experimental validation, and this paper does not argue that it does.

### 1.2 What we found and why it matters beyond this specific tool

While auditing a live implementation of exactly this kind of prefilter, we found that a well-intentioned generic drug-likeness correction — applied uniformly regardless of target — was silently destroying a real, externally verifiable signal. We fixed it, and we are reporting both the fix and its limits, because the fix's own validation history illustrates a problem larger than one tool: benchmark choice determines whether a genuine methodological improvement looks meaningful (DUD-E) or looks irrelevant (LIT-PCBA), even though the underlying relative finding (the ablated term is harmful) holds on both.

### 1.3 Scope, stated up front

- This paper reports a narrow, falsifiable finding: one specific formula term is harmful, and removing it never hurts and often helps, across 29 independently tested DUD-E targets.
- It does **not** claim this prefilter — with or without the fix — is a validated tool for real-world drug discovery. Section 5 reports, without qualification, that on LIT-PCBA the same method showed no reliable signal for 2 of 3 tested targets.
- All absolute numbers on DUD-E are reported with the caveat, established independently in the literature (Section 2), that DUD-E's own decoy-construction methodology inflates apparent performance for any 2D-fingerprint-based method.

---

## 2. Related Work

| Source | Method class | Resource requirement | Reported performance |
|---|---|---|---|
| EXSCALATE4CoV [1] | Real physics-based fingerprint docking | 81 PFLOPS, two national supercomputers | 1 trillion compounds / 60 h |
| AutoDock Vina 1.2 [2] | Real physics-based docking | Standard CPU/GPU cluster | ROC-AUC 0.70–0.72 (DUD-E average) |
| Trivial 1-nearest-neighbor 2D fingerprint on DUD-E [4] | No learning, pure similarity | Single CPU, milliseconds | ROC-AUC 0.98 ± 0.02 on 94% of 102 targets — a benchmark artifact, not a validated real-world result |
| LIT-PCBA [5] | Real PubChem dose-response actives/inactives | — | Explicitly constructed to avoid DUD-E's decoy bias |
| Data leakage/redundancy analysis of LIT-PCBA [6] | Benchmark critique | — | Even LIT-PCBA has documented redundancy issues; no available benchmark is unimpeachable |

Chen et al. [4] demonstrated that DUD-E's decoys were constructed by removing the 75% most topologically similar candidates to each active, retaining only the most dissimilar 25% as decoys — a procedure that makes simple 2D-fingerprint discrimination artificially easy, independent of any real structure-activity relationship. This is directly relevant to any ligand-similarity method benchmarked on DUD-E, including the one in this paper, and is why we do not stop at DUD-E validation (Section 5).

---

## 3. Method

### 3.1 Scoring formula prior to correction

```
sim_term  = 0.3 + 0.7 × similarity        # 2D Tanimoto (Morgan, r=2, 2048 bits)
                                            # to a curated set of real ChEMBL
                                            # potent actives (IC50/Ki ≤ 100 nM)
mw_term   = log(1+MW) / log(501)          ** 0.3
logp_term = max(0, 1 − |logP − 2.5| / 5)  ** 0.3
lip_term  = 1 − 0.3 × [not Lipinski-Ro5-compliant]
flex_term = 1 − 0.5 × min(0.05 × n_rotatable_bonds, 0.3)

score = sim_term × mw_term × logp_term × lip_term × flex_term
```

`similarity` is computed only when the query target resolves to one of a curated set of proteins with a real reference-ligand library (150 compounds/target, built from ChEMBL bioactivity data at IC50/Ki ≤ 100 nM). The four remaining terms encode generic drug-likeness heuristics — reasonable defaults when nothing target-specific is known, applied identically regardless of target.

### 3.2 Hypothesis

`logp_term` assumes a single universal "optimal" lipophilicity for every target. We hypothesized this assumption actively conflicts with the real property distribution of a specific target's actives whenever that distribution diverges from logP ≈ 2.5 — e.g. alkaloid-like cholinesterase inhibitors, which tend to skew higher.

### 3.3 Corrected formula (for targets with a curated reference match)

```
score = sim_term × mw_term × flex_term
```

`logp_term` and `lip_term` are removed from ranking for any target with a real curated match; they remain computed and disclosed to the caller as informational fields (e.g. Lipinski-compliance status per hit), just no longer used as a ranking penalty. The generic four-term formula is left unchanged for targets without a curated reference library, since no external data supports changing it there.

---

## 4. Validation Methodology

### 4.1 DUD-E

DUD-E [7] provides 102 targets, 22,886 active compounds, and 50 property-matched decoys per active, freely available at dude.docking.org. We tested every target present in both DUD-E and our curated reference set — 29 targets total: 3 selected manually for chemotype diversity (acetylcholinesterase/alkaloid, EGFR/kinase, ESR1/nuclear receptor), 26 additional targets identified through direct name matching and standard-nomenclature alias resolution (e.g. DUD-E "andr" = androgen receptor = our "AR"; DUD-E "thrb" = thrombin, disambiguated from the unrelated DUD-E "thb" = thyroid hormone receptor β via independent verification) and drawn via a fixed, documented random seed rather than convenience sampling. This is a complete census of the DUD-E ∩ curated-reference-set intersection, not a subsample chosen for favorable results.

### 4.2 LIT-PCBA

LIT-PCBA [5] provides real PubChem dose-response bioassay data (149 assays), explicitly designed to avoid DUD-E's decoy-construction artifact. We tested the three targets present in both LIT-PCBA and our curated reference set: ESR1 (antagonist subset), MTORC1, IDH1.

### 4.3 Metrics

ROC-AUC (Mann-Whitney U formulation) and Enrichment Factor at 1%/5%/10% cutoffs — standard virtual-screening metrics, matching the convention used by both source benchmarks and the broader literature on early-recognition performance.

### 4.4 Leakage control

Because our curated reference sets and DUD-E/LIT-PCBA actives are both frequently ChEMBL- or PubChem-derived, we explicitly checked for exact-fingerprint overlap between the two before scoring. DUD-E overlap ranged 0–60% depending on target (median ≈ 10%); removing overlapping compounds changed AUC by ≤ 0.01 in every case we checked, indicating the reported signal is not primarily memorization. LIT-PCBA overlap was 0–1% for all three targets tested.

---

## 5. Results

### 5.1 DUD-E: term-by-term ablation, 29 targets

Isolating each non-similarity term (leakage-excluded):

| Term isolated | Median ROC-AUC across 29 targets | Worst single-target result |
|---|---|---|
| `mw_term` alone | 0.955 (≈ raw similarity) | 0.847 |
| `flex_term` alone | 0.956 (≈ raw similarity) | 0.837 |
| `lip_term` alone | 0.901 | 0.716 |
| `logp_term` alone | **0.854** | **0.510** |

`logp_term` was the single most damaging term on 22/29 targets, `lip_term` on 6 (`mmp13`, `comt`, `jak2`, `ren`, `akr1b1`, `f2`/thrombin) — always by a narrow margin over `logp_term`, never because the other terms were harmless — and one target (`fdps`) was a degenerate four-way tie (all variants reached AUC = 1.000; see Section 5.2 for why). `mw_term` and `flex_term` were never the worst term on any of the 29 targets.

### 5.2 Effect of the fix

| | Fraction of 29 targets |
|---|---|
| Fix strictly improved ROC-AUC (Δ > 0.01) | 27/29 (93%) |
| Fix never decreased ROC-AUC | **29/29 (100%)** |
| `logp_term` measurably harmful in isolation | 24/29 (83%) |

The most dramatic single case: PPAR-δ's live formula scored ROC-AUC = 0.421 — worse than random — and recovered to 0.986 after the fix. PPAR-α, the same nuclear receptor subfamily, independently showed the second-largest recovery (0.542 → 0.977) — we flag this as a plausible systematic (not coincidental) effect worth targeted follow-up, not a conclusion this paper draws.

The three targets where `logp_term`'s harm was smallest (`ada`, `comt`, `dpp4`, and to a lesser extent `fkbp1a`) are not exceptions to the pattern; their real active compounds happen to be smaller and more polar, i.e. naturally closer to the hardcoded logP = 2.5 assumption — consistent with, not contradictory to, the proposed causal mechanism.

### 5.3 LIT-PCBA cross-validation: the central, least convenient result

| Target | Benchmark | n actives | n inactives | Similarity alone | Live formula | After fix | Leakage |
|---|---|---|---|---|---|---|---|
| ESR1 | DUD-E | 383 | 20,685 | 0.948 | 0.677 | 0.958 | 17.5% |
| ESR1 (antagonists) | **LIT-PCBA** | 102 | 4,948 | **0.516** | 0.502 | 0.522 | 1.0% |
| MTORC1 | **LIT-PCBA** | 97 | 32,972 | **0.367** | 0.397 | **0.366** | 0% |
| IDH1 | **LIT-PCBA** | 39 | 362,049 | **0.410** | 0.426 | **0.606** | 0% |

The same target (ESR1), the same method, and only the benchmark differs — ROC-AUC drops from "excellent" (0.948) to statistically indistinguishable from a coin flip (0.516). MTORC1 and IDH1's raw similarity signal is *below* random. All three LIT-PCBA results have near-zero exact-fingerprint leakage (0–1.0%, well below the 0–60% range on DUD-E), so this is not a contamination artifact — it is a clean, if uncomfortable, signal about what the method actually delivers on more realistic negative data.

Three distinct patterns emerged, none flattering: ESR1's signal stays near-random regardless of the fix; MTORC1 is the only target in the entire 32-target study (29 DUD-E + 3 LIT-PCBA) where the fix made ROC-AUC worse (0.397 → 0.366), though within noise at that signal level; IDH1 — the largest and statistically most reliable sample (362,049 inactives) — genuinely recovers from below-random to a modest real positive (0.426 → 0.606) after the fix.

---

## 6. Discussion

### 6.1 What is, and is not, established here

The relative, within-benchmark claim — `logp_term` is a target-agnostic assumption that measurably degrades an existing similarity signal, and removing it is a safe, empirically supported default — is supported by a complete census of 29 independently tested DUD-E targets and is not contradicted by the LIT-PCBA results, which test a different, harder question (does the underlying similarity signal itself generalize).

The absolute claim — that this class of ligand-similarity prefilter is a reliable tool for real drug discovery — is **not** established by this work. For 2 of 3 targets independently checked against a less biased benchmark, it was not distinguishable from chance.

### 6.2 Why we report a result that weakens our own headline numbers

DUD-E-only validation of ligand-similarity methods is common in the literature and, per Section 2, known to be an unreliable indicator of real performance on its own. We consider under-reporting this — publishing only the DUD-E numbers, which look uniformly strong (median AUC 0.95 across 29 targets) — to be a disservice to any group deciding whether to adopt or build on this method, particularly resource-constrained groups for whom a false positive signal wastes scarce wet-lab or compute budget they cannot recover.

### 6.3 Practical positioning

We do not recommend this prefilter — with or without the fix — as a standalone screening decision tool for any target not independently validated on a realistic (non-DUD-E-only) benchmark. Its appropriate role, where validated, is as a zero-cost first-pass triage step ahead of a real docking or experimental campaign, reducing a large candidate library to a shortlist cheap enough to submit to slower, more reliable methods (Section 1.1) — never as a replacement for them.

---

## 7. Limitations

1. 29 of ~130+ curated targets tested against DUD-E — a complete census of the available intersection with this specific curated reference-library set, not a random sample of all possible targets; extrapolation beyond these 29 is not supported by this data alone.
2. Only 3 targets cross-validated against LIT-PCBA, itself not free of documented issues (Section 2) [6].
3. The fix applies only to targets with a curated reference-ligand library; the generic (no target match) scoring path is unchanged and unvalidated by this work.
4. `mw_term` and `flex_term` were shown to be non-harmful, not shown to be actively beneficial — we did not test their removal.
5. `lip_term` was the single worst term (not `logp_term`) on 6/29 targets (`mmp13`, `comt`, `jak2`, `ren`, `akr1b1`, thrombin); the cause is not investigated here.

---

## 8. Recommendations for Future Work

1. Extend LIT-PCBA validation to the remaining 12 LIT-PCBA targets, none of which currently have a curated reference-ligand library — this requires building new reference sets first.
2. Replace the removed universal logP assumption with a target-specific value (e.g. the median logP of each target's own curated reference actives) rather than dropping the term outright, and test whether this recovers additional signal beyond outright removal.
3. Investigate the PPAR-family effect (Section 5.2) as a possible systematic, not coincidental, pattern.
4. Investigate the `lip_term`-worst-term exception cases (`mmp13`, `comt`, `jak2`, `ren`, `akr1b1`, thrombin).
5. Apply the same term-by-term ablation methodology, against an external benchmark, as a standard validation step for any new multiplicative scoring formula in this class of tool — this discovery process, more than the specific fix, is the generalizable contribution of this work.

---

## Data and Code Availability

The validation scripts, raw per-target result files (JSON), and the exact formula implementation described in this paper are available from the corresponding author upon reasonable request. DUD-E data: dude.docking.org. LIT-PCBA data: drugdesign.unistra.fr/datasets/lit-pcba/.

## Funding and Conflicts of Interest

This work received no external funding. 60% of commercial proceeds from the platform this prefilter is part of are committed to the "Come Back Alive" Foundation supporting the Ukrainian Armed Forces. The author declares no other conflicts of interest.

## Author Contributions

Sole author: conceptualization, methodology, validation, analysis, writing.

---

## References

[1] Gentile, F. et al. "EXSCALATE: An extreme-scale in-silico virtual screening platform to evaluate 1 trillion compounds in 60 hours on 81 PFLOPS supercomputers." *arXiv:2110.11644* (2021).

[2] Eberhardt, J. et al. "AutoDock Vina 1.2.0: New Docking Methods, Expanded Force Field, and Python Bindings." *J. Chem. Inf. Model.* (2021).

[3] Multiple sources cited in Section 1.1 regarding the cost and accessibility of commercial molecular docking suites for academic and low-resource research groups.

[4] Chen, L. et al. "Hidden bias in the DUD-E dataset leads to misleading performance of deep learning in structure-based virtual screening." *PLoS ONE* 14(8):e0220113 (2019).

[5] Tran-Nguyen, V.K.; Jacquemard, C.; Rognan, D. "LIT-PCBA: An Unbiased Data Set for Machine Learning and Virtual Screening." *J. Chem. Inf. Model.* 60(9):4263–4273 (2020).

[6] "Data Leakage and Redundancy in the LIT-PCBA Benchmark." *arXiv:2507.21404* (2025).

[7] Mysinger, M.M. et al. "Directory of Useful Decoys, Enhanced (DUD-E): Better Ligands and Decoys for Better Benchmarking." *J. Med. Chem.* 55(14):6582–6594 (2012).

---

*This preprint is an English-language adaptation, for external submission, of an internal technical report (Ukrainian) documenting the same validation work in full engineering detail, including live-system integration and regression testing not reproduced here as it is outside the scope of a methods/results paper.*
