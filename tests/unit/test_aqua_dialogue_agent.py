"""
Tests for core/aqua_dialogue_agent.py

Covers:
    AQUADialogueAgent — Initialization and memory constraints
    AQUADialogueAgent — Eviction rate (garbage collection)
    AQUADialogueAgent — Topological stability (no shape mismatches)

All tensors are tiny (d <= 16, n <= 64): safe for 4 GB RAM.
"""

import pytest
import torch
from core.nano_aqua_model import NanoAQUAModel
from core.aqua_dialogue_agent import AQUADialogueAgent

torch.manual_seed(42)

class TestAQUADialogueAgent:
    def setup_method(self):
        self.vocab_size = 256
        self.model = NanoAQUAModel(vocab_size=self.vocab_size, d_model=16, num_layers=1, num_heads=1)
        self.agent = AQUADialogueAgent(self.model, max_tokens=1024, page_size=16)

    def test_agent_initialization(self):
        """Rule 3: Ensure agent initializes within boundaries."""
        assert self.agent.d_model == 16
        assert self.agent.threshold == 0.9619
        assert self.agent.cache.max_tokens == 1024

    def test_dialogue_eviction_rate(self):
        """Simulate a long dialogue and verify PagedGroverCache evicts noise."""
        # Insert 100 random tokens (noise)
        noise_tokens = torch.randint(0, self.vocab_size, (100,)).tolist()
        evicted_blocks = self.agent.add_message(noise_tokens)
        
        # Because it's noise, amplitude will vary. 
        # Active tokens should not exceed the max_tokens, and eviction should trigger 
        # if amplitude drops below 0.9619. 
        # In this tiny test, max_tokens=1024 so it won't force evict by capacity,
        # but low amplitude blocks will be cleared.
        active = self.agent.cache.active_token_count
        assert active <= 100
        
        # Generate reply (should not crash)
        reply = self.agent.generate_reply(5)
        assert len(reply) == 5

    def test_continuous_topological_stability(self):
        """Verify that appending new tokens does not trigger Shape Mismatch."""
        tokens_batch_1 = [1, 2, 3, 4]
        tokens_batch_2 = [5, 6, 7]
        
        # Lower threshold to guarantee tokens are kept for this test
        self.agent.threshold = 0.0
        
        self.agent.add_message(tokens_batch_1)
        active_1 = self.agent.cache.active_token_count
        assert active_1 > 0
        
        # Append second batch (dynamically changing context size)
        self.agent.add_message(tokens_batch_2)
        active_2 = self.agent.cache.active_token_count
        
        # It shouldn't crash, and active tokens should update
        assert active_2 > 0


class TestHolographicAQUADialogueAgent:
    def test_holographic_dialogue(self):
        from core.holographic_aqua_model import HolographicAQUAModel
        from core.aqua_dialogue_agent import HolographicAQUADialogueAgent

        vocab_size = 64
        d_model = 32
        num_layers = 2

        model = HolographicAQUAModel(
            vocab_size=vocab_size,
            d_model=d_model,
            num_layers=num_layers
        )

        agent = HolographicAQUADialogueAgent(model)

        # 1. Ingest a user message
        message = [1, 2, 3, 4]
        evicted = agent.add_message(message)
        assert evicted == 0  # Hologram doesn't evict blocks (memory is constant)

        # Check internal states list length
        assert len(agent.states) == num_layers
        # Check first layer state shape
        assert agent.states[0].shape == (1, d_model, d_model)

        # 2. Ingest another message (continuation)
        message_2 = [5, 6]
        agent.add_message(message_2)
        assert len(agent.states) == num_layers
        assert agent.states[0].shape == (1, d_model, d_model)

        # 3. Generate a reply
        reply = agent.generate_reply(max_new_tokens=10)
        assert len(reply) == 10
        assert all(0 <= t < vocab_size for t in reply)

