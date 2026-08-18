# ISS-004 FIX: Protect torch import against DLL init failure (WinError 1114)
try:
    import torch
    import torch.nn as nn
    _TORCH_AVAILABLE = True
except Exception:
    _TORCH_AVAILABLE = False
    torch = None  # type: ignore
    nn = None  # type: ignore

from core.grover_attention import GroverProjectionLayer

"""
EXPERIMENTAL COPY -- 2026-08-04, docs/reports/КРИТИКА/зміни.md.

Partner asked to literally try what "Математик" (Mathematician) and
"Architect" (Geometer) critics recommended, on a COPY, not the real
core/nano_aqua_model.py -- that file backs the platform's actual signature
formula P=cos²(2εθ) (see CLAUDE.md "Core formula"), so it is never edited
for a one-off critique experiment. This file tests 2 of their 4 concrete
claims empirically (see the 2 skipped ones below for why):

TESTED HERE:
  1. Критик's point 2 / Architect's point 2 (same claim, different words):
     no softmax denominator -> sum_i w_i is NOT constrained to 1 -> E[||out||]
     grows with T (unbounded variance). Concrete, falsifiable, cheap to test.
     `output_norm="none"` (original NanoAQUAAttention behavior, unchanged)
     vs `output_norm="hypersphere"` (Architect's literal proposal: L2-normalize
     `out` after the V-matmul) vs `output_norm="rowsum"` (a less destructive
     alternative also covered by Критик's text: divide by the row's own
     weight sum, closer to a true weighted average -- kept as a second option
     since L2-normalizing throws away magnitude entirely, which may itself
     carry information the model relies on; this experiment reports both
     rather than assuming the critic's specific choice is the only valid fix).

  2. Критик's point 3 / Architect's point 3 (same claim): cos_sim -> epsilon
     -> cos²(2εθ) is a needless round-trip through trigonometry when Q/K are
     already unit vectors (ε is already 1/4 of the squared chord distance).
     `attention_kernel="grover"` (real formula, calls GroverProjectionLayer,
     unchanged) vs `attention_kernel="chord"` (Architect's literal proposal:
     exp(-gamma * ||Q-K||^2) computed directly from cos_sim, bypassing
     GroverProjectionLayer entirely).

     VERDICT (2026-08-04, partner, final -- do not re-propose): the 8-epoch
     screening run below (scripts/train_aqua_critique_experiment.py) showed
     chord/chord+rowsum beating the real Grover kernel by 5-10% on val_loss.
     That result is real but irrelevant to whether this could ever replace
     core/grover_attention.py's cos²(2εθ) -- the real formula's value isn't
     its loss curve, it's the guarantees that come with the closed form:
     exact unitarity (X²+Y²=1.0 to full f64 precision, verified in production
     audits), NaN-impossibility by construction, and defined behavior across
     the Mantissa Horizon out to 18.4 quintillion dimensions on consumer
     hardware (see docs/03-scientific-papers/drafts/SCIENTIFIC_ESSAY_ABSOLUTE.md).
     A generic exp(-gamma*chord^2) kernel has no closed-form unitarity
     guarantee and was never evaluated against the Mantissa Horizon regime --
     it isn't a competing implementation of the same properties, it's a
     different, weaker thing that happens to win on a toy loss curve. This
     class of substitution is permanently out of scope for core/. Kept here,
     switchable, off by default, ONLY as an isolated study of the critique's
     narrower, non-identity-threatening claims (points 2/4) -- never wire
     attention_kernel="chord" into anything outside this experimental file.

DELIBERATELY NOT ATTEMPTED (both from the critics' point 1 and 4):
  - θ/n decoupling for large n (point 1): the catastrophic case they diagnose
    is n=64 (theta~2.3e-10). This codebase's actual empirically-grounded
    operating range is n in [1,10] (see nano_aqua_model.py's own docstring,
    2026-08-04 finding) -- we never run at n=64 in practice, so the fix
    doesn't apply to how this model is actually used. Introducing a global
    sqrt(N) rescaling of theta for a regime we don't operate in is a bigger,
    unvalidated architecture change with no problem it would currently solve.
  - O(T^2) masked-triangle waste (point 4): real (verified by reading
    NanoAQUAAttention.forward -- epsilon/aqua() ARE computed for the full
    T×T grid before masked_fill zeroes the upper triangle), but AQUA's
    nonlinearity is applied elementwise over a dense tensor; skipping the
    upper triangle would require a sparse/triangular kernel, which breaks
    the batched-matmul vectorization this whole design depends on for its
    O(1)-per-call GPU throughput. Not attempted here -- flagged as a real,
    open, nontrivial optimization rather than faked with a change that
    doesn't actually reduce FLOPs.
"""


