"""
A.B.S.O.L.U.T.E. PyTorch Integration — @optimize decorators
=============================================================

Replaces iterative gradient descent / manual hyperparameter tuning with
O(1) amplitude amplification via the A.B.S.O.L.U.T.E. AI Training engine.

Usage::

    from absolute_sdk import AbsoluteClient
    from absolute_sdk.pytorch import AbsoluteOptimizer

    client  = AbsoluteClient(license_key="ABS-PRO-...")
    optimize = AbsoluteOptimizer(client)

    # ── Hyperparameter Optimization ──────────────────────────────────────────
    @optimize.hyperparams(
        lr=[1e-4, 1e-3, 1e-2, 1e-1],
        batch_size=[16, 32, 64, 128],
        dropout=[0.0, 0.1, 0.2, 0.3, 0.5],
        model_type="transformer",
        task="classification",
        target="accuracy",
    )
    def train(lr, batch_size, dropout):
        # A.B.S.O.L.U.T.E. finds the global optimum; you write the training loop
        model = MyModel(dropout=dropout)
        optimizer = torch.optim.Adam(model.parameters(), lr=lr)
        return accuracy

    accuracy = train()                 # O(1) hyperopt → your training code
    print(train.optimal_params)        # {'lr': 0.001, 'batch_size': 64, ...}
    print(train.amplitude)             # dominant amplitude used for selection

    # ── Neural Architecture Search ───────────────────────────────────────────
    @optimize.nas(
        task_type="nlp",
        param_budget=7_000_000_000,
        search_space="full",
        target="balanced",
    )
    def build_model(architecture):
        # A.B.S.O.L.U.T.E. Pareto-NAS passes the optimal architecture dict
        return MyModel(
            n_layers=architecture["n_layers"],
            hidden_dim=architecture["hidden_dim"],
            n_heads=architecture["n_heads"],
        )

    model = build_model()
    print(build_model.architecture)    # full architecture spec
    print(build_model.pareto_front_size)

    # ── Weight Space Optimization ────────────────────────────────────────────
    @optimize.weight_opt(n_parameters=7_000_000_000, task_type="nlp")
    def fine_tune():
        # decorator injects: wrapper.optimal_iterations
        ...

    fine_tune()
    print(fine_tune.optimal_iterations)

Author: Inventor Mironov Mykhailo Viktorovych
"""

from __future__ import annotations

import inspect
from functools import wraps
from typing import Any, Callable, Dict, List, Optional, Union

__all__ = ["AbsoluteOptimizer"]

# kwargs that configure the optimizer, not hyperparameters to search
_RESERVED_KWARGS = frozenset({
    "model_type",
    "task",
    "target",
    "gpu_budget_h100_hours",
})


