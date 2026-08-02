"""
NLP AQUA vs Transformer Benchmark (Next-Token Prediction)
===========================================================
Empirical comparison on Tiny Shakespeare (Causal Language Modeling):
  - Baseline Transformer : nn.TransformerEncoderLayer + Causal Mask (Softmax)
  - AQUA Transformer     : GroverMultiHeadAttention + Causal Mask (cos²(2εθ))

Usage:
    python benchmarks/nlp_aqua_benchmark.py
    python benchmarks/nlp_aqua_benchmark.py --fast

Author: Benchmark for A.B.S.O.L.U.T.E. AQUA paradigm
Date  : June 2026
"""

import argparse
import json
import math
import os
import sys
import time
import urllib.request
from pathlib import Path
from typing import Dict, List, Optional, Tuple

# Додаємо корінь проекту до PYTHONPATH
sys.path.append(str(Path(__file__).resolve().parent.parent))

import torch
import torch.nn as nn
import torch.nn.functional as F
from torch.utils.data import DataLoader, Dataset

# ── project root on sys.path ─────────────────────────────────────────────────
_ROOT = Path(__file__).parent.parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from core.grover_attention import GroverMultiHeadAttention, _compute_theta

# ── constants ─────────────────────────────────────────────────────────────────

_SHAKESPEARE_URL = "https://raw.githubusercontent.com/karpathy/char-rnn/master/data/tinyshakespeare/input.txt"
_SHAKESPEARE_CACHE = Path(__file__).parent.parent / "data" / "tinyshakespeare.txt"
# Overridable via --ckpt-dir / --results-dir (e.g. a mounted Google Drive path).
# CRITICAL: once Colab's GPU quota is hit mid-session, it can refuse to run ANY
# cell — even a plain file-copy — so a checkpoint saved only to local /content
# disk can become unreachable at the exact moment you'd want to rescue it.
# Pointing these at /content/drive/... from the START means every epoch's
# checkpoint is already durable, with no rescue step required.
_CKPT_DIR = Path(__file__).parent.parent / "checkpoints"
_RESULTS_DIR = Path(__file__).parent.parent / "results"

# Dynamic-growth defaults, calibrated from the real epoch-25..55 trajectory
# measured on Tiny Shakespeare (session 223): stable-regime |delta loss| was
# ~0.0002-0.0005/epoch, transition-regime deltas were ~10-100x larger.
_STABILITY_WINDOW = 4       # consecutive epochs required to confirm stability
_STABILITY_THRESHOLD = 0.001  # |delta loss| below this counts as "stable"
_GROWTH_COOLDOWN = 5        # minimum epochs between two growth events
_GROWTH_MIN_EPOCH = 5       # don't trigger growth before this epoch (let it leave init noise)
_PULL_EPOCHS = 2            # epochs over which the soft pull toward the new prior runs
_PULL_LAMBDA = 0.01         # weight of the auxiliary (log_theta - target)^2 term

# ── Tokenizer & Dataset ────────────────────────────────────────────────────────

class CharTokenizer:
    def __init__(self):
        self.char2idx = {}
        self.idx2char = {}
        self.vocab_size = 0

    def build_vocab(self, text: str):
        chars = sorted(list(set(text)))
        self.char2idx = {ch: i for i, ch in enumerate(chars)}
        self.idx2char = {i: ch for i, ch in enumerate(chars)}
        self.vocab_size = len(chars)

    def encode(self, text: str) -> List[int]:
        return [self.char2idx[c] for c in text if c in self.char2idx]

    def decode(self, indices: List[int]) -> str:
        return "".join([self.idx2char[i] for i in indices])


class TextChunkDataset(Dataset):
    def __init__(self, data: torch.Tensor, seq_len: int):
        self.data = data
        self.seq_len = seq_len

    def __len__(self):
        return len(self.data) - self.seq_len

    def __getitem__(self, idx):
        x = self.data[idx : idx + self.seq_len]
        y = self.data[idx + 1 : idx + self.seq_len + 1]
        return x, y

