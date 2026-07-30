import pytest
import torch
import math
from core.grover_attention import AQUAHologram

class TestAQUAHologram:
    """
    Test suite for AQUAHologram (KV-Cache elimination module).
    """

    def test_shape_correctness(self):
        batch_size = 4
        seq_len = 16
        d_model = 64
        n_qubits = 4

        model = AQUAHologram(d_model=d_model, n_qubits=n_qubits)

        q = torch.randn(batch_size, seq_len, d_model)
        k = torch.randn(batch_size, seq_len, d_model)
        v = torch.randn(batch_size, seq_len, d_model)

        out, H_new = model(q, k, v)

        assert out.shape == (batch_size, seq_len, d_model)
        assert H_new.shape == (batch_size, d_model, d_model)

    def test_recurrent_generation(self):
        batch_size = 2
        d_model = 32
        n_qubits = 8
        model = AQUAHologram(d_model=d_model, n_qubits=n_qubits, gamma=0.9)

        H = None
        for step in range(5):
            q = torch.randn(batch_size, 1, d_model)
            k = torch.randn(batch_size, 1, d_model)
            v = torch.randn(batch_size, 1, d_model)

            out, H = model(q, k, v, H_prev=H)

            assert out.shape == (batch_size, 1, d_model)
            assert H.shape == (batch_size, d_model, d_model)

    def test_forgetting_decay(self):
        d_model = 16
        model = AQUAHologram(d_model=d_model, n_qubits=4, gamma=0.5)

        q = torch.randn(1, 1, d_model)
        k = torch.randn(1, 1, d_model)
        v = torch.randn(1, 1, d_model)

        _, H1 = model(q, k, v, H_prev=None)

        # Send zeros to verify decay of H1
        q_zero = torch.zeros(1, 1, d_model)
        k_zero = torch.zeros(1, 1, d_model)
        v_zero = torch.zeros(1, 1, d_model)

        # H2 = gamma * H1 + 0 = 0.5 * H1
        _, H2 = model(q_zero, k_zero, v_zero, H_prev=H1)

        assert torch.allclose(H2, 0.5 * H1, atol=1e-6)

    def test_gradient_computation(self):
        batch_size = 2
        seq_len = 8
        d_model = 16
        model = AQUAHologram(d_model=d_model, n_qubits=4)

        q = torch.randn(batch_size, seq_len, d_model, requires_grad=True)
        k = torch.randn(batch_size, seq_len, d_model, requires_grad=True)
        v = torch.randn(batch_size, seq_len, d_model, requires_grad=True)

        out, H_new = model(q, k, v)
        loss = out.pow(2).sum() + H_new.pow(2).sum()
        loss.backward()

        assert q.grad is not None
        assert k.grad is not None
        assert v.grad is not None
        assert model.omega_hyp.grad is not None
        assert model.omega_hyp.grad is not None
        assert model.omega_sph.grad is not None

    def test_batch_size_change(self):
        d_model = 16
        model = AQUAHologram(d_model=d_model, n_qubits=4)

        # Step 1: Forward with batch size 4
        q1 = torch.randn(4, 1, d_model)
        k1 = torch.randn(4, 1, d_model)
        v1 = torch.randn(4, 1, d_model)
        _, H1 = model(q1, k1, v1, H_prev=None)

        # Step 2: Forward with batch size 2 (shrinking batch)
        q2 = torch.randn(2, 1, d_model)
        k2 = torch.randn(2, 1, d_model)
        v2 = torch.randn(2, 1, d_model)
        _, H2 = model(q2, k2, v2, H_prev=H1)

        assert H2.shape == (2, d_model, d_model)

