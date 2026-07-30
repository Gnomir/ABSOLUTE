"""
HolographicAQUAModel — KV-Cache-Free Language Model using AQUA-Hologram
======================================================================
Author: Inventor Mironov Mykhailo Viktorovych
Classification: ULTRA-SECRET

A language model architecture where attention layers are replaced by recurrent
AQUAHologram modules, enabling infinite-context generation with strictly constant
O(1) memory complexity and no KV-Cache.
"""

import torch
import torch.nn as nn
from typing import List, Optional, Tuple
from core.grover_attention import AQUAHologram

class HolographicAQUAAttention(nn.Module):
    """
    Recurrent Attention Layer using AQUA-Hologram (Zero KV-Cache).
    """
    def __init__(self, d_model: int = 128, n_qubits: int = 4, gamma: float = 0.99):
        super().__init__()
        self.d_model = d_model
        
        # QKV Projections
        self.q_proj = nn.Linear(d_model, d_model, bias=False)
        self.k_proj = nn.Linear(d_model, d_model, bias=False)
        self.v_proj = nn.Linear(d_model, d_model, bias=False)
        self.o_proj = nn.Linear(d_model, d_model, bias=False)
        
        # AQUA Hologram memory cell
        self.hologram = AQUAHologram(d_model=d_model, n_qubits=n_qubits, gamma=gamma)
        
    def forward(
        self,
        x: torch.Tensor,
        H_prev: Optional[torch.Tensor] = None,
        tau: float = 0.5,
    ) -> Tuple[torch.Tensor, torch.Tensor]:
        """
        Args:
            x: Input tensor [batch, seq_len, d_model]
            H_prev: Previous state hologram [batch, d_model, d_model]
        Returns:
            out: Output tensor [batch, seq_len, d_model]
            H_new: Updated state hologram [batch, d_model, d_model]
        """
        batch_size, seq_len, _ = x.size()
        
        q = self.q_proj(x)
        k = self.k_proj(x)
        v = self.v_proj(x)
        
        # AQUAHologram takes Q, K, V and recurrently updates the state matrix
        out, H_new = self.hologram(q, k, v, H_prev=H_prev, tau=tau)
        
        # Final output projection
        out = self.o_proj(out)
        return out, H_new

class HolographicAQUAModel(nn.Module):
    """
    A 1-10M parameter Language Model based entirely on AQUA-Hologram layers.
    Capable of processing arbitrary sequence lengths with constant VRAM footprint.
    """
    def __init__(
        self,
        vocab_size: int = 256,
        d_model: int = 128,
        num_layers: int = 4,
        n_qubits: int = 4,
        gamma: float = 0.99,
    ):
        super().__init__()
        self.d_model = d_model
        self.num_layers = num_layers
        
        self.token_emb = nn.Embedding(vocab_size, d_model)
        self.pos_emb = nn.Embedding(1024, d_model)
        
        # Holographic layers
        self.layers = nn.ModuleList([
            nn.ModuleDict({
                'attn': HolographicAQUAAttention(d_model, n_qubits, gamma),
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
        self.lm_head.weight = self.token_emb.weight  # Weight tying
        
        self.apply(self._init_weights)

    def _init_weights(self, module):
        if isinstance(module, nn.Linear):
            torch.nn.init.normal_(module.weight, mean=0.0, std=0.02)
        elif isinstance(module, nn.Embedding):
            torch.nn.init.normal_(module.weight, mean=0.0, std=0.02)

    def forward(
        self,
        idx: torch.Tensor,
        states: Optional[List[torch.Tensor]] = None,
        targets: Optional[torch.Tensor] = None,
        tau: float = 0.5,
    ) -> Tuple[torch.Tensor, List[torch.Tensor], Optional[torch.Tensor]]:
        """
        Args:
            idx: token indices [batch, seq_len]
            states: Optional list of previous state holograms (one per layer)
            targets: Optional targets for cross entropy loss computation [batch, seq_len]
        Returns:
            logits: predictions [batch, seq_len, vocab_size]
            new_states: list of updated state holograms
            loss: Optional calculated loss tensor
        """
        batch_size, seq_len = idx.size()
        pos = torch.arange(0, seq_len, dtype=torch.long, device=idx.device)
        
        x = self.token_emb(idx) + self.pos_emb(pos)
        
        if states is None:
            states = [None] * self.num_layers
            
        new_states = []
        for i, layer in enumerate(self.layers):
            # Attention step with previous state hologram
            attn_out, H_new = layer['attn'](layer['ln1'](x), H_prev=states[i], tau=tau)
            new_states.append(H_new)
            x = x + attn_out
            
            # Feedforward step
            x = x + layer['ffn'](layer['ln2'](x))
            
        logits = self.lm_head(x)
        
        loss = None
        if targets is not None:
            loss = nn.functional.cross_entropy(
                logits.view(-1, logits.size(-1)),
                targets.view(-1)
            )
            
        return logits, new_states, loss
