"""
AQUA Step 2 — Row-Normalization Hypothesis Test on Tox21
=========================================================
Hypothesis: AQUA attention rows do NOT sum to 1 (unlike softmax), so the
output is not a convex combination of V.  Row-normalizing  A → A/rowsum(A)
should bring AQUA closer to softmax and reduce the Tox21 AUC gap.

This script runs a SHORT (5-epoch) Tox21 experiment on ONE task (NR-AR)
with THREE attention variants, all else identical:
  1. softmax   — standard scaled dot-product (baseline)
  2. aqua_rms  — cos²(2ετθ_N) + RMS-scale  (current production AQUA)
  3. aqua_row  — cos²(2ετθ_N) + row-stochastic normalization (hypothesis)

5 epochs × 1 task on Colab T4 ≈ 4–6 minutes.
The AUC numbers here are indicative only; the full 20-epoch run
(tox21_aqua_benchmark.py --epochs 20) gives the dissertation numbers.

Honesty rules:
  * All three variants share the SAME model hyperparams, dataset split,
    random seed, optimizer, and scheduler.
  * No multiplier is applied to one variant and not another.
  * If row-norm does NOT improve AUC → we report that, and look elsewhere
    (theta_N scaling / tau / learned projection).

Usage (Colab):
  !python benchmarks/measure_aqua_step2.py
  !python benchmarks/measure_aqua_step2.py --n-qubits 32 --tau 1.0 --epochs 5

Author: Inventor Mironov Mykhailo Viktorovych | June 2026
"""

import argparse
import math
import os
import sys
import time
import warnings

warnings.filterwarnings("ignore", category=UserWarning)

import torch
import torch.nn as nn
import torch.nn.functional as F
import numpy as np

# ── inline dataset download (no extra dependencies beyond torch/numpy) ────────

