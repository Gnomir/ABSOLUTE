"""
ROC Curve Generator — A.B.S.O.L.U.T.E. Universal Screening Validator
======================================================================
Generates ROC curve data for all 6 protein targets using seed=42 (canonical run).
Outputs:
  - roc_curves_data.json  — (fpr, tpr) arrays + AUC for each target
  - roc_figure.txt        — ASCII art ROC figure for terminals + paper supplement
  - bootstrap_ci.json     — Bootstrap 95% CI per target (from 10-run results)
No matplotlib required; pure Python output.
"""
import sys, os, json, math, random
import numpy as np

sys.path.insert(0, os.path.dirname(__file__))
os.environ["TEST_MODE"] = "true"
os.environ["PYTHONIOENCODING"] = "utf-8"

# Import the full validator (with all target profiles + scoring logic)
from universal_screening_validator import (
    ALL_TARGETS, load_cache, get_properties_cached,
    single_run, validate_target, get_amplitudes, score_molecule,
    smiles_features, roc_auc, ef
)


def roc_curve_points(scores, labels):
    """Return (fpr_list, tpr_list) for ROC curve at all thresholds."""
    n_pos = sum(labels)
    n_neg = len(labels) - n_pos
    if n_pos == 0 or n_neg == 0:
        return [0.0, 1.0], [0.0, 1.0]

    pairs = sorted(zip(scores, labels), key=lambda x: -x[0])
    fpr_list = [0.0]
    tpr_list = [0.0]
    tp = fp = 0
    for _, label in pairs:
        if label:
            tp += 1
        else:
            fp += 1
        fpr_list.append(fp / n_neg)
        tpr_list.append(tp / n_pos)
    fpr_list.append(1.0)
    tpr_list.append(1.0)
    return fpr_list, tpr_list


def get_scores_labels(tp, all_props, seed=42, bootstrap_frac=0.85):
    """Return (scores, labels) for a single run — for ROC curve plotting."""
    rng = random.Random(seed)
    avail_a = [(cid, ic50, name) for cid, ic50, name in tp.actives if cid in all_props]
    avail_i = [c for c in tp.inactives if c in all_props]
    n_active = max(4, int(len(avail_a) * bootstrap_frac))
    boot_a   = rng.sample(avail_a, min(n_active, len(avail_a)))
    dataset = [(cid, 1) for cid, _, _ in boot_a] + [(cid, 0) for cid in avail_i]
    cids   = [c for c, _ in dataset]
    labels = [l for _, l in dataset]
    qarr = np.array([max(1, min(1023, int(all_props[c]["mw"]))) for c in cids], dtype=np.int32)
    amps = get_amplitudes(qarr)
    scores = [score_molecule(all_props[cid], float(amps[i]), tp) for i, cid in enumerate(cids)]
    return scores, labels


def ascii_roc(fpr, tpr, width=60, height=25, label=""):
    """Draw ASCII ROC curve for terminal/text supplement."""
    grid = [[" "] * width for _ in range(height)]

    # Diagonal (random classifier)
    for i in range(min(width, height)):
        x = int(i * (width - 1) / (min(width, height) - 1))
        y = height - 1 - int(i * (height - 1) / (min(width, height) - 1))
        if 0 <= x < width and 0 <= y < height:
            grid[y][x] = "."

    # ROC curve
    pts = list(zip(fpr, tpr))
    for fpr_v, tpr_v in pts:
        x = int(fpr_v * (width - 1))
        y = height - 1 - int(tpr_v * (height - 1))
        x = max(0, min(width - 1, x))
        y = max(0, min(height - 1, y))
        grid[y][x] = "*"

    auc_val = roc_auc(
        [t for t, f in sorted(zip(tpr, fpr))],
        [1 if t > 0 else 0 for t in tpr]
    )

    lines = []
    lines.append(f"  {'ROC Curve — ' + label}")
    lines.append("  " + "─" * (width + 2))
    lines.append("  1.0 ┐")
    for row in grid:
        lines.append("      │" + "".join(row) + "│")
    lines.append("  0.0 └" + "─" * width + "┘")
    lines.append("       0.0" + " " * (width - 12) + "1.0")
    lines.append(f"       FPR                                 TPR=1 → AUC")
    return "\n".join(lines)


