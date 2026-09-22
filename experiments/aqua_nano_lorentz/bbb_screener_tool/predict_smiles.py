#!/usr/bin/env python
"""BBB Screener -- screen new compounds with your trained model.

USAGE:
    python train_bbb_screener.py                          # train first (~3 min on CPU)
    python predict_smiles.py "CN1CCC[C@H]1c1cccnc1"        # nicotine
    python predict_smiles.py --file my_compounds.smi       # one SMILES per line

Prints a BBB+ probability (0-1) per compound: higher = more likely to
cross the blood-brain barrier, per the model's real, measured accuracy
(holdout ROC-AUC ~0.93, ~0.933 if trained with --ensemble 2 -- see
README.md; this is a research screening signal, not a clinical or
regulatory determination). Works with weights from either
`train_bbb_screener.py` (single model) or `--ensemble N` (averages each
member's probability, same method as RESULTS.md Part 26/27).
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "colab"))

import torch

from aqua_lorentz_pytorch import LorentzNanoAttention
from prepare_b3db_pytorch import compute_normalization_stats, smiles_to_tensor


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("smiles", nargs="*", help="one or more SMILES strings")
    p.add_argument("--file", help="path to a file with one SMILES per line")
    p.add_argument("--weights", default="bbb_screener_weights.pt", help="trained weights (default: ./bbb_screener_weights.pt)")
    args = p.parse_args()

    smiles_list = list(args.smiles)
    if args.file:
        smiles_list += [ln.strip() for ln in Path(args.file).read_text(encoding="utf-8").splitlines() if ln.strip()]
    if not smiles_list:
        p.error("no SMILES given -- pass one or more, or --file")

    weights_path = Path(args.weights)
    if not weights_path.exists():
        sys.exit(f"[error] {weights_path} not found -- run train_bbb_screener.py first")

    ckpt = torch.load(weights_path, map_location="cpu", weights_only=False)
    seq_len = ckpt["seq_len"]
    # "state_dicts" (list, always) is the current format; "state_dict"
    # (singular) is kept readable for weights saved before the ensemble
    # option was added -- wrapped in a list so the rest of this script
    # doesn't need two code paths.
    state_dicts = ckpt["state_dicts"] if "state_dicts" in ckpt else [ckpt["state_dict"]]
    n_members = len(state_dicts)
    print(f"[model] {weights_path} (seq_len={seq_len}, {n_members} member(s), "
          f"holdout roc_auc={ckpt['holdout_metrics']['roc_auc']:.4f} at training time)")

    models = []
    for sd in state_dicts:
        m = LorentzNanoAttention(seq_len=seq_len, num_labels=1)
        m.load_state_dict(sd)
        m.eval()
        models.append(m)

    print("[prep] computing normalization statistics from the real B3DB training set "
          "(same as training -- required for a correct z-score)...")
    names, means, stdevs = compute_normalization_stats(seq_len=seq_len)

    print()
    for smi in smiles_list:
        try:
            x = smiles_to_tensor(smi, seq_len, names, means, stdevs)
        except ValueError as exc:
            print(f"  {smi[:40]:40s} -> SKIPPED ({exc})")
            continue
        with torch.no_grad():
            # Ensemble = mean of each member's sigmoid probability (same
            # method as RESULTS.md Part 26/27, K-390/K-391) -- for
            # n_members=1 this is just that one model's probability.
            probs = [torch.sigmoid(m(x)).item() for m in models]
            prob = sum(probs) / len(probs)
        verdict = "BBB+ (likely crosses)" if prob >= 0.5 else "BBB- (likely does not cross)"
        detail = f" (members: {[round(p, 3) for p in probs]})" if n_members > 1 else ""
        print(f"  {smi[:40]:40s} -> p(BBB+)={prob:.3f}  {verdict}{detail}")


if __name__ == "__main__":
    main()
