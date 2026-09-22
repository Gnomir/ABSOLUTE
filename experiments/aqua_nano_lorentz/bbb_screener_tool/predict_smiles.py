#!/usr/bin/env python
"""BBB Screener -- screen new compounds with your trained model.

USAGE:
    python train_bbb_screener.py                          # train first (~3 min on CPU)
    python predict_smiles.py "CN1CCC[C@H]1c1cccnc1"        # nicotine
    python predict_smiles.py --file my_compounds.smi       # one SMILES per line

Prints a BBB+ probability (0-1) per compound: higher = more likely to
cross the blood-brain barrier, per the model's real, measured accuracy
(holdout ROC-AUC ~0.93 -- see README.md; this is a research screening
signal, not a clinical or regulatory determination).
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
    print(f"[model] {weights_path} (seq_len={seq_len}, "
          f"holdout roc_auc={ckpt['holdout_metrics']['roc_auc']:.4f} at training time)")

    model = LorentzNanoAttention(seq_len=seq_len, num_labels=1)
    model.load_state_dict(ckpt["state_dict"])
    model.eval()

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
            prob = torch.sigmoid(model(x)).item()
        verdict = "BBB+ (likely crosses)" if prob >= 0.5 else "BBB- (likely does not cross)"
        print(f"  {smi[:40]:40s} -> p(BBB+)={prob:.3f}  {verdict}")


if __name__ == "__main__":
    main()
