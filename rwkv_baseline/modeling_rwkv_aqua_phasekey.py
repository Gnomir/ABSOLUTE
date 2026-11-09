# -*- coding: utf-8 -*-
"""
AQUA phase-mapped key RWKV -- second hybrid experiment (2026-08-05).

The first hybrid (modeling_rwkv_aqua_gate.py) replaced RWKV's sigmoid
receptance gate with the bare cos^2(2*eps*theta) formula -- real result:
statistical tie (val_loss 1.6309 vs plain RWKV's 1.6268, 0.25% difference,
see rwkv_baseline/README.md). Partner asked to try again using OUR OTHER
real implementations, not just the bare formula.

This one uses AQUAHologram's actual phase-map mechanism (core/
grover_attention.py::AQUAHologram._aqua_phase_map -- LEARNABLE omega_hyp/
omega_sph parameters modulating cos(x*tau*theta_N + phase_hyp + phase_sph),
not just the static formula) and places it where AQUAHologram itself
actually uses it: modulating the KEY signal (psi_k in AQUAHologram),
not gating an output. This is architecturally more faithful to how our own
mechanism is actually built, not just a formula transplant.

Placement risk, disclosed honestly (not hidden): RWKV's WKV recurrence
treats `key` as an UNBOUNDED log-domain attention score (added inside exp()
via `current_key + self.time_first`, compared via running max for
numerical stability) -- it relies on a wide dynamic range to sharply
differentiate positions. AQUAHologram's phase map outputs values in
[-1,1] (a cosine), which compresses that dynamic range substantially. This
could plausibly help (smoother, learnable position-modulated attention
scores) or hurt (loses discriminative range) -- tested empirically below,
not assumed either way.

Receptance gate is left as the ORIGINAL sigmoid (not the first hybrid's
grover_gate) to isolate this one variable -- combining two unproven changes
at once would make it impossible to attribute any result to either one.
"""
import math

import torch
import torch.nn as nn
from torch.nn import functional as F

from modeling_rwkv import (  # noqa: E402
    LayerNorm, ChannelMixing, TimeMixing, Block, RWKV, RWKVConfig, PREV_X_TIME,
)


class AQUAPhaseKeyTimeMixing(TimeMixing):
    """Identical to TimeMixing except the key signal is passed through
    AQUAHologram's real, learnable phase map before entering the WKV
    recurrence. Subclasses TimeMixing (not a duplicate) so RWKV._init_weights'
    `isinstance(module, TimeMixing)` special init still applies."""

    def __init__(self, config, layer_id, tau: float = 0.5, n_qubits: int = 52):
        super().__init__(config, layer_id)
        self.tau = tau
        # Same theta_N convention as AQUAHologram (core/grover_attention.py)
        self.theta_N = math.pi / (4.0 * max(1, math.floor(math.sqrt(n_qubits))))
        # Same two learnable parameters as AQUAHologram._aqua_phase_map --
        # real, trainable, not fixed constants.
        self.omega_hyp = nn.Parameter(torch.tensor(0.1))
        self.omega_sph = nn.Parameter(torch.tensor(0.1))

    def _aqua_phase_map(self, x: torch.Tensor) -> torch.Tensor:
        """Verbatim port of AQUAHologram._aqua_phase_map (core/grover_
        attention.py) -- same formula, same two learnable parameters."""
        x_norm = torch.norm(x, p=2, dim=-1, keepdim=True)
        phase_hyp = self.omega_hyp * x_norm
        phase_sph = self.omega_sph * torch.remainder(x_norm + 1e-12, math.pi)
        return torch.cos(x * self.tau * self.theta_N + phase_hyp + phase_sph)

    def forward(self, x, state=None):
        if state is not None:
            prev_x = state[self.layer_id, :, [PREV_X_TIME], :]
            state[self.layer_id, :, [PREV_X_TIME], :] = x
        else:
            prev_x = self.time_shift(x)

        key = x * self.time_mix_key + prev_x * (1 - self.time_mix_key)
        key = self.key_proj(key)
        key = self._aqua_phase_map(key)  # <-- the one real change

        value = x * self.time_mix_value + prev_x * (1 - self.time_mix_value)
        value = self.value_proj(value)

        receptance = x * self.time_mix_receptance + prev_x * (1 - self.time_mix_receptance)
        receptance = self.receptance_proj(receptance)
        receptance = F.sigmoid(receptance)  # unchanged -- isolates the key-side variable

        wkv, state = self.wkv_function(
            key, value, use_customized_cuda_kernel=self.config.use_customized_cuda_kernel, state=state
        )

        rwkv = receptance * wkv
        rwkv = self.output_proj(rwkv)

        return rwkv, state


class AQUAPhaseKeyBlock(Block):
    def __init__(self, config, layer_id):
        nn.Module.__init__(self)
        self.ln_1 = LayerNorm(config.n_embd, bias=config.bias)
        self.attn = AQUAPhaseKeyTimeMixing(config, layer_id)
        self.ln_2 = LayerNorm(config.n_embd, bias=config.bias)
        self.ffn = ChannelMixing(config, layer_id)


class AQUAPhaseKeyRWKV(RWKV):
    """Same as RWKV, except every Block's TimeMixing phase-maps the key
    signal via AQUAHologram's real mechanism before the WKV recurrence."""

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
                AQUAPhaseKeyBlock(config, layer_id) for layer_id in range(config.n_layer)
            ]),
            ln_f=LayerNorm(config.n_embd, bias=config.bias),
        ))
        for block in self.rwkv.h:
            block.attn.theta_N = math.pi / (4.0 * max(1, math.floor(math.sqrt(n_qubits))))
        self.lm_head = nn.Linear(config.n_embd, config.vocab_size, bias=False)

        self.apply(self._init_weights)
        print("number of parameters: %.2fM" % (self.get_num_params() / 1e6,))

        if self.config.use_customized_cuda_kernel:
            self.load_cuda_kernel(config.dtype)
