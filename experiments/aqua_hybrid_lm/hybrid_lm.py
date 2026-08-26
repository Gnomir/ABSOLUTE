"""Hybrid softmax+AQUA language model -- the partner's proposal (26.08.2026):
run both attention types in alternation rather than choosing one.

The idea is grounded in a documented observation and in our own measurements:

  - Softmax selects sharply from step one, and plateaus early
    (13.04-20.04/навчання/Парадигма навчання ші 2.txt:10: "на 20-й епосі
    функція втрат AQUA все ще продовжує знижуватися, тоді як Softmax уже
    досягає плато").
  - AQUA calibrates slowly. Measured here on a needle-retrieval task over
    3000 steps: realized attention spread grows 1.76x -> 2.96x and
    cos(output, uniform-average) falls monotonically 0.99621 -> 0.96261,
    still improving at the end (K-136).

If both hold, alternating layers should get the early sharpness of softmax
AND the continued late improvement of AQUA, instead of trading one for the
other.

DELIBERATELY ONE VARIABLE. On-the-fly dimension growth (n_annealing +
Grover-cache clearing) is the partner's other proposal and is NOT in this
script. Enabling both at once would make a good result uninterpretable --
exactly the mistake Part 18 made. Growth comes after this answers cleanly.

Three models, identical in every respect except attention:
  softmax : every layer standard scaled-dot-product softmax attention
  aqua    : every layer ClassicalAQUAv25Attention (learnable n_log/inv_tau)
  hybrid  : alternating, layer 0 softmax, layer 1 aqua, layer 2 softmax, ...

Corpus is local (no download): the project's own AQUA v3 text dump.
Char-level, so the tokenizer is trivial and identical for all three.
"""
import math
import json
import time
from pathlib import Path

import torch
import torch.nn as nn
import torch.nn.functional as F

# --- scale knobs: SMOKE for the local CPU check, COLAB for the real run ---
SMOKE = dict(d_model=128, n_head=4, n_layer=4, block=64, batch=16,
             steps=60, eval_every=20, eval_iters=10, lr=3e-3)
COLAB = dict(d_model=256, n_head=8, n_layer=6, block=256, batch=64,
             steps=6000, eval_every=250, eval_iters=40, lr=3e-4)

CORPUS = Path(r"D:\ші нвчання\пдф\aqua_v3_utf8.txt")


# =============================================================================
# Attention variants -- the ONLY thing that differs between the three models
# =============================================================================
class SoftmaxAttention(nn.Module):
    def __init__(self, d_model, n_head):
        super().__init__()
        self.h, self.dh = n_head, d_model // n_head
        self.q = nn.Linear(d_model, d_model, bias=False)
        self.k = nn.Linear(d_model, d_model, bias=False)
        self.v = nn.Linear(d_model, d_model, bias=False)
        self.o = nn.Linear(d_model, d_model, bias=False)

    def forward(self, x):
        B, T, C = x.shape
        q = self.q(x).view(B, T, self.h, self.dh).transpose(1, 2)
        k = self.k(x).view(B, T, self.h, self.dh).transpose(1, 2)
        v = self.v(x).view(B, T, self.h, self.dh).transpose(1, 2)
        att = (q @ k.transpose(-2, -1)) / math.sqrt(self.dh)
        mask = torch.triu(torch.ones(T, T, device=x.device), diagonal=1).bool()
        att = att.masked_fill(mask, float("-inf")).softmax(dim=-1)
        out = (att @ v).transpose(1, 2).contiguous().view(B, T, C)
        return self.o(out)


