"""
Tests for AbsoluteOptimizer — @optimize.hyperparams / .nas / .weight_opt

All HTTP calls are intercepted with unittest.mock; no server required.
"""

from unittest.mock import MagicMock, patch

import pytest

from absolute_sdk import AbsoluteClient, AbsoluteOptimizer


# ── Fixtures ───────────────────────────────────────────────────────────────────

HYPEROPT_RESPONSE = {
    "status": "success",
    "optimal_hyperparams": {"lr": 0.001, "batch_size": 64, "dropout": 0.1},
    "amplitude": 0.7654,
    "confidence": 0.9312,
    "search_space_size": 160,
    "qubits_used": 8,
    "engine": "rust_native",
    "classical_gpu_hours": 160.0,
    "energy_displaced_kwh": 112000.0,
    "co2_saved_kg": 44800.0,
    "cost_saved_usd": 13440.0,
    "computation_time_ms": 0.93,
}

NAS_RESPONSE = {
    "status": "success",
    "architecture": {
        "n_layers": 12,
        "hidden_dim": 768,
        "n_heads": 12,
        "ffn_multiplier": 4.0,
        "attention_type": "multi_head",
        "estimated_params": 125_000_000,
        "estimated_accuracy": 0.9123,
        "pareto_candidates_evaluated": 100,
        "pareto_front_size": 7,
        "search_method": "pareto_nas_o1_amplitude",
    },
    "architecture_space": "~10^18 candidates",
    "search_coverage_pct": 100.0,
    "qubits_used": 60,
    "engine": "rust_native",
    "gpu_months_equivalent": 6.0,
    "energy_displaced_mwh": 100800.0,
    "co2_saved_tonnes": 40.32,
    "cost_saved_usd": 12096.0,
    "computation_time_ms": 1.12,
}

WEIGHT_OPT_RESPONSE = {
    "status": "success",
    "optimal_iterations": 31,
    "convergence_amplitude": 0.8123,
    "estimated_accuracy_gain_pct": 3.8,
    "qubits_used": 33,
    "engine": "rust_native",
    "training_days_equivalent": 14.0,
    "energy_displaced_mwh": 2352.0,
    "co2_saved_tonnes": 0.94,
    "cost_saved_usd": 282.24,
    "computation_time_ms": 0.87,
}


def _make_client(response: dict) -> tuple:
    """Return (client, mock_transport) with .post pre-configured."""
    client = AbsoluteClient.__new__(AbsoluteClient)
    transport = MagicMock()
    transport.post.return_value = response
    client._transport = transport
    return client, transport


# ── AbsoluteOptimizer construction ─────────────────────────────────────────────

class TestAbsoluteOptimizerInit:

    def test_import(self):
        from absolute_sdk.pytorch import AbsoluteOptimizer
        assert AbsoluteOptimizer is not None

    def test_top_level_import(self):
        from absolute_sdk import AbsoluteOptimizer
        assert AbsoluteOptimizer is not None

    def test_init_stores_client(self):
        client, _ = _make_client({})
        opt = AbsoluteOptimizer(client)
        assert opt._client is client

    def test_has_hyperparams_method(self):
        client, _ = _make_client({})
        opt = AbsoluteOptimizer(client)
        assert callable(opt.hyperparams)

    def test_has_nas_method(self):
        client, _ = _make_client({})
        opt = AbsoluteOptimizer(client)
        assert callable(opt.nas)

    def test_has_weight_opt_method(self):
        client, _ = _make_client({})
        opt = AbsoluteOptimizer(client)
        assert callable(opt.weight_opt)


# ── @optimize.hyperparams ─────────────────────────────────────────────────────