# ── AQUA Causal Layer ─────────────────────────────────────────────────────────

class AQUAEncoderLayer(nn.Module):
    def __init__(self, d_model: int, n_heads: int, d_ff: int, n_qubits: int = 4,
        learnable_tau: bool = False,
        learnable_eta: bool = False,
        tau_init: float = 1.0,
    ):
        super().__init__()
        self.attn = GroverMultiHeadAttention(
            d_model, n_heads, n_qubits,
            learnable_tau=learnable_tau, learnable_eta=learnable_eta
        )
        # GroverMultiHeadAttention doesn't expose a tau= constructor arg (only
        # GroverProjectionLayer, its internal .grover submodule, does) -- set
        # the initial value the same post-construction way _maybe_trigger_growth
        # already does for log_theta, instead of touching core/grover_attention.py.
        if learnable_tau and tau_init != 1.0:
            grover = self.attn.grover
            inv_tau_init = 1.0 / max(tau_init, 1e-12)
            with torch.no_grad():
                grover.log_inv_tau.fill_(math.log(max(inv_tau_init, 1e-300)))
        self.linear1 = nn.Linear(d_model, d_ff)
        self.linear2 = nn.Linear(d_ff, d_model)
        self.norm1 = nn.LayerNorm(d_model)
        self.norm2 = nn.LayerNorm(d_model)
        self.dropout = nn.Dropout(0.1)
        self.activation = nn.GELU()

    def forward(self, src: torch.Tensor) -> torch.Tensor:
        # src: (batch, seq_len, d_model)
        attn_out = self.attn(src, src, src, is_causal=True)
        src = self.norm1(src + self.dropout(attn_out))
        ffn_out = self.linear2(self.dropout(self.activation(self.linear1(src))))
        src = self.norm2(src + self.dropout(ffn_out))
        return src

# ── Models ────────────────────────────────────────────────────────────────────

class BaselineCausalLM(nn.Module):
    def __init__(self, vocab_size: int, d_model: int, n_heads: int, n_layers: int, d_ff: int, max_len: int = 200):
        super().__init__()
        self.emb = nn.Embedding(vocab_size, d_model)
        self.pos_emb = nn.Embedding(max_len, d_model)
        
        encoder_layer = nn.TransformerEncoderLayer(
            d_model=d_model, nhead=n_heads, dim_feedforward=d_ff, 
            dropout=0.1, activation="gelu", batch_first=True
        )
        self.transformer = nn.TransformerEncoder(encoder_layer, num_layers=n_layers)
        self.fc_out = nn.Linear(d_model, vocab_size)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        seq_len = x.size(1)
        pos = torch.arange(0, seq_len, dtype=torch.long, device=x.device).unsqueeze(0)
        x = self.emb(x) + self.pos_emb(pos)
        
        # Causal mask for standard Transformer (True means ignore)
        mask = torch.triu(torch.ones(seq_len, seq_len, device=x.device, dtype=torch.bool), diagonal=1)
        
        x = self.transformer(x, mask=mask, is_causal=True)
        return self.fc_out(x)


class AQUACausalLM(nn.Module):
    def __init__(self, vocab_size: int, d_model: int, n_heads: int, d_ff: int, n_layers: int, n_qubits: int = 4,
        max_seq_len: int = 256,
        learnable_tau: bool = False,
        learnable_eta: bool = False,
        tau_init: float = 1.0,
    ):
        super().__init__()
        self.d_model = d_model

        self.token_emb = nn.Embedding(vocab_size, d_model)
        self.pos_emb = nn.Embedding(max_seq_len, d_model)

        self.layers = nn.ModuleList([
            AQUAEncoderLayer(d_model, n_heads, d_ff, n_qubits, learnable_tau, learnable_eta, tau_init)
            for _ in range(n_layers)
        ])
        self.fc_out = nn.Linear(d_model, vocab_size)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        seq_len = x.size(1)
        pos = torch.arange(0, seq_len, dtype=torch.long, device=x.device).unsqueeze(0)
        x = self.token_emb(x) + self.pos_emb(pos)
        
        for layer in self.layers:
            x = layer(x)
            
        return self.fc_out(x)

