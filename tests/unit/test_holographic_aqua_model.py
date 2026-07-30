import pytest
import torch
from core.holographic_aqua_model import HolographicAQUAModel

class TestHolographicAQUAModel:
    """
    Test suite for HolographicAQUAModel.
    """

    def test_model_shapes_and_states(self):
        vocab_size = 64
        d_model = 32
        num_layers = 3
        batch_size = 2
        seq_len = 8

        model = HolographicAQUAModel(
            vocab_size=vocab_size,
            d_model=d_model,
            num_layers=num_layers,
            n_qubits=4
        )

        idx = torch.randint(0, vocab_size, (batch_size, seq_len))

        # Initial forward pass (no previous states)
        logits, states, loss = model(idx)

        assert logits.shape == (batch_size, seq_len, vocab_size)
        assert len(states) == num_layers
        assert loss is None

        # Check each state shape
        for state in states:
            assert state.shape == (batch_size, d_model, d_model)

    def test_autoregressive_generation_loop(self):
        vocab_size = 32
        d_model = 16
        num_layers = 2
        batch_size = 1

        model = HolographicAQUAModel(
            vocab_size=vocab_size,
            d_model=d_model,
            num_layers=num_layers
        )

        # Start token
        idx = torch.tensor([[5]])
        states = None

        generated_tokens = []
        for _ in range(5):
            logits, states, _ = model(idx, states=states)
            next_token = torch.argmax(logits[:, -1, :], dim=-1, keepdim=True)
            generated_tokens.append(next_token.item())
            idx = next_token

        assert len(generated_tokens) == 5
        assert all(0 <= t < vocab_size for t in generated_tokens)

    def test_training_loss_and_gradients(self):
        vocab_size = 32
        d_model = 16
        num_layers = 2
        batch_size = 2
        seq_len = 4

        model = HolographicAQUAModel(
            vocab_size=vocab_size,
            d_model=d_model,
            num_layers=num_layers
        )

        idx = torch.randint(0, vocab_size, (batch_size, seq_len))
        targets = torch.randint(0, vocab_size, (batch_size, seq_len))

        logits, states, loss = model(idx, targets=targets)

        assert loss is not None
        assert loss.item() > 0

        # Backpropagation
        loss.backward()

        # Check that gradients flow to embeddings and layers
        assert model.token_emb.weight.grad is not None
        assert model.layers[0]['ffn'][0].weight.grad is not None
        assert model.layers[0]['attn'].q_proj.weight.grad is not None
        assert model.layers[0]['attn'].hologram.omega_hyp.grad is not None
