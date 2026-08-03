# ISS-004 FIX: Protect torch import against DLL init failure (WinError 1114)
try:
    import torch
    import torch.nn as nn
    _TORCH_AVAILABLE = True
except Exception:
    _TORCH_AVAILABLE = False
    torch = None  # type: ignore
    nn = None  # type: ignore
import types
from typing import Optional, Tuple
import math

from core.grover_attention import GroverProjectionLayer


def apply_aqua_attention(self, query_states, key_states, value_states, attention_mask=None):
    """
    Generalized AQUA forward for attention layers.
    Bypasses Softmax completely and uses Grover cosine distance amplitude.
    """
    if not hasattr(self, "aqua_layer"):
        # Inject Grover projection layer into the module
        self.aqua_layer = GroverProjectionLayer(
            n_qubits=64).to(query_states.device)

    # q_norm: (bs, heads, q_len, 1, dim)
    q_norm = query_states / \
        query_states.norm(dim=-1, keepdim=True).clamp(min=1e-12)
    q_norm = q_norm.unsqueeze(3)

    # k_norm: (bs, heads, 1, kv_len, dim)
    k_norm = key_states / \
        key_states.norm(dim=-1, keepdim=True).clamp(min=1e-12)
    k_norm = k_norm.unsqueeze(2)

    # cosine similarity and epsilon calculation
    # MEDIUM-06: inline cos ε — canonical: grover_attention.compute_cosine_epsilon()
    cos_sim = (q_norm * k_norm).sum(dim=-1)
    epsilon = 0.5 * (1.0 - cos_sim)

    # Grover attention O(1) weights (no denominator)
    attn_weights = self.aqua_layer(epsilon)

    # Apply standard additive mask if present (e.g. causal mask)
    if attention_mask is not None:
        mask_bool = attention_mask < -1.0
        attn_weights = attn_weights.masked_fill(mask_bool, 0.0)

    attn_output = torch.matmul(attn_weights, value_states)
    return attn_output, attn_weights


def patch_llama_attention(module):
    """
    Monkey-patches a transformers.models.llama.modeling_llama.LlamaAttention layer.
    """
    original_forward = module.forward

    def aqua_forward(
        self,
        hidden_states: torch.Tensor,
        attention_mask: Optional[torch.Tensor] = None,
        position_ids: Optional[torch.LongTensor] = None,
        past_key_value: Optional[Tuple[torch.Tensor]] = None,
        output_attentions: bool = False,
        use_cache: bool = False,
        **kwargs,
    ):
        bsz, q_len, _ = hidden_states.size()

        query_states = self.q_proj(hidden_states)
        key_states = self.k_proj(hidden_states)
        value_states = self.v_proj(hidden_states)

        query_states = query_states.view(
            bsz, q_len, self.num_heads, self.head_dim).transpose(1, 2)
        key_states = key_states.view(
            bsz, q_len, self.num_key_value_heads, self.head_dim).transpose(1, 2)
        value_states = value_states.view(
            bsz, q_len, self.num_key_value_heads, self.head_dim).transpose(1, 2)

        # NOTE: Rotary embeddings (RoPE) are omitted in this PoC wrapper for clarity.
        # In full Phase A production, RoPE would be applied here before attention.

        # Handle Grouped Query Attention (GQA) if necessary
        if self.num_key_value_heads != self.num_heads:
            num_key_value_groups = self.num_heads // self.num_key_value_heads
            key_states = torch.repeat_interleave(
                key_states, num_key_value_groups, dim=1)
            value_states = torch.repeat_interleave(
                value_states, num_key_value_groups, dim=1)

        attn_output, attn_weights = apply_aqua_attention(
            self, query_states, key_states, value_states, attention_mask)

        attn_output = attn_output.transpose(1, 2).contiguous()
        attn_output = attn_output.reshape(bsz, q_len, self.hidden_size)

        attn_output = self.o_proj(attn_output)

        if not output_attentions:
            attn_weights = None

        return attn_output, attn_weights, past_key_value

    module.forward = types.MethodType(aqua_forward, module)
    return module


def inject_aqua_into_hf_model(model: nn.Module) -> int:
    """
    Recursively finds Attention layers in a HuggingFace model and patches them with AQUA O(1).
    Returns the number of patched layers.
    """
    patched_count = 0
    for name, module in model.named_modules():
        if module.__class__.__name__ == "LlamaAttention":
            patch_llama_attention(module)
            patched_count += 1

    return patched_count