# ── Dynamic Qubit Growth (stability-triggered, soft-pull) ─────────────────────
#
# Grows n_qubits only AFTER the model has been stable for several epochs
# (never during an active phase transition), and never overwrites the
# already-learned log_theta directly. Instead it adds a small auxiliary
# regularization term for a short window that nudges log_theta toward the
# new n_qubits-derived analytical prior — gradient descent decides how much
# to actually move. This tests whether phase-transition plateaus are
# capacity-limited: does raising the qubit ceiling on a stable plateau
# reliably re-trigger a new transition, or does nothing change?

def _grover_layers(model: nn.Module) -> List:
    """Collect GroverProjectionLayer instances from an AQUACausalLM."""
    if not hasattr(model, "layers"):
        return []
    out = []
    for layer in model.layers:
        grover = getattr(getattr(layer, "attn", None), "grover", None)
        if grover is not None:
            out.append(grover)
    return out


def _check_stability(loss_history: List[float]) -> bool:
    """True if the last _STABILITY_WINDOW epochs all had |delta loss| < threshold."""
    if len(loss_history) < _STABILITY_WINDOW + 1:
        return False
    window = loss_history[-(_STABILITY_WINDOW + 1):]
    deltas = [abs(window[i + 1] - window[i]) for i in range(len(window) - 1)]
    return all(d < _STABILITY_THRESHOLD for d in deltas)


def _maybe_trigger_growth(
    model: nn.Module,
    ep: int,
    loss_history: List[float],
    pending: Dict[int, Tuple[float, int]],
    last_growth_epoch: List[int],
    growth_log: List[Dict],
) -> None:
    """Check stability and, if triggered, register a soft-pull target per Grover layer.

    `pending` maps grover-layer-index -> (target_log_theta, epochs_remaining).
    `last_growth_epoch` is a 1-element list used as a mutable int box.
    """
    if ep < _GROWTH_MIN_EPOCH:
        return
    if ep - last_growth_epoch[0] < _GROWTH_COOLDOWN:
        return
    if not _check_stability(loss_history):
        return

    groves = _grover_layers(model)
    if not groves:
        return

    before = [(g.n_qubits, float(g.theta.item())) for g in groves]
    for idx, g in enumerate(groves):
        new_n_qubits = g.n_qubits + 1
        target_theta = _compute_theta(new_n_qubits)
        target_log_theta = math.log(max(target_theta, 1e-300))
        pending[idx] = (target_log_theta, _PULL_EPOCHS)
        g.n_qubits = new_n_qubits  # bookkeeping / display only — theta is learnable

    last_growth_epoch[0] = ep
    event = {"epoch": ep, "before": before,
             "after_n_qubits": [g.n_qubits for g in groves]}
    growth_log.append(event)
    print(f"  [GROWTH] epoch {ep}: stable for {_STABILITY_WINDOW} epochs -> "
          f"n_qubits {[b[0] for b in before]} -> {event['after_n_qubits']} "
          f"(soft pull over next {_PULL_EPOCHS} epochs)")


# ── Checkpointing ───────────────────────────────────────────────────────────

def _ckpt_path(name: str) -> Path:
    safe = name.replace(" ", "_").replace("(", "").replace(")", "")
    return _CKPT_DIR / f"{safe}_checkpoint.pt"


def _history_path(name: str) -> Path:
    safe = name.replace(" ", "_").replace("(", "").replace(")", "")
    return _RESULTS_DIR / f"{safe}_history.json"