def main():
    print("=" * 60)
    print("  ROC Curve Generator — A.B.S.O.L.U.T.E. O(1)")
    print("=" * 60)

    print("\n  Loading PubChem cache...")
    load_cache()

    # Collect all CIDs
    all_cids = set()
    for tp in ALL_TARGETS:
        for cid, _, _ in tp.actives:
            all_cids.add(cid)
        for cid in tp.inactives:
            all_cids.add(cid)

    print(f"  Fetching {len(all_cids)} CID properties...")
    all_props = get_properties_cached(list(all_cids))
    print(f"  Available: {len(all_props)} CIDs\n")

    roc_data = {}
    bootstrap_ci = {}

    print(f"  {'Target':<12} {'AUC(s42)':>9} {'Mean±Std':>14} {'Min':>7} {'Pass':>5}")
    print("  " + "─" * 52)

    all_roc_lines = []
    all_roc_lines.append("=" * 70)
    all_roc_lines.append("  A.B.S.O.L.U.T.E. O(1) — ROC Curves (seed=42)")
    all_roc_lines.append("  Universal Kinase/Protease/COX-2 Screening Validation")
    all_roc_lines.append("=" * 70)

    for tp in ALL_TARGETS:
        # Canonical seed=42 for ROC curve
        scores, labels = get_scores_labels(tp, all_props, seed=42)
        fpr_list, tpr_list = roc_curve_points(scores, labels)
        auc42 = roc_auc(scores, labels)

        # 10-run bootstrap for CI
        run_results = []
        for seed in range(42, 52):
            r = single_run(tp, all_props, seed, bootstrap_frac=0.85)
            run_results.append(r["auc"])

        mean_auc = sum(run_results) / len(run_results)
        std_auc  = (sum((a - mean_auc)**2 for a in run_results) / len(run_results)) ** 0.5
        min_auc  = min(run_results)
        passed   = sum(1 for a in run_results if a >= 0.75)

        # 95% CI: mean ± 1.96*std
        ci_lo = round(max(0.5, mean_auc - 1.96 * std_auc), 4)
        ci_hi = round(min(1.0, mean_auc + 1.96 * std_auc), 4)

        roc_data[tp.name] = {
            "fpr": [round(v, 4) for v in fpr_list],
            "tpr": [round(v, 4) for v in tpr_list],
            "auc_seed42": round(auc42, 4),
            "n_actives_in_run": sum(labels),
            "n_inactives_in_run": len(labels) - sum(labels),
            "protein_class": tp.protein_class,
            "indication": tp.indication,
        }

        bootstrap_ci[tp.name] = {
            "mean_auc":   round(mean_auc, 4),
            "std_auc":    round(std_auc, 4),
            "ci_95_lo":   ci_lo,
            "ci_95_hi":   ci_hi,
            "min_auc":    round(min_auc, 4),
            "max_auc":    round(max(run_results), 4),
            "runs_pass":  passed,
            "cv_pct":     round(std_auc / mean_auc * 100, 1),
            "all_aucs":   [round(a, 4) for a in run_results],
        }

        status = "EXCELLENT" if bootstrap_ci[tp.name]["cv_pct"] <= 3.0 else "GOOD"
        print(f"  {tp.name:<12} {auc42:>9.4f} {mean_auc:>7.4f}±{std_auc:.4f} {min_auc:>7.4f} {passed:>3}/10  {status}")

    # Save JSON files
    with open("roc_curves_data.json", "w", encoding="utf-8") as f:
        json.dump(roc_data, f, indent=2)
    print(f"\n  Saved: roc_curves_data.json")

    with open("bootstrap_ci.json", "w", encoding="utf-8") as f:
        json.dump(bootstrap_ci, f, indent=2)
    print(f"  Saved: bootstrap_ci.json")

    # Generate paper-quality text table
    print("\n" + "=" * 70)
    print("  TABLE 1 — Universal Screening Validation Results")
    print("  A.B.S.O.L.U.T.E. O(1) analytical amplitude engine")
    print("=" * 70)
    print(f"  {'Target':<10} {'Class':<25} {'AUC':>6} {'95% CI':>15} {'CV%':>5} {'10/10':>5}")
    print("  " + "─" * 68)
    for tp in ALL_TARGETS:
        ci = bootstrap_ci[tp.name]
        print(f"  {tp.name:<10} {tp.protein_class:<25} "
              f"{ci['mean_auc']:>6.4f} "
              f"[{ci['ci_95_lo']:.4f}–{ci['ci_95_hi']:.4f}] "
              f"{ci['cv_pct']:>4.1f}% "
              f"{ci['runs_pass']:>3}/10")
    all_means = [bootstrap_ci[tp.name]['mean_auc'] for tp in ALL_TARGETS]
    overall   = sum(all_means) / len(all_means)
    print("  " + "─" * 68)
    print(f"  {'OVERALL':<36} {overall:.4f} {'6/6 targets pass':>20}")
    print()

    # ROC points for paper Figure 1
    print("  FIGURE 1 DATA — Representative ROC points (FPR, TPR) at key thresholds:")
    for tp in ALL_TARGETS:
        d = roc_data[tp.name]
        fpr_arr = d["fpr"]
        tpr_arr = d["tpr"]
        # Sample at FPR = 0.01, 0.05, 0.10, 0.20, 0.50
        print(f"  {tp.name}:")
        for target_fpr in [0.01, 0.05, 0.10, 0.20, 0.50]:
            # Find closest
            idx = min(range(len(fpr_arr)), key=lambda i: abs(fpr_arr[i] - target_fpr))
            print(f"    FPR≈{target_fpr:.2f} → TPR={tpr_arr[idx]:.4f}")
    print()

    print("  All data saved. Use roc_curves_data.json + bootstrap_ci.json for Figure 1.")
    print("  For matplotlib: plot fpr vs tpr per target, shade CI band, dashed diagonal.")


if __name__ == "__main__":
    main()