class TestHyperparamsDecorator:

    def _setup(self):
        client, transport = _make_client(HYPEROPT_RESPONSE)
        return AbsoluteOptimizer(client), transport

    def test_returns_callable(self):
        opt, _ = self._setup()
        decorator = opt.hyperparams(lr=[0.001, 0.01], model_type="transformer", task="classification")
        assert callable(decorator)

    def test_decorator_wraps_function(self):
        opt, _ = self._setup()

        @opt.hyperparams(lr=[0.001, 0.01], task="classification")
        def train(lr):
            return lr

        assert callable(train)

    def test_function_name_preserved(self):
        opt, _ = self._setup()

        @opt.hyperparams(lr=[0.001, 0.01])
        def my_training_fn(lr):
            return lr

        assert my_training_fn.__name__ == "my_training_fn"

    def test_calls_hyperopt_api(self):
        opt, transport = self._setup()

        @opt.hyperparams(lr=[1e-4, 1e-3, 1e-2], batch_size=[32, 64], task="classification")
        def train(lr, batch_size):
            return lr

        train()
        transport.post.assert_called_once()
        endpoint = transport.post.call_args[0][0]
        assert "/ai/hyperopt" in endpoint

    def test_payload_contains_hyperparams(self):
        opt, transport = self._setup()

        @opt.hyperparams(lr=[1e-4, 1e-3, 1e-2], batch_size=[32, 64])
        def train(lr, batch_size):
            return (lr, batch_size)

        train()
        payload = transport.post.call_args[0][1]
        names = {hp["name"] for hp in payload["hyperparams"]}
        assert "lr" in names
        assert "batch_size" in names

    def test_reserved_kwargs_not_in_hyperparams(self):
        opt, transport = self._setup()

        @opt.hyperparams(lr=[0.001, 0.01], model_type="transformer", task="classification")
        def train(lr):
            return lr

        train()
        payload = transport.post.call_args[0][1]
        names = {hp["name"] for hp in payload["hyperparams"]}
        assert "model_type" not in names
        assert "task" not in names

    def test_model_type_forwarded(self):
        opt, transport = self._setup()

        @opt.hyperparams(lr=[0.001, 0.01], model_type="cnn", task="vision")
        def train(lr):
            return lr

        train()
        payload = transport.post.call_args[0][1]
        assert payload["model_type"] == "cnn"
        assert payload["task"] == "vision"

    def test_optimal_params_stored(self):
        opt, _ = self._setup()

        @opt.hyperparams(lr=[1e-4, 1e-3, 1e-2], batch_size=[32, 64])
        def train(lr, batch_size):
            return (lr, batch_size)

        train()
        assert train.optimal_params == HYPEROPT_RESPONSE["optimal_hyperparams"]

    def test_amplitude_stored(self):
        opt, _ = self._setup()

        @opt.hyperparams(lr=[0.001, 0.01])
        def train(lr):
            return lr

        train()
        assert train.amplitude == pytest.approx(HYPEROPT_RESPONSE["amplitude"])

    def test_confidence_stored(self):
        opt, _ = self._setup()

        @opt.hyperparams(lr=[0.001, 0.01])
        def train(lr):
            return lr

        train()
        assert train.confidence == pytest.approx(HYPEROPT_RESPONSE["confidence"])

    def test_engine_stored(self):
        opt, _ = self._setup()

        @opt.hyperparams(lr=[0.001, 0.01])
        def train(lr):
            return lr

        train()
        assert train.engine == "rust_native"

    def test_optimal_params_injected_into_fn(self):
        opt, _ = self._setup()
        received = {}

        @opt.hyperparams(lr=[1e-4, 1e-3, 1e-2], batch_size=[32, 64])
        def train(lr=None, batch_size=None, dropout=None):
            received["lr"] = lr
            received["batch_size"] = batch_size
            return received

        train()
        assert received["lr"] == 0.001
        assert received["batch_size"] == 64

    def test_call_kwargs_override_optimal(self):
        """Explicit kwargs at call-time override the A.B.S.O.L.U.T.E. optimum."""
        opt, _ = self._setup()
        received = {}

        @opt.hyperparams(lr=[1e-4, 1e-3, 1e-2])
        def train(lr=None):
            received["lr"] = lr

        train(lr=0.5)
        assert received["lr"] == 0.5

    def test_function_return_value_passed_through(self):
        opt, _ = self._setup()

        @opt.hyperparams(lr=[0.001, 0.01])
        def train(lr=None):
            return 42

        result = train()
        assert result == 42

    def test_hyperopt_result_raw_stored(self):
        opt, _ = self._setup()

        @opt.hyperparams(lr=[0.001, 0.01])
        def train(lr=None):
            return lr

        train()
        assert train.hyperopt_result["engine"] == "rust_native"
        assert "computation_time_ms" in train.hyperopt_result

    def test_initial_state_before_call(self):
        opt, _ = self._setup()

        @opt.hyperparams(lr=[0.001, 0.01])
        def train(lr=None):
            return lr

        assert train.optimal_params == {}
        assert train.amplitude == pytest.approx(0.0)

    def test_hp_spec_stored_on_wrapper(self):
        opt, _ = self._setup()

        @opt.hyperparams(lr=[0.001, 0.01], batch_size=[32, 64])
        def train(lr=None, batch_size=None):
            return lr

        assert "lr" in train.hp_spec
        assert "batch_size" in train.hp_spec


# ── @optimize.nas ─────────────────────────────────────────────────────────────

