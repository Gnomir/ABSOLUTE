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
import math
import os
import sys
import time
import urllib.request
from pathlib import Path
from typing import List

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

from core.grover_attention import GroverMultiHeadAttention

# ── constants ─────────────────────────────────────────────────────────────────

_SHAKESPEARE_URL = "https://raw.githubusercontent.com/karpathy/char-rnn/master/data/tinyshakespeare/input.txt"
_SHAKESPEARE_CACHE = Path(__file__).parent.parent / "data" / "tinyshakespeare.txt"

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
    ):
        super().__init__()
        self.attn = GroverMultiHeadAttention(
            d_model, n_heads, n_qubits, 
            learnable_tau=learnable_tau, learnable_eta=learnable_eta
        )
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
    ):
        super().__init__()
        self.d_model = d_model
        
        self.token_emb = nn.Embedding(vocab_size, d_model)
        self.pos_emb = nn.Embedding(max_seq_len, d_model)
        
        self.layers = nn.ModuleList([
            AQUAEncoderLayer(d_model, n_heads, d_ff, n_qubits, learnable_tau, learnable_eta)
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

# ── Training Loop ─────────────────────────────────────────────────────────────

def train_epoch(model: nn.Module, loader: DataLoader, optimizer: torch.optim.Optimizer, device: str) -> float:
    model.train()
    total_loss = 0.0
    for x, y in loader:
        x, y = x.to(device), y.to(device)
        optimizer.zero_grad()
        logits = model(x)
        # logits: (batch, seq_len, vocab_size), y: (batch, seq_len)
        loss = F.cross_entropy(logits.view(-1, logits.size(-1)), y.view(-1))
        loss.backward()
        optimizer.step()
        total_loss += loss.item()
    return total_loss / max(len(loader), 1)

def run_benchmark(args: argparse.Namespace):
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
    
    dataset = TextChunkDataset(train_data, args.max_len)
    loader = DataLoader(dataset, batch_size=args.batch, shuffle=True)
    
    print(f"\nDevice: {args.device} | Epochs: {args.epochs}")
    print(f"Model config: d={args.d_model}, h={args.n_heads}, n_qubits={args.n_qubits}")
    
    all_models = {
        "Softmax Baseline": lambda: BaselineCausalLM(tokenizer.vocab_size, args.d_model, args.n_heads, args.n_layers, args.d_ff, args.max_len).to(args.device),
        "AQUA O(1)": lambda: AQUACausalLM(tokenizer.vocab_size, args.d_model, args.n_heads, args.d_ff, args.n_layers, args.n_qubits, args.max_len, args.learnable_tau, args.learnable_eta).to(args.device),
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
        
        start_t = time.time()
        for ep in range(1, args.epochs + 1):
            ep_start = time.time()
            loss = train_epoch(model, loader, optimizer, args.device)
            ppl = math.exp(loss) if loss < 20 else float('inf')
            tau_str = ""
            if hasattr(model, "layers"):
                stats = []
                for layer in model.layers:
                    grover = getattr(getattr(layer, "attn", None), "grover", None)
                    if grover is not None:
                        tau = 1.0 / float(grover.current_inv_tau.item())
                        eta = float(grover.current_eta.item())
                        stats.append(f"tau={tau:.4f},eta={eta:.4f}")
                if stats:
                    tau_str = f" | [{'; '.join(stats)}]"
            print(f"  Epoch {ep:>2}/{args.epochs} | Loss: {loss:.4f} | PPL: {ppl:.2f} | Time: {time.time() - ep_start:.1f}s{tau_str}")

        print(f"Total time: {time.time() - start_t:.1f}s")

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
    p.add_argument("--n-qubits", type=int, default=32)
    p.add_argument("--device", type=str, default="cuda" if torch.cuda.is_available() else "cpu")
    p.add_argument("--fast", action="store_true")
    p.add_argument("--model", type=str, choices=["both", "softmax", "aqua"], default="both",
                    help="Which model(s) to train -- 'aqua' alone lets you extend training past a "
                         "plateaued softmax baseline without re-paying its cost.")
    p.add_argument("--learnable-tau", action="store_true", default=True, help="Enable learnable Quantum Temperature in AQUA")
    p.add_argument("--learnable-eta", action="store_true", default=True, help="Enable Context-Aware Adaptive Temperature (AQUA-Evolution Phase III)")
    
    args = p.parse_args()
    run_benchmark(args)
