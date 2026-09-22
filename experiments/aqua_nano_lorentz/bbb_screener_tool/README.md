# BBB Screener

Train your own blood-brain-barrier permeability classifier from scratch,
on your own laptop — no GPU, no cloud account, no payment, about 5 minutes
end to end.

## For whom

For anyone who wants a real, working compound-screening model but doesn't
have a GPU cluster or a cloud budget: students, small academic labs,
independent researchers. This is not the most accurate BBB classifier
that exists (see "Honest numbers" below) — it is one you can fully
retrain, inspect, and own on hardware you already have.

## What it predicts

Given a molecule's SMILES string, the model estimates the probability
that it crosses the blood–brain barrier (BBB+ vs BBB-) — a standard early
question in CNS drug discovery and in ruling *out* CNS exposure for
non-CNS drugs.

## Honest numbers

Trained and evaluated on the real, public **B3DB** dataset (Meyer et al.,
*Scientific Data* 2021 — [github.com/theochem/B3DB](https://github.com/theochem/B3DB)),
7539 real compounds after RDKit parsing, 6031 for training / 1508 held
out and never seen during training.

| | Holdout ROC-AUC | Holdout accuracy | Training compute |
|---|---:|---:|---|
| **This tool** (default, 1 model) | **0.927** | 0.857 | ~5 min, one CPU core, no GPU |
| **This tool** (`--ensemble 2`) | **0.933** | 0.869 | ~10 min, one CPU core, no GPU |
| Reference: sklearn RandomForest on 2048-bit Morgan fingerprints | ~0.959 | ~0.892 | full sklearn + fingerprinting pipeline |

**This tool is not the most accurate option available.** It trades some
accuracy for something the reference pipeline doesn't offer: you can
retrain it from zero, on your own machine, in the time it takes to get
coffee, and understand every line of what it's doing. If you need the
best possible accuracy and already have the RandomForest/fingerprinting
pipeline running, use that instead.

**Ensembling (`--ensemble N`, N=2-5):** trains N independently-initialized
models and averages their predictions — a standard variance-reduction
technique (the same idea a RandomForest itself relies on). Measured live
(RESULTS.md Part 27, K-391): almost the entire real gain arrives at
**2 members** (+0.0063 ROC-AUC over a single model); going to 5 or 10
members buys nothing further (0.9328-0.9353, no clear trend). `--ensemble
2` is the only value worth the extra ~5 minutes; higher values are
offered for completeness, not because they measurably help.

Two sanity-checked, textbook examples (not cherry-picked beyond being
well-known): caffeine (well-documented CNS penetrant) scores 0.72
(BBB+); mannitol (used clinically specifically *because* it does not
cross the intact BBB) scores 0.17 (BBB-).

## System requirements

| | Minimum |
|---|---|
| Python | 3.9+ |
| RAM | ~1 GB free during training |
| GPU | not required (CPU-only by default; will use CUDA automatically if `torch.cuda.is_available()`) |
| Disk | ~5 MB for the downloaded B3DB dataset, negligible for the trained weights |
| Internet | only for the one-time B3DB dataset download (first run) |

## Files

| File | Purpose |
|---|---|
| `train_bbb_screener.py` | Trains the model from scratch, saves weights to `bbb_screener_weights.pt` |
| `predict_smiles.py` | Loads trained weights, screens new SMILES strings |
| `requirements.txt` | `torch`, `rdkit` |
| `../colab/aqua_lorentz_pytorch.py` | The model itself (imported, not duplicated) |
| `../colab/prepare_b3db_pytorch.py` | Real-data loading + feature extraction (imported, not duplicated) |

## Quickstart

```bash
pip install -r requirements.txt
python train_bbb_screener.py
```

Expected console output (abbreviated, real numbers from a real run):

```
BBB Screener -- training on cpu (torch 2.13.0+cpu)
  n_train=6031  n_holdout=1508  seq_len=3  epochs=4000  l2=0.05
[data] ready in 134.7s (train=(6031, 3, 64), holdout=(1508, 3, 64))
Epoch 4000 | train_bce=0.26444 | holdout_bce=0.32118 | holdout_auc=0.9268

[done] trained in 148.4s, best epoch 3962/4000
[result] HONEST holdout metrics (never seen during training):
           accuracy = 0.8568
           roc_auc  = 0.9270
[saved] weights + config -> bbb_screener_weights.pt
```

Then screen your own compounds:

```bash
python predict_smiles.py "CN1C=NC2=C1C(=O)N(C(=O)N2C)C"
#   CN1C=NC2=C1C(=O)N(C(=O)N2C)C             -> p(BBB+)=0.722  BBB+ (likely crosses)

python predict_smiles.py --file my_compounds.smi   # one SMILES per line
```

Or train the 2-model ensemble for the accuracy bump above (real console
output from a real run):

```bash
python train_bbb_screener.py --ensemble 2
# ...
# [ensemble] 2 members: solo AUCs = [0.927, 0.9229]
# [result] HONEST holdout metrics (never seen during training):
#            accuracy = 0.8694
#            roc_auc  = 0.9333

python predict_smiles.py "CN1C=NC2=C1C(=O)N(C(=O)N2C)C"
#   CN1C=NC2=C1C(=O)N(C(=O)N2C)C  -> p(BBB+)=0.857  BBB+ (likely crosses) (members: [0.722, 0.992])
```

## How it works (for the curious)

A ~12,000-parameter attention model over hyperbolic (Lorentz-space)
token embeddings — not a transformer, no pretraining, no fingerprint
library. Each molecule becomes 3 tokens of 64 real RDKit physicochemical
descriptors each (189 real chemical features total, no hashing/bitwise
tricks); attention runs in Minkowski space (`-q0·k0 + Σqi·ki` instead of
the usual dot product) with a distance-based Taylor-series softmax
approximation instead of `exp()`. Trained with plain Adam + backprop.
We measured, on the same architecture and the same data, that turning
attention off (forcing it to a pure linear baseline) costs about 0.008
ROC-AUC — real, if modest, evidence the attention mechanism is doing
something, not just adding parameters.

Full derivation, ablations, and the Rust CPU-optimized original this was
ported from: see `../RESULTS.md` (Parts 8-24) and
`../src/lib.rs` if you want to read the reference implementation.

## Limitations — read before using the output for anything real

- **This is a research screening tool, not a clinical, regulatory, or
  diagnostic instrument.** It does not replace pharmacokinetic assays,
  regulatory ADMET studies, or clinical judgment.
- **Accuracy ceiling is real and measured (~0.93 ROC-AUC), not perfect.**
  Roughly 1 in 7 compounds will be misclassified at the default
  threshold — treat output as a triage signal, not a verdict.
- **Trained only on B3DB's real compound distribution.** Predictions on
  molecule classes very different from B3DB's coverage (very large
  biologics, unusual charge states, etc.) are extrapolation, not
  interpolation — expect lower reliability there.
- The z-score normalization statistics are recomputed from the same
  public B3DB scan every time `predict_smiles.py` runs (for correctness,
  not for speed) — the first prediction after training still takes ~2
  minutes even though inference itself is instant.

## License

Not yet decided by the project — ask before redistributing beyond your
own use. (A permissive license such as MIT would be a natural fit for a
tool like this; that decision belongs to the project's owner, not to
this README.)