class AbsoluteOptimizer:
    """
    Decorator-based interface to the A.B.S.O.L.U.T.E. AI Training engine.

    Wraps any :class:`AbsoluteClient` and exposes ``@optimize.hyperparams``,
    ``@optimize.nas``, and ``@optimize.weight_opt`` decorators.
    """

    def __init__(self, client: Any) -> None:
        """
        Args:
            client: A configured :class:`~absolute_sdk.AbsoluteClient` instance.
        """
        self._client = client

    # ── @optimize.hyperparams ────────────────────────────────────────────────

    def hyperparams(self, **kwargs: Any) -> Callable:
        """
        Decorator factory: global hyperparameter optimisation via O(1) amplitude.

        Pass hyperparameter **choices** as keyword lists.  Reserved keys
        (``model_type``, ``task``, ``target``, ``gpu_budget_h100_hours``) configure
        the optimizer and are NOT treated as search dimensions.

        The decorated function is called with the **optimal values** injected as
        keyword arguments.  Explicit kwargs at call-time override the optimum.

        After the call the wrapper carries:
        - ``wrapper.optimal_params``  — ``dict[str, Any]`` optimal hyper-values
        - ``wrapper.hyperopt_result`` — raw API response dict
        - ``wrapper.amplitude``       — dominant amplitude used for selection
        - ``wrapper.confidence``      — Grover probability estimate
        - ``wrapper.engine``          — which engine was used
        """
        opt_cfg: Dict[str, Any] = {k: v for k, v in kwargs.items() if k in _RESERVED_KWARGS}
        hp_spec: Dict[str, List[Any]] = {
            k: list(v)
            for k, v in kwargs.items()
            if k not in _RESERVED_KWARGS and isinstance(v, (list, tuple))
        }

        def decorator(fn: Callable) -> Callable:
            @wraps(fn)
            def wrapper(*args: Any, **call_kwargs: Any) -> Any:
                hyperparams_payload = [
                    {"name": name, "choices": choices}
                    for name, choices in hp_spec.items()
                ]
                request_body: Dict[str, Any] = {
                    "hyperparams": hyperparams_payload,
                    "model_type": opt_cfg.get("model_type", "transformer"),
                    "task":       opt_cfg.get("task",       "classification"),
                    "target":     opt_cfg.get("target",     "balanced"),
                }
                if "gpu_budget_h100_hours" in opt_cfg:
                    request_body["gpu_budget_h100_hours"] = opt_cfg["gpu_budget_h100_hours"]

                data: Dict[str, Any] = wrapper._client._transport.post(
                    "/api/v1/ai/hyperopt", request_body
                )
                wrapper.hyperopt_result = data
                wrapper.optimal_params  = data.get("optimal_hyperparams", {})
                wrapper.amplitude       = data.get("amplitude", 0.0)
                wrapper.confidence      = data.get("confidence", 0.0)
                wrapper.engine          = data.get("engine", "unknown")

                merged = {**wrapper.optimal_params, **call_kwargs}
                sig = inspect.signature(fn)
                accepted = set(sig.parameters)
                filtered = {k: v for k, v in merged.items() if k in accepted}
                return fn(*args, **filtered)

            wrapper._client       = self._client
            wrapper.optimal_params  = {}
            wrapper.hyperopt_result = {}
            wrapper.amplitude       = 0.0
            wrapper.confidence      = 0.0
            wrapper.engine          = "unknown"
            wrapper.hp_spec         = hp_spec
            return wrapper

        return decorator

    # ── @optimize.nas ────────────────────────────────────────────────────────

    def nas(self, **kwargs: Any) -> Callable:
        """
        Decorator factory: Neural Architecture Search via Pareto-optimal O(1) search.

        Keyword args forwarded to ``POST /api/v1/ai/nas``:
            task_type:    "nlp" | "vision" | "multimodal" | "rl" | "tabular"
            param_budget: Maximum parameter count (e.g. 7_000_000_000)
            search_space: "full" | "transformer" | "cnn" | "hybrid"
            target:       "accuracy" | "efficiency" | "balanced"
            latency_ms:   Optional max inference latency (ms)
            memory_gb:    Optional GPU memory budget (GB)
            gpu_days_budget: Classical GPU days reference for energy report

        The decorated function receives ``architecture: dict`` as a keyword
        argument containing the Pareto-optimal architecture spec.

        After the call the wrapper carries:
        - ``wrapper.architecture``      — optimal architecture dict
        - ``wrapper.pareto_front_size`` — number of Pareto-optimal candidates
        - ``wrapper.nas_result``        — raw API response
        - ``wrapper.engine``            — engine used
        """
        nas_payload = dict(kwargs)

        def decorator(fn: Callable) -> Callable:
            @wraps(fn)
            def wrapper(*args: Any, **call_kwargs: Any) -> Any:
                data: Dict[str, Any] = wrapper._client._transport.post(
                    "/api/v1/ai/nas", nas_payload
                )
                wrapper.nas_result        = data
                wrapper.architecture      = data.get("architecture", {})
                wrapper.engine            = data.get("engine", "unknown")
                wrapper.pareto_front_size = wrapper.architecture.get("pareto_front_size", 0)

                merged = {"architecture": wrapper.architecture, **call_kwargs}
                return fn(*args, **merged)

            wrapper._client           = self._client
            wrapper.nas_result        = {}
            wrapper.architecture      = {}
            wrapper.engine            = "unknown"
            wrapper.pareto_front_size = 0
            return wrapper

        return decorator

    # ── @optimize.weight_opt ─────────────────────────────────────────────────

    def weight_opt(self, n_parameters: int, **kwargs: Any) -> Callable:
        """
        Decorator factory: weight-space optimisation without gradient descent.

        Args:
            n_parameters: Total parameter count of the model.
            task_type:    "nlp" | "vision" | "multimodal" | "rl" | "tabular"
            precision:    "fp32" | "fp16" | "bf16" | "int8"  (default "bf16")

        After the call the wrapper carries:
        - ``wrapper.optimal_iterations``  — Grover iterations k
        - ``wrapper.convergence_amplitude``
        - ``wrapper.training_days_equivalent``
        - ``wrapper.weight_opt_result``   — raw API response
        """
        payload: Dict[str, Any] = {
            "n_parameters": n_parameters,
            "task_type": kwargs.get("task_type", "nlp"),
            "precision": kwargs.get("precision", "bf16"),
        }
        for key in ("dataset_tokens", "n_gpu_equivalent", "gpu_tdp_watts"):
            if key in kwargs:
                payload[key] = kwargs[key]

        def decorator(fn: Callable) -> Callable:
            @wraps(fn)
            def wrapper(*args: Any, **call_kwargs: Any) -> Any:
                data: Dict[str, Any] = wrapper._client._transport.post(
                    "/api/v1/ai/weight_opt", payload
                )
                wrapper.weight_opt_result        = data
                wrapper.optimal_iterations       = data.get("optimal_iterations", 1)
                wrapper.convergence_amplitude    = data.get("convergence_amplitude", 0.0)
                wrapper.training_days_equivalent = data.get("training_days_equivalent", 0.0)
                wrapper.engine                   = data.get("engine", "unknown")
                return fn(*args, **call_kwargs)

            wrapper._client                  = self._client
            wrapper.weight_opt_result        = {}
            wrapper.optimal_iterations       = 0
            wrapper.convergence_amplitude    = 0.0
            wrapper.training_days_equivalent = 0.0
            wrapper.engine                   = "unknown"
            return wrapper

        return decorator
