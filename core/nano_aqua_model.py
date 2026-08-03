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


class NanoAQUAAttention(nn.Module):
    """
    A minimal O(1) AQUA Attention Layer specifically designed for CPU inference
    and 4GB RAM devices. Replaces Softmax entirely.
    """

    def __init__(self, d_model=128, num_heads=4, n_qubits=64):
        super().__init__()
        self.d_model = d_model
        self.num_heads = num_heads
        self.head_dim = d_model // num_heads

        self.q_proj = nn.Linear(d_model, d_model, bias=False)
        self.k_proj = nn.Linear(d_model, d_model, bias=False)
        self.v_proj = nn.Linear(d_model, d_model, bias=False)
        self.o_proj = nn.Linear(d_model, d_model, bias=False)

        # AQUA layer instead of Softmax
        self.aqua = GroverProjectionLayer(n_qubits=n_qubits)

    def forward(self, x):
        bsz, seq_len, _ = x.size()

        q = self.q_proj(x).view(bsz, seq_len, self.num_heads,
                                self.head_dim).transpose(1, 2)
        k = self.k_proj(x).view(bsz, seq_len, self.num_heads,
                                self.head_dim).transpose(1, 2)
        v = self.v_proj(x).view(bsz, seq_len, self.num_heads,
                                self.head_dim).transpose(1, 2)

        # Unit norm for cosine epsilon (Grover's deviation)
        q_norm = q / q.norm(dim=-1, keepdim=True).clamp(min=1e-12)
        k_norm = k / k.norm(dim=-1, keepdim=True).clamp(min=1e-12)

        # Epsilon = 0.5 * (1 - cos_sim)
        # MEDIUM-06: inline cos ε — canonical: grover_attention.compute_cosine_epsilon()
        cos_sim = (q_norm.unsqueeze(3) * k_norm.unsqueeze(2)).sum(dim=-1)
        epsilon = 0.5 * (1.0 - cos_sim)

        # O(1) attention weights (NO SOFTMAX, NO DENOMINATOR)
        attn_weights = self.aqua(epsilon)

        # Apply standard causal mask
        causal_mask = torch.triu(torch.ones(
            seq_len, seq_len, device=x.device, dtype=torch.bool), diagonal=1)
        attn_weights = attn_weights.masked_fill(causal_mask, 0.0).contiguous()

        # Matrix multiplication with Values
        out = torch.matmul(attn_weights, v)
        out = out.transpose(1, 2).contiguous().view(bsz, seq_len, self.d_model)

        return self.o_proj(out)


class NanoAQUAModel(nn.Module):
    """
    A complete 1-5M parameter foundation model using ONLY AQUA Attention.
    Trainable on a 4GB RAM laptop without a GPU.
    """

    def __init__(self, vocab_size=256, d_model=128, num_layers=4, num_heads=4):
        super().__init__()
        self.token_emb = nn.Embedding(vocab_size, d_model)
        self.pos_emb = nn.Embedding(1024, d_model)

        self.layers = nn.ModuleList([
            nn.ModuleDict({
                'attn': NanoAQUAAttention(d_model, num_heads),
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
        # Weight tieing for efficiency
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
            # We use cross-entropy only at the VERY END for the vocab output.
            # The attention mechanism itself remains Softmax-free!
            loss_fct = nn.CrossEntropyLoss()
            loss = loss_fct(logits.reshape(-1, logits.size(-1)),
                            targets.reshape(-1))

        return logits, loss
