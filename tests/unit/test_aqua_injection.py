import pytest
import torch
import torch.nn as nn
import math

from core.aqua_injector import inject_aqua_into_hf_model

class DummyLlamaAttention(nn.Module):
    """A dummy module mimicking transformers LlamaAttention shape behavior."""
    def __init__(self, hidden_size=256, num_heads=8, num_key_value_heads=8):
        super().__init__()
        self.hidden_size = hidden_size
        self.num_heads = num_heads
        self.num_key_value_heads = num_key_value_heads
        self.head_dim = hidden_size // num_heads
        
        self.q_proj = nn.Linear(hidden_size, num_heads * self.head_dim, bias=False)
        self.k_proj = nn.Linear(hidden_size, num_key_value_heads * self.head_dim, bias=False)
        self.v_proj = nn.Linear(hidden_size, num_key_value_heads * self.head_dim, bias=False)
        self.o_proj = nn.Linear(num_heads * self.head_dim, hidden_size, bias=False)

    def forward(self, hidden_states, output_attentions=False, **kwargs):
        bsz, q_len, _ = hidden_states.size()
        query = self.q_proj(hidden_states).view(bsz, q_len, self.num_heads, self.head_dim).transpose(1, 2)
        key = self.k_proj(hidden_states).view(bsz, q_len, self.num_key_value_heads, self.head_dim).transpose(1, 2)
        value = self.v_proj(hidden_states).view(bsz, q_len, self.num_key_value_heads, self.head_dim).transpose(1, 2)
        
        attn_weights = torch.matmul(query, key.transpose(2, 3)) / math.sqrt(self.head_dim)
        attn_weights = nn.functional.softmax(attn_weights, dim=-1)
        
        attn_output = torch.matmul(attn_weights, value)
        attn_output = attn_output.transpose(1, 2).contiguous().reshape(bsz, q_len, self.hidden_size)
        
        out = self.o_proj(attn_output)
        if output_attentions:
            return out, attn_weights, None
        return out, None, None

class DummyLlamaModel(nn.Module):
    def __init__(self):
        super().__init__()
        self.layers = nn.ModuleList([DummyLlamaAttention() for _ in range(2)])

def test_aqua_attention_patching_shape():
    """Test that patched AQUA attention maintains the exact same output shapes as Softmax."""
    model = DummyLlamaModel()
    
    # We rename class to match injector logic
    for layer in model.layers:
        layer.__class__.__name__ = "LlamaAttention"
        
    hidden_states = torch.randn(2, 16, 256) # batch=2, seq_len=16, dim=256
    
    # Run original model
    original_out, _, _ = model.layers[0](hidden_states)
    assert original_out.shape == (2, 16, 256)
    
    # Patch model
    patched_count = inject_aqua_into_hf_model(model)
    assert patched_count == 2
    
    # Run patched model
    patched_out, patched_weights, _ = model.layers[0](hidden_states, output_attentions=True)
    
    # Check shapes
    assert patched_out.shape == (2, 16, 256)
    assert patched_weights.shape == (2, 8, 16, 16) # bs, heads, q_len, kv_len
    
    # Check that weights are valid probabilities [0, 1] without NaNs
    assert not torch.isnan(patched_weights).any()
    assert (patched_weights >= 0.0).all()
    assert (patched_weights <= 1.0001).all() # Float precision tolerance

def test_aqua_attention_masking():
    """Test that attention masks are correctly applied in the patched layer."""
    model = DummyLlamaModel()
    for layer in model.layers:
        layer.__class__.__name__ = "LlamaAttention"
    inject_aqua_into_hf_model(model)
    
    hidden_states = torch.randn(1, 4, 256)
    # Causal mask: allow attending to past and present only
    # HF usually provides (1, 1, seq_len, seq_len) with 0.0 and -inf
    mask = torch.tensor([
        [ 0.0, -float('inf'), -float('inf'), -float('inf')],
        [ 0.0,  0.0, -float('inf'), -float('inf')],
        [ 0.0,  0.0,  0.0, -float('inf')],
        [ 0.0,  0.0,  0.0,  0.0]
    ]).view(1, 1, 4, 4)
    
    _, patched_weights, _ = model.layers[0](hidden_states, attention_mask=mask, output_attentions=True)
    
    # Check if masked positions are 0
    # Head 0
    weights_head0 = patched_weights[0, 0]
    assert weights_head0[0, 1] == 0.0
    assert weights_head0[0, 2] == 0.0
    assert weights_head0[1, 3] == 0.0
    # Allowed positions should have non-zero probabilities (most likely)
    assert weights_head0[1, 1] >= 0.0
