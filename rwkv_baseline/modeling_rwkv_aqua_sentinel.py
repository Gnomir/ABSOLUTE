# -*- coding: utf-8 -*-
"""
Blended AQUA phase-key RWKV -- sentinel-controlled variant (2026-08-05).

Both fixed hybrids tried this session were all-or-nothing: AQUAGatedRWKV
(gate fully replaced) and AQUAPhaseKeyRWKV (key fully phase-mapped) both
underperformed plain RWKV (1.6309 and 1.6400 vs plain's 1.6268 -- see
rwkv_baseline/README.md). Partner asked for an autonomous, in-process
sentinel that corrects training instead of a hand-picked fixed setting.

This class makes the AQUA phase-map's influence on the key signal a
RUNTIME-ADJUSTABLE blend instead of a fixed on/off switch:

    key_final = (1 - alpha) * key_plain + alpha * key_phase_mapped

`blend_alpha` is a plain Python float attribute (NOT nn.Parameter) --
deliberately not gradient-learned. It is set externally, once per epoch,
by TrainingHealthSentinel (training_sentinel.py) based on the training
run's OWN val_loss trend, not backprop. alpha=0.0 must reproduce plain
RWKV's TimeMixing exactly; alpha=1.0 must reproduce AQUAPhaseKeyTimeMixing
exactly -- both verified by direct numerical equivalence tests
(tests/test_training_sentinel.py), not assumed.
"""
import math

import torch
import torch.nn as nn
from torch.nn import functional as F

from modeling_rwkv import (  # noqa: E402
    LayerNorm, ChannelMixing, TimeMixing, Block, RWKV, RWKVConfig, PREV_X_TIME,
)


class BlendedAQUAPhaseKeyTimeMixing(TimeMixing):
    """Identical to TimeMixing, except the key signal is a runtime-blended
    mix of the plain key and AQUAHologram's phase-mapped key. Subclasses
    TimeMixing (not a duplicate) so RWKV._init_weights' `isinstance(module,
    TimeMixing)` special init still applies."""

    def __init__(self, config, layer_id, tau: float = 0.5, n_qubits: int = 52,
                 blend_alpha: float = 1.0):
        super().__init__(config, layer_id)
        self.tau = tau
        self.theta_N = math.pi / (4.0 * max(1, math.floor(math.sqrt(n_qubits))))
        self.omega_hyp = nn.Parameter(torch.tensor(0.1))
        self.omega_sph = nn.Parameter(torch.tensor(0.1))
        # Plain float, not nn.Parameter -- externally controlled by
        # TrainingHealthSentinel, never touched by backward()/optimizer.step().
        self.blend_alpha = blend_alpha

    def _aqua_phase_map(self, x: torch.Tensor) -> torch.Tensor:
        """Verbatim port of AQUAHologram._aqua_phase_map (core/grover_
        attention.py) -- identical to modeling_rwkv_aqua_phasekey.py's copy."""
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

        key_mixed = x * self.time_mix_key + prev_x * (1 - self.time_mix_key)
        key_plain = self.key_proj(key_mixed)

        if self.blend_alpha <= 0.0:
            # Exact plain-RWKV path -- skip the phase map entirely so
            # alpha=0.0 costs nothing extra and can never introduce a
            # floating-point difference from real RWKV, not just "close".
            key = key_plain
        elif self.blend_alpha >= 1.0:
            key = self._aqua_phase_map(key_plain)
        else:
            key_phase = self._aqua_phase_map(key_plain)
            key = (1.0 - self.blend_alpha) * key_plain + self.blend_alpha * key_phase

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


class BlendedAQUAPhaseKeyBlock(Block):
    def __init__(self, config, layer_id):
        nn.Module.__init__(self)
        self.ln_1 = LayerNorm(config.n_embd, bias=config.bias)
        self.attn = BlendedAQUAPhaseKeyTimeMixing(config, layer_id)
        self.ln_2 = LayerNorm(config.n_embd, bias=config.bias)
        self.ffn = ChannelMixing(config, layer_id)


class BlendedAQUAPhaseKeyRWKV(RWKV):
    """Same as RWKV, except every Block's TimeMixing blends plain and
    AQUA-phase-mapped key signals via a runtime-adjustable `blend_alpha`.
    Call set_blend_alpha() once per epoch (sentinel-driven), not per step."""

    def __init__(self, config, lr_init: float = 0.0008, n_qubits: int = 52,
                 initial_blend_alpha: float = 1.0):
        nn.Module.__init__(self)
        assert config.vocab_size is not None
        assert config.block_size is not None
        self.config = config
        self.lr_init = lr_init
        self.rwkv = nn.ModuleDict(dict(
            wte=nn.Embedding(config.vocab_size, config.n_embd),
            ln_p=LayerNorm(config.n_embd, bias=config.bias),
            h=nn.ModuleList([
                BlendedAQUAPhaseKeyBlock(config, layer_id) for layer_id in range(config.n_layer)
            ]),
            ln_f=LayerNorm(config.n_embd, bias=config.bias),
        ))
        for block in self.rwkv.h:
            block.attn.theta_N = math.pi / (4.0 * max(1, math.floor(math.sqrt(n_qubits))))
            block.attn.blend_alpha = initial_blend_alpha
        self.lm_head = nn.Linear(config.n_embd, config.vocab_size, bias=False)

        self.apply(self._init_weights)
        print("number of parameters: %.2fM" % (self.get_num_params() / 1e6,))

        if self.config.use_customized_cuda_kernel:
            self.load_cuda_kernel(config.dtype)

    def set_blend_alpha(self, alpha: float) -> None:
        alpha = max(0.0, min(1.0, alpha))
        for block in self.rwkv.h:
            block.attn.blend_alpha = alpha

    def get_blend_alpha(self) -> float:
        return self.rwkv.h[0].attn.blend_alpha