def _save_checkpoint(name: str, model: nn.Module, optimizer: torch.optim.Optimizer,
                      epoch: int, history: List[Dict], pending: Dict[int, Tuple[float, int]],
                      last_growth_epoch: int) -> None:
    _CKPT_DIR.mkdir(parents=True, exist_ok=True)
    torch.save({
        "epoch": epoch,
        "model_state_dict": model.state_dict(),
        "optimizer_state_dict": optimizer.state_dict(),
        "history": history,
        "pending": pending,
        "last_growth_epoch": last_growth_epoch,
        "n_qubits_per_layer": [g.n_qubits for g in _grover_layers(model)],
    }, _ckpt_path(name))


def _save_history_json(name: str, history: List[Dict], growth_log: List[Dict],
                        final_sample: Optional[str] = None) -> None:
    _RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    payload = {"model": name, "history": history, "growth_events": growth_log}
    if final_sample is not None:
        payload["final_sample"] = final_sample
    with open(_history_path(name), "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)


def _load_checkpoint(name: str, model: nn.Module, optimizer: torch.optim.Optimizer):
    path = _ckpt_path(name)
    if not path.exists():
        return None
    ckpt = torch.load(path, map_location="cpu")
    model.load_state_dict(ckpt["model_state_dict"])
    optimizer.load_state_dict(ckpt["optimizer_state_dict"])
    groves = _grover_layers(model)
    for g, saved_n in zip(groves, ckpt.get("n_qubits_per_layer", [])):
        g.n_qubits = saved_n
    return ckpt


# ── Training Loop ─────────────────────────────────────────────────────────────

def train_epoch(model: nn.Module, loader: DataLoader, optimizer: torch.optim.Optimizer, device: str,
                 pull_info: Optional[Dict[int, float]] = None) -> float:
    model.train()
    total_loss = 0.0
    groves = _grover_layers(model) if pull_info else []
    for x, y in loader:
        x, y = x.to(device), y.to(device)
        optimizer.zero_grad()
        logits = model(x)
        # logits: (batch, seq_len, vocab_size), y: (batch, seq_len)
        loss = F.cross_entropy(logits.view(-1, logits.size(-1)), y.view(-1))
        if pull_info:
            for idx, target_log_theta in pull_info.items():
                g = groves[idx]
                if hasattr(g, "log_theta"):
                    target = torch.tensor(target_log_theta, dtype=g.log_theta.dtype,
                                           device=g.log_theta.device)
                    loss = loss + _PULL_LAMBDA * (g.log_theta - target).pow(2)
        loss.backward()
        optimizer.step()
        total_loss += loss.item()
    return total_loss / max(len(loader), 1)


@torch.no_grad()
def evaluate_epoch(model: nn.Module, loader: DataLoader, device: str) -> float:
    """Held-out validation loss -- no gradient, no dropout (model.eval()).

    Added because the 90/10 train/val split was already being computed
    (run_benchmark's train_size) but the val 10% was never actually loaded
    or evaluated -- every epoch printed only training loss, so a plateau or
    a sudden drop (e.g. a tau-collapse phase transition) couldn't be told
    apart from overfitting without this.
    """
    model.eval()
    total_loss = 0.0
    for x, y in loader:
        x, y = x.to(device), y.to(device)
        logits = model(x)
        loss = F.cross_entropy(logits.view(-1, logits.size(-1)), y.view(-1))
        total_loss += loss.item()
    model.train()
    return total_loss / max(len(loader), 1)


@torch.no_grad()
def generate_sample(model: nn.Module, tokenizer: "CharTokenizer", device: str,
                     prompt: str = "ROMEO:", max_new_tokens: int = 200,
                     temperature: float = 0.8) -> str:
    """Autoregressive character sampling — the only way to actually see whether
    a trained model produces coherent text, as opposed to just a low loss
    number. Multinomial sampling at `temperature` (not greedy/argmax), so two
    calls on the same model will differ — that's expected, not a bug."""
    model.eval()
    max_context = model.pos_emb.num_embeddings
    ids = tokenizer.encode(prompt)
    if not ids:
        ids = [0]
    for _ in range(max_new_tokens):
        context = ids[-max_context:]
        x = torch.tensor([context], dtype=torch.long, device=device)
        logits = model(x)
        next_logits = logits[0, -1, :] / max(temperature, 1e-6)
        probs = F.softmax(next_logits, dim=-1)
        next_id = int(torch.multinomial(probs, num_samples=1).item())
        ids.append(next_id)
    model.train()
    return tokenizer.decode(ids)


def run_benchmark(args: argparse.Namespace):
    global _CKPT_DIR, _RESULTS_DIR
    if args.ckpt_dir:
        _CKPT_DIR = Path(args.ckpt_dir)
    if args.results_dir:
        _RESULTS_DIR = Path(args.results_dir)
    _CKPT_DIR.mkdir(parents=True, exist_ok=True)
    _RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    print(f"Checkpoint dir: {_CKPT_DIR.resolve()}")
    print(f"Results dir:    {_RESULTS_DIR.resolve()}")

    print("============================================================")
    print(" AQUA CAUSAL LANGUAGE MODELING BENCHMARK (Tiny Shakespeare) ")
    print("============================================================")

    _SHAKESPEARE_CACHE.parent.mkdir(parents=True, exist_ok=True)
    if not _SHAKESPEARE_CACHE.exists():
        print(f"Downloading Tiny Shakespeare...")
        urllib.request.urlretrieve(_SHAKESPEARE_URL, _SHAKESPEARE_CACHE)
    
    with open(_SHAKESPEARE_CACHE, "r", encoding="utf-8") as f:
        text = f.read()
    
    if args.fast:
        text = text[:50000] # Use subset for fast test
        args.epochs = 2
        args.d_model = 64
        args.n_heads = 2
        
    tokenizer = CharTokenizer()
    tokenizer.build_vocab(text)
    print(f"Vocab size: {tokenizer.vocab_size} | Text length: {len(text)} chars")
    
    data_tensor = torch.tensor(tokenizer.encode(text), dtype=torch.long)
    train_size = int(0.9 * len(data_tensor))
    train_data = data_tensor[:train_size]
    val_data = data_tensor[train_size:]   # was computed but never used -- now it is

    dataset = TextChunkDataset(train_data, args.max_len)
    loader = DataLoader(dataset, batch_size=args.batch, shuffle=True)
    val_dataset = TextChunkDataset(val_data, args.max_len)
    val_loader = DataLoader(val_dataset, batch_size=args.batch, shuffle=False)
    
    print(f"\nDevice: {args.device} | Epochs: {args.epochs}")
    print(f"Model config: d={args.d_model}, h={args.n_heads}, n_qubits={args.n_qubits}")
    
    all_models = {
        "Softmax Baseline": lambda: BaselineCausalLM(tokenizer.vocab_size, args.d_model, args.n_heads, args.n_layers, args.d_ff, args.max_len).to(args.device),
        "AQUA O(1)": lambda: AQUACausalLM(tokenizer.vocab_size, args.d_model, args.n_heads, args.d_ff, args.n_layers, args.n_qubits, args.max_len, args.learnable_tau, args.learnable_eta, args.tau_init).to(args.device),
    }
    selected = {
        "softmax": ["Softmax Baseline"],
        "aqua": ["AQUA O(1)"],
        "both": ["Softmax Baseline", "AQUA O(1)"],
    }[args.model]
    models = {name: all_models[name]() for name in selected}
    
    for name, model in models.items():
        print(f"\n--- {name} ---")
        params = sum(p.numel() for p in model.parameters() if p.requires_grad)
        print(f"Params: {params:,}")

        optimizer = torch.optim.Adam(model.parameters(), lr=args.lr)
        scheduler = (
            torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=args.epochs)
            if args.lr_schedule else None
        )

        history: List[Dict] = []
        growth_log: List[Dict] = []
        pending: Dict[int, Tuple[float, int]] = {}
        last_growth_epoch = [0]
        epoch_start = 1

        if args.resume or args.generate_only:
            ckpt = _load_checkpoint(name, model, optimizer)
            if ckpt is not None:
                epoch_start = ckpt["epoch"] + 1
                history = ckpt["history"]
                pending = ckpt["pending"]
                last_growth_epoch = [ckpt["last_growth_epoch"]]
                print(f"  [RESUME] loaded checkpoint at epoch {ckpt['epoch']}, "
                      f"continuing from epoch {epoch_start}")
                if scheduler is not None:
                    for _ in range(ckpt["epoch"]):
                        scheduler.step()
            elif args.generate_only:
                print(f"  [GENERATE-ONLY] no checkpoint found for {name} — nothing to sample, skipping")
                continue

        if args.generate_only:
            sample = generate_sample(model, tokenizer, args.device, prompt=args.prompt,
                                      max_new_tokens=args.gen_tokens, temperature=args.temperature)
            print(f"\n--- Sample ({name}, epoch {epoch_start - 1}) ---\n{sample}\n")
            continue

        start_t = time.time()
        loss_history = [h["loss"] for h in history]
        for ep in range(epoch_start, args.epochs + 1):
            ep_start = time.time()

            pull_info = {idx: target for idx, (target, remaining) in pending.items()
                         if remaining > 0}
            loss = train_epoch(model, loader, optimizer, args.device, pull_info or None)
            # decrement pull countdowns
            pending = {idx: (target, remaining - 1) for idx, (target, remaining) in pending.items()
                       if remaining - 1 > 0}
            if scheduler is not None:
                scheduler.step()

            val_loss = evaluate_epoch(model, val_loader, args.device)
            val_ppl = math.exp(val_loss) if val_loss < 20 else float('inf')

            ppl = math.exp(loss) if loss < 20 else float('inf')
            loss_history.append(loss)

            if args.dynamic_growth and hasattr(model, "layers"):
                _maybe_trigger_growth(model, ep, loss_history, pending, last_growth_epoch, growth_log)

            tau_str = ""
            if hasattr(model, "layers"):
                stats = []
                for layer in model.layers:
                    grover = getattr(getattr(layer, "attn", None), "grover", None)
                    if grover is not None:
                        tau = 1.0 / float(grover.current_inv_tau.item())
                        eta = float(grover.current_eta.item())
                        nq = grover.n_qubits
                        stats.append(f"tau={tau:.4f},eta={eta:.4f},nq={nq}" if args.dynamic_growth
                                     else f"tau={tau:.4f},eta={eta:.4f}")
                if stats:
                    tau_str = f" | [{'; '.join(stats)}]"
            elapsed_ep = time.time() - ep_start
            lr_now = optimizer.param_groups[0]["lr"]
            print(f"  Epoch {ep:>2}/{args.epochs} | Loss: {loss:.4f} | PPL: {ppl:.2f} | "
                  f"Val Loss: {val_loss:.4f} | Val PPL: {val_ppl:.2f} | LR: {lr_now:.2e} | "
                  f"Time: {elapsed_ep:.1f}s{tau_str}")

            history.append({"epoch": ep, "loss": loss, "ppl": ppl, "val_loss": val_loss,
                             "val_ppl": val_ppl, "lr": lr_now, "time_s": elapsed_ep})
            _save_checkpoint(name, model, optimizer, ep, history, pending, last_growth_epoch[0])
            _save_history_json(name, history, growth_log)

        print(f"Total time: {time.time() - start_t:.1f}s")
        if growth_log:
            print(f"  Growth events: {len(growth_log)} -> {[e['epoch'] for e in growth_log]}")

        sample = generate_sample(model, tokenizer, args.device, prompt=args.prompt,
                                  max_new_tokens=args.gen_tokens, temperature=args.temperature)
        print(f"\n--- Sample after epoch {args.epochs} ({name}) ---\n{sample}\n")
        _save_history_json(name, history, growth_log, final_sample=sample)