class AQUAAttention(nn.Module):
    """Verbatim from colab_aqua_shakespeare_v5.py -- n_log and inv_tau learnable."""

    def __init__(self, d_model, n_head, n_max_qubits=64):
        super().__init__()
        self.h, self.dh = n_head, d_model // n_head
        self.q = nn.Linear(d_model, d_model, bias=False)
        self.k = nn.Linear(d_model, d_model, bias=False)
        self.v = nn.Linear(d_model, d_model, bias=False)
        self.o = nn.Linear(d_model, d_model, bias=False)
        self.n_log = nn.Parameter(torch.log(torch.tensor(float(n_max_qubits) / 4.0)))
        self.inv_tau = nn.Parameter(torch.tensor([2.0]))

    def forward(self, x):
        B, T, C = x.shape
        q = self.q(x).view(B, T, self.h, self.dh).transpose(1, 2)
        k = self.k(x).view(B, T, self.h, self.dh).transpose(1, 2)
        v = self.v(x).view(B, T, self.h, self.dh).transpose(1, 2)
        qn = q / torch.norm(q, dim=-1, keepdim=True).clamp(min=1e-12)
        kn = k / torch.norm(k, dim=-1, keepdim=True).clamp(min=1e-12)
        eps = 0.25 * torch.cdist(qn, kn, p=2) ** 2
        N_eff = torch.exp(self.n_log)
        theta = math.pi / (4.0 * torch.log2(N_eff + 1.001))
        A = torch.cos(2.0 * eps * self.inv_tau * theta) ** 2
        mask = torch.triu(torch.ones(T, T, device=x.device), diagonal=1).bool()
        A = A.masked_fill(mask, 0.0)
        out = A @ v
        out = (out / torch.norm(out, dim=-1, keepdim=True).clamp(min=1e-12)) * math.sqrt(self.dh)
        return self.o(out.transpose(1, 2).contiguous().view(B, T, C))


class Block(nn.Module):
    def __init__(self, d_model, n_head, attn_kind):
        super().__init__()
        self.ln1, self.ln2 = nn.LayerNorm(d_model), nn.LayerNorm(d_model)
        self.attn = (SoftmaxAttention(d_model, n_head) if attn_kind == "softmax"
                     else AQUAAttention(d_model, n_head))
        self.ff = nn.Sequential(nn.Linear(d_model, 4 * d_model), nn.GELU(),
                                nn.Linear(4 * d_model, d_model))

    def forward(self, x):
        x = x + self.attn(self.ln1(x))
        return x + self.ff(self.ln2(x))


class GPT(nn.Module):
    def __init__(self, vocab, cfg, mode):
        super().__init__()
        d, h, L, T = cfg["d_model"], cfg["n_head"], cfg["n_layer"], cfg["block"]
        self.block_size = T
        self.tok = nn.Embedding(vocab, d)
        self.pos = nn.Embedding(T, d)
        kinds = {"softmax": ["softmax"] * L, "aqua": ["aqua"] * L,
                 "hybrid": ["softmax" if i % 2 == 0 else "aqua" for i in range(L)]}[mode]
        self.kinds = kinds
        self.blocks = nn.ModuleList([Block(d, h, k) for k in kinds])
        self.lnf = nn.LayerNorm(d)
        self.head = nn.Linear(d, vocab, bias=False)

    def forward(self, idx, targets=None):
        B, T = idx.shape
        x = self.tok(idx) + self.pos(torch.arange(T, device=idx.device))
        for b in self.blocks:
            x = b(x)
        logits = self.head(self.lnf(x))
        if targets is None:
            return logits, None
        return logits, F.cross_entropy(logits.view(-1, logits.size(-1)), targets.view(-1))


# =============================================================================
def load_data(block):
    # On Colab the local D: path does not exist -- upload aqua_v3_utf8.txt next
    # to the script (or into /content) and it is picked up here instead, so the
    # corpus stays byte-identical between the local and the GPU run and the two
    # sets of numbers remain comparable.
    src = CORPUS if CORPUS.exists() else Path("aqua_v3_utf8.txt")
    if not src.exists():
        src = Path("/content/aqua_v3_utf8.txt")
    if not src.exists():
        raise FileNotFoundError(
            "aqua_v3_utf8.txt not found. Upload it next to this script "
            "(Colab: drag into the file panel, it lands in /content).")
    text = src.read_text(encoding="utf-8", errors="ignore")
    chars = sorted(set(text))
    stoi = {c: i for i, c in enumerate(chars)}
    data = torch.tensor([stoi[c] for c in text], dtype=torch.long)
    n = int(0.9 * len(data))
    return data[:n], data[n:], len(chars)