class NanoAQUAAttentionExperimental(nn.Module):
    """Copy of NanoAQUAAttention with 2 switchable, critic-proposed changes.
    Defaults reproduce the ORIGINAL behavior exactly (output_norm="none",
    attention_kernel="grover") so this class can stand in for a baseline run
    too, keeping the A/B comparison apples-to-apples (same class, same init,
    only the 2 flags differ)."""

    def __init__(self, d_model=128, num_heads=4, n_qubits=64,
                 output_norm: str = "none", attention_kernel: str = "grover",
                 chord_gamma: float = 1.0):
        super().__init__()
        assert output_norm in ("none", "hypersphere", "rowsum")
        assert attention_kernel in ("grover", "chord")
        self.d_model = d_model
        self.num_heads = num_heads
        self.head_dim = d_model // num_heads
        self.output_norm = output_norm
        self.attention_kernel = attention_kernel
        self.chord_gamma = chord_gamma

        self.q_proj = nn.Linear(d_model, d_model, bias=False)
        self.k_proj = nn.Linear(d_model, d_model, bias=False)
        self.v_proj = nn.Linear(d_model, d_model, bias=False)
        self.o_proj = nn.Linear(d_model, d_model, bias=False)

        if attention_kernel == "grover":
            self.aqua = GroverProjectionLayer(n_qubits=n_qubits)
        else:
            self.aqua = None  # chord kernel bypasses GroverProjectionLayer entirely

    def forward(self, x):
        bsz, seq_len, _ = x.size()

        q = self.q_proj(x).view(bsz, seq_len, self.num_heads,
                                self.head_dim).transpose(1, 2)
        k = self.k_proj(x).view(bsz, seq_len, self.num_heads,
                                self.head_dim).transpose(1, 2)
        v = self.v_proj(x).view(bsz, seq_len, self.num_heads,
                                self.head_dim).transpose(1, 2)

        q_norm = q / q.norm(dim=-1, keepdim=True).clamp(min=1e-12)
        k_norm = k / k.norm(dim=-1, keepdim=True).clamp(min=1e-12)

        cos_sim = (q_norm.unsqueeze(3) * k_norm.unsqueeze(2)).sum(dim=-1)

        if self.attention_kernel == "grover":
            epsilon = 0.5 * (1.0 - cos_sim)
            attn_weights = self.aqua(epsilon)
        else:
            # Architect's literal proposal: skip eps->cos^2(2*eps*theta)
            # entirely, go straight from the (already-available) chord
            # distance to a Gaussian-kernel weight. ||Q-K||^2 = 2*(1-cos_sim)
            # for unit vectors -- exact identity, not an approximation.
            chord_sq = 2.0 * (1.0 - cos_sim)
            attn_weights = torch.exp(-self.chord_gamma * chord_sq)

        causal_mask = torch.triu(torch.ones(
            seq_len, seq_len, device=x.device, dtype=torch.bool), diagonal=1)
        attn_weights = attn_weights.masked_fill(causal_mask, 0.0).contiguous()

        out = torch.matmul(attn_weights, v)

        if self.output_norm == "hypersphere":
            # Architect's literal proposal: project the fused output back
            # onto a fixed-radius hypersphere, discarding magnitude entirely.
            out = out / out.norm(dim=-1, keepdim=True).clamp(min=1e-12)
        elif self.output_norm == "rowsum":
            # Less destructive alternative also implied by Критик's text:
            # normalize by the row's own weight sum (turns attn_weights into
            # a true weighted average, like softmax's Z, but computed from
            # the ALREADY-UNNORMALIZED AQUA weights rather than an exponential
            # partition function -- preserves relative magnitude information
            # instead of collapsing every output to unit length).
            row_sum = attn_weights.sum(dim=-1, keepdim=True).clamp(min=1e-12)
            out = out / row_sum

        out = out.transpose(1, 2).contiguous().view(bsz, seq_len, self.d_model)
        return self.o_proj(out)


class NanoAQUAModelExperimental(nn.Module):
    """Copy of NanoAQUAModel wired to NanoAQUAAttentionExperimental. Same
    default-reproduces-baseline contract as the attention layer above."""

    def __init__(self, vocab_size=256, d_model=128, num_layers=4, num_heads=4,
                 n_qubits=4, output_norm: str = "none",
                 attention_kernel: str = "grover", chord_gamma: float = 1.0):
        super().__init__()
        self.token_emb = nn.Embedding(vocab_size, d_model)
        self.pos_emb = nn.Embedding(1024, d_model)

        self.layers = nn.ModuleList([
            nn.ModuleDict({
                'attn': NanoAQUAAttentionExperimental(
                    d_model, num_heads, n_qubits=n_qubits,
                    output_norm=output_norm, attention_kernel=attention_kernel,
                    chord_gamma=chord_gamma,
                ),
                'ffn': nn.Sequential(
                    nn.Linear(d_model, d_model * 4),
                    nn.GELU(),
                    nn.Linear(d_model * 4, d_model)
                ),
                'ln1': nn.LayerNorm(d_model),
                'ln2': nn.LayerNorm(d_model)
            }) for _ in range(num_layers)
        ])

        self.lm_head = nn.Linear(d_model, vocab_size, bias=False)
        self.lm_head.weight = self.token_emb.weight

        self.apply(self._init_weights)

    def _init_weights(self, module):
        if isinstance(module, nn.Linear):
            torch.nn.init.normal_(module.weight, mean=0.0, std=0.02)
        elif isinstance(module, nn.Embedding):
            torch.nn.init.normal_(module.weight, mean=0.0, std=0.02)

    def forward(self, idx, targets=None):
        bsz, seq_len = idx.size()
        pos = torch.arange(0, seq_len, dtype=torch.long, device=idx.device)

        x = self.token_emb(idx) + self.pos_emb(pos)

        for layer in self.layers:
            x = x + layer['attn'](layer['ln1'](x))
            x = x + layer['ffn'](layer['ln2'](x))

        logits = self.lm_head(x)

        loss = None
        if targets is not None:
            loss_fct = nn.CrossEntropyLoss()
            loss = loss_fct(logits.reshape(-1, logits.size(-1)),
                            targets.reshape(-1))

        return logits, loss