if __name__ == "__main__":
    p = argparse.ArgumentParser(allow_abbrev=False)
    p.add_argument("--epochs", type=int, default=5)
    p.add_argument("--d-model", type=int, default=128)
    p.add_argument("--n-heads", type=int, default=4)
    p.add_argument("--n-layers", type=int, default=2)
    p.add_argument("--d-ff", type=int, default=512)
    p.add_argument("--max-len", type=int, default=128)
    p.add_argument("--batch", type=int, default=64)
    p.add_argument("--lr", type=float, default=1e-3)
    p.add_argument("--lr-schedule", action="store_true", default=True,
                    help="Cosine-anneal LR over --epochs. Default on: the "
                         "previous run showed loss improvement flattening "
                         "hard after epoch ~30 with a fixed LR.")
    p.add_argument("--no-lr-schedule", dest="lr_schedule", action="store_false")
    p.add_argument("--n-qubits", type=int, default=32)
    p.add_argument("--device", type=str, default="cuda" if torch.cuda.is_available() else "cpu")
    p.add_argument("--fast", action="store_true")
    p.add_argument("--model", type=str, choices=["both", "softmax", "aqua"], default="both",
                    help="Which model(s) to train -- 'aqua' alone lets you extend training past a "
                         "plateaued softmax baseline without re-paying its cost.")
    p.add_argument("--learnable-tau", action="store_true", default=True, help="Enable learnable Quantum Temperature in AQUA")
    p.add_argument("--tau-init", type=float, default=1.0,
                    help="Initial tau (Quantum Temperature). Run #4 (60-epoch, "
                         "see AQUA_TRAINING_JOURNAL.md) started at tau=1.0 and "
                         "took 23-44 epochs of learnable drift before each layer "
                         "collapsed to tau~0.01-0.02, which is exactly when the "
                         "biggest loss improvements happened. This experiment "
                         "tests whether starting already near that collapsed "
                         "value reaches the same regime -- and its loss benefit "
                         "-- much faster, e.g. --tau-init 0.02.")
    p.add_argument("--learnable-eta", action="store_true", default=True, help="Enable Context-Aware Adaptive Temperature (AQUA-Evolution Phase III)")
    p.add_argument("--dynamic-growth", action="store_true", default=False,
                    help="Grow n_qubits by 1 whenever loss has been stable for "
                         f"{_STABILITY_WINDOW} epochs (|delta loss| < {_STABILITY_THRESHOLD}). "
                         "Never triggers during an active transition. Soft-pulls log_theta "
                         "toward the new prior over a few epochs instead of overwriting it.")
    p.add_argument("--resume", action="store_true", default=False,
                    help="Resume from checkpoints/<model>_checkpoint.pt if present "
                         "(survives Colab GPU disconnects — saved every epoch).")
    p.add_argument("--generate-only", action="store_true", default=False,
                    help="Skip training entirely — load the checkpoint and print a text "
                         "sample. Use this to check whether a trained model actually "
                         "produces coherent text, not just a low loss number.")
    p.add_argument("--prompt", type=str, default="ROMEO:", help="Seed text for generation.")
    p.add_argument("--gen-tokens", type=int, default=200, help="Characters to generate.")
    p.add_argument("--temperature", type=float, default=0.8, help="Sampling temperature.")
    p.add_argument("--ckpt-dir", type=str, default="",
                    help="Override checkpoint directory, e.g. /content/drive/MyDrive/aqua_checkpoints "
                         "-- once Colab's GPU quota is hit mid-session it can refuse to run ANY cell, "
                         "so pointing this at a mounted Drive from the start avoids needing a rescue "
                         "step at the moment of disconnection.")
    p.add_argument("--results-dir", type=str, default="",
                    help="Override results (history JSON) directory, same rationale as --ckpt-dir.")

    args = p.parse_args()
    run_benchmark(args)