def get_batch(data, block, batch, device):
    ix = torch.randint(len(data) - block - 1, (batch,))
    x = torch.stack([data[i:i + block] for i in ix]).to(device)
    y = torch.stack([data[i + 1:i + block + 1] for i in ix]).to(device)
    return x, y


@torch.no_grad()
def evaluate(model, data, cfg, device):
    model.eval()
    losses = []
    for _ in range(cfg["eval_iters"]):
        x, y = get_batch(data, cfg["block"], cfg["batch"], device)
        losses.append(model(x, y)[1].item())
    model.train()
    return sum(losses) / len(losses)


def attention_stats(model):
    """Report where each AQUA layer has taken its own sharpness parameters."""
    out = []
    for i, b in enumerate(model.blocks):
        if isinstance(b.attn, AQUAAttention):
            it = b.attn.inv_tau.item()
            ne = math.exp(b.attn.n_log.item())
            th = math.pi / (4 * math.log2(ne + 1.001))
            lo = math.cos(2.0 * 1.0 * it * th) ** 2  # theoretical eps=1 endpoint
            out.append(dict(layer=i, inv_tau=it, N_eff=ne,
                            phase_max=2.0 * it * th, range_ratio=1.0 / max(lo, 1e-9)))
    return out


def run(mode, cfg, train, val, vocab, device, seed=1337):
    torch.manual_seed(seed)
    model = GPT(vocab, cfg, mode).to(device)
    n_par = sum(p.numel() for p in model.parameters())
    opt = torch.optim.AdamW(model.parameters(), lr=cfg["lr"])
    print(f"[{mode:>7}] layers={model.kinds} params={n_par/1e6:.2f}M", flush=True)
    hist, t0 = [], time.time()
    for step in range(cfg["steps"] + 1):
        if step % cfg["eval_every"] == 0:
            vl = evaluate(model, val, cfg, device)
            tl = evaluate(model, train, cfg, device)
            hist.append(dict(step=step, train=tl, val=vl,
                             elapsed=time.time() - t0, aqua=attention_stats(model)))
            print(f"[{mode:>7}] step {step:>5} | train {tl:.4f} | val {vl:.4f} "
                  f"| {time.time()-t0:6.1f}s", flush=True)
        if step == cfg["steps"]:
            break
        x, y = get_batch(train, cfg["block"], cfg["batch"], device)
        loss = model(x, y)[1]
        opt.zero_grad(set_to_none=True)
        loss.backward()
        opt.step()
    return dict(mode=mode, params=n_par, kinds=model.kinds, history=hist,
                final_aqua=attention_stats(model))


def main(scale="smoke"):
    cfg = SMOKE if scale == "smoke" else COLAB
    device = "cuda" if torch.cuda.is_available() else "cpu"
    train, val, vocab = load_data(cfg["block"])
    print(f"corpus chars={len(train)+len(val)} vocab={vocab} device={device} scale={scale}")
    results = {m: run(m, cfg, train, val, vocab, device) for m in ("softmax", "aqua", "hybrid")}
    out = Path(__file__).parent / f"hybrid_result_{scale}.json"
    out.write_text(json.dumps(dict(config=cfg, scale=scale, device=device,
                                   results=results), indent=2), encoding="utf-8")
    print(f"\nwritten to {out}")
    print("\n" + "=" * 72)
    print(f"{'model':>8} | {'final train':>11} | {'final val':>10} | {'time':>7}")
    print("-" * 72)
    for m, r in results.items():
        h = r["history"][-1]
        print(f"{m:>8} | {h['train']:>11.4f} | {h['val']:>10.4f} | {h['elapsed']:>6.1f}s")


if __name__ == "__main__":
    import sys
    main(sys.argv[1] if len(sys.argv) > 1 else "smoke")