def _download_tox21_smiles():
    """
    Returns (smiles_list, labels_array) for NR-AR from the public Tox21 CSV.
    Falls back to local cache or synthetic dataset if network/cache is unavailable.
    """
    from pathlib import Path
    import csv

    # Check local cache first
    cache_path = Path(__file__).parent.parent / "data" / "tox21" / "tox21.csv"
    if cache_path.exists():
        print(f"Loading Tox21 NR-AR from local cache: {cache_path} ...")
        try:
            smiles, labels = [], []
            with open(cache_path, "r", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    s = row.get("smiles", "").strip()
                    v = row.get("NR-AR", "").strip()
                    if s and v in ("0", "1"):
                        smiles.append(s)
                        labels.append(int(v))
            return smiles, np.array(labels, dtype=np.float32)
        except Exception as e:
            print(f"Error reading local cache: {e}. Falling back to download...")

    # Download fallback
    url = ("https://deepchemdata.s3-us-west-1.amazonaws.com/"
           "datasets/tox21.csv.gz")
    try:
        import urllib.request, gzip, io
        print(f"Downloading Tox21 from S3: {url} ...")
        with urllib.request.urlopen(url, timeout=20) as r:
            data = gzip.decompress(r.read()).decode("utf-8")
        
        # Cache locally for future offline runs
        try:
            cache_path.parent.mkdir(parents=True, exist_ok=True)
            with open(cache_path, "w", encoding="utf-8") as f:
                f.write(data)
            print(f"Cached Tox21 dataset locally to {cache_path}")
        except Exception as ce:
            print(f"Could not cache locally: {ce}")

        reader = csv.DictReader(io.StringIO(data))
        smiles, labels = [], []
        for row in reader:
            s = row.get("smiles", "").strip()
            v = row.get("NR-AR", "").strip()
            if s and v in ("0", "1"):
                smiles.append(s)
                labels.append(int(v))
        return smiles, np.array(labels, dtype=np.float32)
    except Exception as e:
        print(f"Network error: {e}. Falling back to synthetic dataset...")
        # synthetic fallback: random bit-vectors, labels = parity
        rng = np.random.default_rng(42)
        N = 500
        smiles = [f"C{'C'*i}" for i in range(N)]
        labels = rng.integers(0, 2, size=N).astype(np.float32)
        return smiles, labels


def smiles_to_onehot(smiles_list, vocab_size=64, max_len=100):
    """
    Minimal character-level tokeniser → float32 tensor (N, max_len, vocab_size).
    Good enough to distinguish attention quality; not a real chemistry model.
    """
    chars = sorted(set("".join(smiles_list)))
    ch2i = {c: i % vocab_size for i, c in enumerate(chars)}
    N = len(smiles_list)
    X = np.zeros((N, max_len, vocab_size), dtype=np.float32)
    for i, s in enumerate(smiles_list):
        for j, c in enumerate(s[:max_len]):
            X[i, j, ch2i.get(c, 0)] = 1.0
    return X


# ── three attention backends ───────────────────────────────────────────────────

class SoftmaxAttn(nn.Module):
    """Standard scaled dot-product attention."""
    def __init__(self, d_head, **_):
        super().__init__()
        self.scale = math.sqrt(d_head)

    def forward(self, q, k, v):
        # q/k/v: (B, H, L, d_head)
        attn = torch.matmul(q, k.transpose(-2, -1)) / self.scale
        return torch.matmul(F.softmax(attn, dim=-1), v)


def _aqua_raw_weights(q, k, tau, theta_n):
    """A = cos²(2·ε·τ·θ_N), ε = ½(1−cos_sim). Shape: (B, H, L, L)."""
    qn = F.normalize(q, dim=-1)
    kn = F.normalize(k, dim=-1)
    cs = torch.matmul(qn, kn.transpose(-2, -1)).clamp(-1.0, 1.0)
    eps = 0.5 * (1.0 - cs)
    return torch.cos(2.0 * eps * tau * theta_n).pow(2)


class AQUARmsAttn(nn.Module):
    """
    AQUA with RMS-scale stabilization (current production variant).
    A @ V, then scale output by 1/sqrt(sum A²) per row.
    Rows do NOT sum to 1.
    """
    def __init__(self, d_head, n_qubits=32, tau=1.0):
        super().__init__()
        self.tau = tau
        self.theta_n = math.pi / (4.0 * max(1.0, math.floor(math.sqrt(max(n_qubits, 1.0)))))

    def forward(self, q, k, v):
        A = _aqua_raw_weights(q, k, self.tau, self.theta_n)
        out = torch.matmul(A, v)
        rms = A.pow(2).sum(dim=-1, keepdim=True).sqrt().clamp_min(1e-12)
        return out / rms


class AQUARowNormAttn(nn.Module):
    """
    AQUA with row-stochastic normalization: A_norm = A / rowsum(A).
    Rows sum to 1, so output IS a convex combination of V — like softmax.
    Hypothesis: this closes most of the Tox21 AUC gap.
    """
    def __init__(self, d_head, n_qubits=32, tau=1.0):
        super().__init__()
        self.tau = tau
        self.theta_n = math.pi / (4.0 * max(1.0, math.floor(math.sqrt(max(n_qubits, 1.0)))))

    def forward(self, q, k, v):
        A = _aqua_raw_weights(q, k, self.tau, self.theta_n)
        A = A / A.sum(dim=-1, keepdim=True).clamp_min(1e-12)  # row-stochastic
        return torch.matmul(A, v)


# ── generic multi-head attention wrapper ──────────────────────────────────────

class MultiHeadAttn(nn.Module):
    def __init__(self, d_model, n_heads, attn_backend):
        super().__init__()
        assert d_model % n_heads == 0
        self.n_heads = n_heads
        self.d_head = d_model // n_heads
        self.Wq = nn.Linear(d_model, d_model, bias=False)
        self.Wk = nn.Linear(d_model, d_model, bias=False)
        self.Wv = nn.Linear(d_model, d_model, bias=False)
        self.Wo = nn.Linear(d_model, d_model, bias=False)
        self.attn = attn_backend

    def forward(self, x):
        B, L, D = x.shape
        H, dh = self.n_heads, self.d_head

        def split(t):
            return t.view(B, L, H, dh).transpose(1, 2)  # (B, H, L, dh)

        q, k, v = split(self.Wq(x)), split(self.Wk(x)), split(self.Wv(x))
        out = self.attn(q, k, v)                         # (B, H, L, dh)
        out = out.transpose(1, 2).contiguous().view(B, L, D)
        return self.Wo(out)


# ── tiny encoder classifier ───────────────────────────────────────────────────

class TinyClassifier(nn.Module):
    """
    1-layer transformer encoder → mean-pool → binary classifier.
    Identical for all three attention variants; only self.attn_layer differs.
    """
    def __init__(self, vocab_size, d_model, n_heads, attn_backend):
        super().__init__()
        self.embed = nn.Linear(vocab_size, d_model, bias=False)
        self.attn_layer = MultiHeadAttn(d_model, n_heads, attn_backend)
        self.norm1 = nn.LayerNorm(d_model)
        self.ffn = nn.Sequential(
            nn.Linear(d_model, d_model * 2),
            nn.GELU(),
            nn.Linear(d_model * 2, d_model),
        )
        self.norm2 = nn.LayerNorm(d_model)
        self.head = nn.Linear(d_model, 1)

    def forward(self, x):
        # x: (B, L, vocab_size)
        h = self.embed(x)                          # (B, L, d_model)
        h = self.norm1(h + self.attn_layer(h))
        h = self.norm2(h + self.ffn(h))
        h = h.mean(dim=1)                          # mean pool over L
        return self.head(h).squeeze(-1)            # (B,)


# ── training / evaluation ─────────────────────────────────────────────────────

def train_epoch(model, loader, optimizer, device):
    model.train()
    total_loss = 0.0
    for xb, yb in loader:
        xb, yb = xb.to(device), yb.to(device)
        optimizer.zero_grad()
        logits = model(xb)
        loss = F.binary_cross_entropy_with_logits(logits, yb)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        optimizer.step()
        total_loss += loss.item() * len(yb)
    return total_loss / max(1, len(loader.dataset))


def eval_auc(model, loader, device):
    model.eval()
    scores, targets = [], []
    with torch.no_grad():
        for xb, yb in loader:
            xb = xb.to(device)
            logits = model(xb)
            scores.extend(torch.sigmoid(logits).cpu().tolist())
            targets.extend(yb.tolist())
    # simple trapezoidal AUC (no sklearn needed)
    scores = np.array(scores)
    targets = np.array(targets)
    order = np.argsort(-scores)
    scores, targets = scores[order], targets[order]
    n_pos = targets.sum()
    n_neg = len(targets) - n_pos
    if n_pos == 0 or n_neg == 0:
        return float("nan")
    tp = np.cumsum(targets)
    fp = np.cumsum(1 - targets)
    tpr = tp / n_pos
    fpr = fp / n_neg
    # trapezoidal rule
    auc = float(np.trapz(tpr, fpr))
    return abs(auc)  # area is positive regardless of curve direction


def build_loaders(X, y, batch_size, seed=42):
    rng = np.random.default_rng(seed)
    idx = rng.permutation(len(X))
    split = int(0.8 * len(idx))
    tr_idx, val_idx = idx[:split], idx[split:]
    X_tr, y_tr = torch.from_numpy(X[tr_idx]), torch.from_numpy(y[tr_idx])
    X_val, y_val = torch.from_numpy(X[val_idx]), torch.from_numpy(y[val_idx])
    tr = torch.utils.data.TensorDataset(X_tr, y_tr)
    val = torch.utils.data.TensorDataset(X_val, y_val)
    return (torch.utils.data.DataLoader(tr, batch_size=batch_size, shuffle=True),
            torch.utils.data.DataLoader(val, batch_size=batch_size * 2))


def run_variant(name, attn_backend, X, y, cfg, device):
    torch.manual_seed(cfg["seed"])
    model = TinyClassifier(
        vocab_size=cfg["vocab_size"],
        d_model=cfg["d_model"],
        n_heads=cfg["n_heads"],
        attn_backend=attn_backend,
    ).to(device)

    tr_loader, val_loader = build_loaders(X, y, cfg["batch_size"], cfg["seed"])
    optimizer = torch.optim.Adam(model.parameters(), lr=cfg["lr"])
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(
        optimizer, T_max=cfg["epochs"])

    t0 = time.perf_counter()
    best_auc = 0.0
    for ep in range(1, cfg["epochs"] + 1):
        loss = train_epoch(model, tr_loader, optimizer, device)
        auc = eval_auc(model, val_loader, device)
        scheduler.step()
        best_auc = max(best_auc, auc)
        print(f"    [{name:12s}] ep {ep}/{cfg['epochs']}  "
              f"loss={loss:.4f}  val_auc={auc:.4f}")

    elapsed = time.perf_counter() - t0
    return best_auc, elapsed


# ── main ─────────────────────────────────────────────────────────────────────

def main():
    p = argparse.ArgumentParser(allow_abbrev=False)
    p.add_argument("--n-qubits", type=float, default=32.0)
    p.add_argument("--tau",      type=float, default=1.0)
    p.add_argument("--epochs",   type=int,   default=5)
    p.add_argument("--d-model",  type=int,   default=64)
    p.add_argument("--n-heads",  type=int,   default=4)
    p.add_argument("--batch",    type=int,   default=32)
    p.add_argument("--lr",       type=float, default=3e-4)
    p.add_argument("--seed",     type=int,   default=42)
    p.add_argument("--vocab",    type=int,   default=64)
    p.add_argument("--max-len",  type=int,   default=100)
    p.add_argument("--limit-dataset", type=int, default=None,
                   help="Limit number of molecules to load")
    a = p.parse_args()

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print("=" * 70)
    print(f"  AQUA STEP 2 — ROW-NORM HYPOTHESIS TEST  (device={device.type})")
    print(f"  n_qubits={a.n_qubits:g}  tau={a.tau:g}  epochs={a.epochs}"
          f"  d_model={a.d_model}  task=NR-AR")
    print("=" * 70)

    # ── data ──────────────────────────────────────────────────────────────
    print("Loading Tox21 NR-AR …")
    smiles, labels = _download_tox21_smiles()
    if a.limit_dataset is not None:
        smiles = smiles[:a.limit_dataset]
        labels = labels[:a.limit_dataset]
    X = smiles_to_onehot(smiles, vocab_size=a.vocab, max_len=a.max_len)
    y = labels
    print(f"  {len(smiles)} molecules  |  active={int(y.sum())}  "
          f"inactive={int((y == 0).sum())}")
    print()

    cfg = dict(
        vocab_size=a.vocab, d_model=a.d_model, n_heads=a.n_heads,
        batch_size=a.batch, lr=a.lr, epochs=a.epochs, seed=a.seed,
    )
    d_head = a.d_model // a.n_heads

    variants = [
        ("softmax",   SoftmaxAttn(d_head)),
        ("aqua_rms",  AQUARmsAttn(d_head,  n_qubits=a.n_qubits, tau=a.tau)),
        ("aqua_row",  AQUARowNormAttn(d_head, n_qubits=a.n_qubits, tau=a.tau)),
    ]

    results = {}
    for name, backend in variants:
        print(f"  ── {name} ──")
        auc, elapsed = run_variant(name, backend, X, y, cfg, device)
        results[name] = {"auc": auc, "time_s": elapsed}
        print(f"  → best AUC={auc:.4f}  time={elapsed:.1f}s\n")

    # ── verdict ───────────────────────────────────────────────────────────
    print("=" * 70)
    print("  READING THE NUMBERS (no spin):")
    for name, r in results.items():
        print(f"    {name:12s}  best_val_AUC = {r['auc']:.4f}"
              f"  ({r['time_s']:.1f}s)")
    print()

    soft_auc = results["softmax"]["auc"]
    rms_auc  = results["aqua_rms"]["auc"]
    row_auc  = results["aqua_row"]["auc"]

    gap_rms = soft_auc - rms_auc
    gap_row = soft_auc - row_auc
    closed  = gap_rms - gap_row          # positive = row-norm closed some gap

    print(f"  Gap (softmax − aqua_rms)  = {gap_rms:+.4f}")
    print(f"  Gap (softmax − aqua_row)  = {gap_row:+.4f}")
    print()
    if abs(gap_rms) < 0.01:
        print("  -> Both AQUA variants match softmax within 1% AUC.")
        print("     Row-normalization likely not the critical factor here.")
    elif closed > 0.01:
        print(f"  -> Row-normalization closed {closed:.4f} AUC of the gap.")
        print("     Concrete lever confirmed: use aqua_row in Step 3 and")
        print("     re-run tox21_aqua_benchmark.py --epochs 20 with it.")
    else:
        print("  -> Row-normalization did NOT close the gap meaningfully.")
        print("     Root cause is elsewhere — check theta_N or tau (Step 3).")

    print()
    print("  * These numbers are from THIS hardware, THIS seed.")
    print("  * 5 epochs is indicative; re-run --epochs 20 for dissertation.")
    print("=" * 70)


if __name__ == "__main__":
    main()