class TestNASDecorator:

    def _setup(self):
        client, transport = _make_client(NAS_RESPONSE)
        return AbsoluteOptimizer(client), transport

    def test_returns_callable(self):
        opt, _ = self._setup()
        decorator = opt.nas(task_type="nlp", param_budget=7_000_000_000)
        assert callable(decorator)

    def test_decorator_wraps_function(self):
        opt, _ = self._setup()

        @opt.nas(task_type="nlp", param_budget=7_000_000_000)
        def build_model(architecture):
            return architecture

        assert callable(build_model)

    def test_function_name_preserved(self):
        opt, _ = self._setup()

        @opt.nas(task_type="nlp", param_budget=7_000_000_000)
        def create_architecture(architecture):
            return architecture

        assert create_architecture.__name__ == "create_architecture"

    def test_calls_nas_api(self):
        opt, transport = self._setup()

        @opt.nas(task_type="nlp", param_budget=7_000_000_000)
        def build_model(architecture):
            return architecture

        build_model()
        transport.post.assert_called_once()
        endpoint = transport.post.call_args[0][0]
        assert "/ai/nas" in endpoint

    def test_architecture_injected(self):
        opt, _ = self._setup()
        received = {}

        @opt.nas(task_type="nlp", param_budget=7_000_000_000)
        def build_model(architecture):
            received["arch"] = architecture
            return architecture

        build_model()
        assert received["arch"]["n_layers"] == 12
        assert received["arch"]["hidden_dim"] == 768

    def test_architecture_stored_on_wrapper(self):
        opt, _ = self._setup()

        @opt.nas(task_type="nlp", param_budget=7_000_000_000)
        def build_model(architecture):
            return architecture

        build_model()
        assert build_model.architecture["n_heads"] == 12

    def test_pareto_front_size_stored(self):
        opt, _ = self._setup()

        @opt.nas(task_type="nlp", param_budget=7_000_000_000)
        def build_model(architecture):
            return architecture

        build_model()
        assert build_model.pareto_front_size == 7

    def test_engine_stored(self):
        opt, _ = self._setup()

        @opt.nas(task_type="vision", param_budget=1_000_000_000)
        def build_model(architecture):
            return architecture

        build_model()
        assert build_model.engine == "rust_native"

    def test_nas_result_raw_stored(self):
        opt, _ = self._setup()

        @opt.nas(task_type="nlp", param_budget=7_000_000_000)
        def build_model(architecture):
            return architecture

        build_model()
        assert build_model.nas_result["gpu_months_equivalent"] == pytest.approx(6.0)


# ── @optimize.weight_opt ──────────────────────────────────────────────────────

class TestWeightOptDecorator:

    def _setup(self):
        client, transport = _make_client(WEIGHT_OPT_RESPONSE)
        return AbsoluteOptimizer(client), transport

    def test_returns_callable(self):
        opt, _ = self._setup()
        decorator = opt.weight_opt(n_parameters=7_000_000_000)
        assert callable(decorator)

    def test_calls_weight_opt_api(self):
        opt, transport = self._setup()

        @opt.weight_opt(n_parameters=7_000_000_000, task_type="nlp")
        def fine_tune():
            return "done"

        fine_tune()
        transport.post.assert_called_once()
        endpoint = transport.post.call_args[0][0]
        assert "/ai/weight_opt" in endpoint

    def test_optimal_iterations_stored(self):
        opt, _ = self._setup()

        @opt.weight_opt(n_parameters=7_000_000_000)
        def fine_tune():
            return "done"

        fine_tune()
        assert fine_tune.optimal_iterations == 31

    def test_convergence_amplitude_stored(self):
        opt, _ = self._setup()

        @opt.weight_opt(n_parameters=7_000_000_000)
        def fine_tune():
            return "done"

        fine_tune()
        assert fine_tune.convergence_amplitude == pytest.approx(0.8123)

    def test_training_days_equivalent_stored(self):
        opt, _ = self._setup()

        @opt.weight_opt(n_parameters=7_000_000_000)
        def fine_tune():
            return "done"

        fine_tune()
        assert fine_tune.training_days_equivalent == pytest.approx(14.0)

    def test_function_still_runs(self):
        opt, _ = self._setup()
        ran = []

        @opt.weight_opt(n_parameters=7_000_000_000)
        def fine_tune():
            ran.append(True)

        fine_tune()
        assert ran == [True]

    def test_function_name_preserved(self):
        opt, _ = self._setup()

        @opt.weight_opt(n_parameters=1_000_000_000)
        def my_fine_tune():
            pass

        assert my_fine_tune.__name__ == "my_fine_tune"

    def test_initial_state_zero(self):
        opt, _ = self._setup()

        @opt.weight_opt(n_parameters=1_000_000_000)
        def fine_tune():
            pass

        assert fine_tune.optimal_iterations == 0
        assert fine_tune.convergence_amplitude == pytest.approx(0.0)
