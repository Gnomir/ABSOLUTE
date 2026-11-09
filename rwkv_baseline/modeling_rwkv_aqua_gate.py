# -*- coding: utf-8 -*-
"""
AQUA-gated RWKV -- real hybrid experiment (2026-08-05), not a from-scratch
reinvention. Partner's original proposal, taken literally: adopt a mature
external architecture (rwkv_baseline/modeling_rwkv.py, real result:
val_loss=1.6268 vs our own AQUAHologram's 2.2359 on identical setup) as the
foundation, THEN improve it with our own innovations.

The one change here: RWKV's TimeMixing gates its WKV output with a plain
sigmoid: `receptance = F.sigmoid(receptance_proj(...))`. This class replaces
that sigmoid with the SAME protected core formula used everywhere else in
this codebase, P=cos^2(2*eps*theta) (core/grover_attention.py::
GroverProjectionLayer) -- NOT an approximation, not a modification of
core/grover_attention.py itself (never touched here), just the identical,
real formula applied as a new gate inside a NEW architecture. This is
explicitly allowed by the standing rule (core/nano_aqua_model_critique_
experiment.py's docstring, aqua_hologram_v2/README.md §19.4): the formula
itself is permanently protected from replacement/approximation, but nothing
prevents USING it, unmodified, as a building block elsewhere.

Everything else (the proven WKV log-sum-exp recurrence, ChannelMixing,
weight init scheme) is reused UNCHANGED from modeling_rwkv.py -- only the
receptance gate differs, so any val_loss difference is attributable to
that one change, not confounded by other architecture differences.
"""
import math

import torch
import torch.nn as nn
from torch.nn import functional as F

from modeling_rwkv import (  # noqa: E402
    LayerNorm, ChannelMixing, TimeMixing, Block, RWKV, RWKVConfig, L2Wrap,
    PREV_X_TIME,
)


def grover_gate(x: torch.Tensor, theta: float) -> torch.Tensor:
    """
    P = cos^2(2*eps*theta), eps = 0.5*(1-cos_sim) -- the exact, unmodified
    core formula (core/grover_attention.py::GroverProjectionLayer), applied
    here to an unbounded linear pre-activation instead of a Q/K cosine
    similarity: tanh(x) plays the role of cos_sim (bounded to [-1,1] the
    same way a real cosine similarity is), so eps and the resulting gate
    stay in the exact same ranges the formula was designed for.
    """
    cos_sim_like = torch.tanh(x)
    epsilon = 0.5 * (1.0 - cos_sim_like)
    phase = 2.0 * epsilon * theta
    return torch.cos(phase).pow(2)


class AQUAGatedTimeMixing(TimeMixing):
    """Identical to TimeMixing except the final receptance gate. Subclasses
    (not duplicates) TimeMixing so the proven weight-init logic in
    RWKV._init_weights (which does `isinstance(module, TimeMixing)`) still
    applies correctly -- init scheme is untouched, only forward() differs."""

    def __init__(self, config, layer_id, n_qubits: int = 52):
        super().__init__(config, layer_id)
        # Same theta_N convention already used by AQUAHologram
        # (core/grover_attention.py::AQUAHologram / aqua_hologram_v2/
        # aqua_hologram_core.py) for consistency across this session's work.
        self.grover_theta = math.pi / (4.0 * max(1, math.floor(math.sqrt(n_qubits))))

    def forward(self, x, state=None):
        if state is not None:
            prev_x = state[self.layer_id, :, [PREV_X_TIME], :]
            state[self.layer_id, :, [PREV_X_TIME], :] = x
        else:
            prev_x = self.time_shift(x)

        key = x * self.time_mix_key + prev_x * (1 - self.time_mix_key)
        key = self.key_proj(key)

        value = x * self.time_mix_value + prev_x * (1 - self.time_mix_value)
        value = self.value_proj(value)

        receptance = x * self.time_mix_receptance + prev_x * (1 - self.time_mix_receptance)
        receptance = self.receptance_proj(receptance)
        receptance = grover_gate(receptance, self.grover_theta)  # <-- the one real change

        wkv, state = self.wkv_function(
            key, value, use_customized_cuda_kernel=self.config.use_customized_cuda_kernel, state=state
        )

        rwkv = receptance * wkv
        rwkv = self.output_proj(rwkv)

        return rwkv, state


class AQUAGatedBlock(Block):
    def __init__(self, config, layer_id):
        nn.Module.__init__(self)
        self.ln_1 = LayerNorm(config.n_embd, bias=config.bias)
        self.attn = AQUAGatedTimeMixing(config, layer_id)
        self.ln_2 = LayerNorm(config.n_embd, bias=config.bias)
        self.ffn = ChannelMixing(config, layer_id)


class AQUAGatedRWKV(RWKV):
    """Same as RWKV, except every Block uses AQUAGatedTimeMixing instead of
    plain TimeMixing. Rebuilds the module tree explicitly (rather than
    calling RWKV.__init__ then swapping) to avoid constructing then
    discarding the plain-sigmoid blocks."""

    def __init__(self, config, lr_init: float = 0.0008, n_qubits: int = 52):
        nn.Module.__init__(self)
        assert config.vocab_size is not None
        assert config.block_size is not None
        self.config = config
        self.lr_init = lr_init
        self.rwkv = nn.ModuleDict(dict(
            wte=nn.Embedding(config.vocab_size, config.n_embd),
            ln_p=LayerNorm(config.n_embd, bias=config.bias),
            h=nn.ModuleList([
                AQUAGatedBlock(config, layer_id) for layer_id in range(config.n_layer)
            ]),
            ln_f=LayerNorm(config.n_embd, bias=config.bias),
        ))
        for block in self.rwkv.h:
            block.attn.grover_theta = math.pi / (4.0 * max(1, math.floor(math.sqrt(n_qubits))))
        self.lm_head = nn.Linear(config.n_embd, config.vocab_size, bias=False)

        self.apply(self._init_weights)
        print("number of parameters: %.2fM" % (self.get_num_params() / 1e6,))

        if self.config.use_customized_cuda_kernel:
            self.load_cuda_kernel(config.dtype)
