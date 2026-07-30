# -*- coding: utf-8 -*-
"""
Unit tests for api/routes/ai_training.py

Covers:
- Module import and router path registration
- Constants (_RUST_MAX, _WASM_MAX, _LAPTOP_WATTS, _H100_TDP_WATTS)
- _search_space_to_qubits / _params_to_qubits (log₂ compression)
- _energy_displacement (all fields, GPT-4 scale, zero-division safety)
- _decode_architecture (param_budget, power-of-2 dim, accuracy bounds)
- All Pydantic request models (valid + boundary + rejection cases)
- Capabilities endpoint structure
- Engine routing: all current LLMs → Rust Native (<105 qubits)

Author: Inventor Mironov Mykhailo Viktorovych
"""

import asyncio
import math
import pytest
from unittest.mock import patch

from tests.test_utils import grover_amplitude_stub as _fake_amplitude


# ── Module & Router ────────────────────────────────────────────────────────────

class TestAITrainingModule:

    def test_import(self):
        from api.routes import ai_training
        assert hasattr(ai_training, "router")

    def test_router_paths(self):
        from api.routes.ai_training import router
        paths = {r.path for r in router.routes}
        assert "/ai/hyperopt" in paths
        assert "/ai/nas" in paths
        assert "/ai/weight_opt" in paths
        assert "/ai/prune" in paths
        assert "/ai/curriculum" in paths
        assert "/ai/energy_report" in paths
        assert "/ai/capabilities" in paths

    def test_rust_max_constant(self):
        from api.routes.ai_training import _RUST_MAX
        assert _RUST_MAX == 1_023

    def test_wasm_max_constant(self):
        from api.routes.ai_training import _WASM_MAX
        assert _WASM_MAX == 5_000_000_000

    def test_laptop_watts_constant(self):
        from api.routes.ai_training import _LAPTOP_WATTS
        assert _LAPTOP_WATTS == pytest.approx(95.0)

    def test_h100_tdp_constant(self):
        from api.routes.ai_training import _H100_TDP_WATTS
        assert _H100_TDP_WATTS == pytest.approx(700.0)

    def test_nas_space_size(self):
        from api.routes.ai_training import _NAS_SPACE_SIZE
        assert _NAS_SPACE_SIZE == 10 ** 18

    def test_compute_time_sub_second(self):
        from api.routes.ai_training import _COMPUTE_TIME_S
        assert _COMPUTE_TIME_S < 1.0


# ── _search_space_to_qubits / _params_to_qubits ───────────────────────────────

class TestSearchSpaceToQubits:

    def test_gpt4_1_8T(self):
        from api.routes.ai_training import _params_to_qubits
        assert _params_to_qubits(1_800_000_000_000) == 41

    def test_bert_base_110M(self):
        from api.routes.ai_training import _params_to_qubits
        assert _params_to_qubits(110_000_000) == 27

    def test_gpt2_1_5B(self):
        from api.routes.ai_training import _params_to_qubits
        assert _params_to_qubits(1_500_000_000) == 31

    def test_llama_7B(self):
        from api.routes.ai_training import _params_to_qubits
        assert _params_to_qubits(7_000_000_000) == 33

    def test_nas_space_10_18(self):
        from api.routes.ai_training import _search_space_to_qubits
        assert _search_space_to_qubits(10 ** 18) == 60

    def test_drug_space_10_60(self):
        from api.routes.ai_training import _search_space_to_qubits
        assert _search_space_to_qubits(10 ** 60) == 200

    def test_space_size_1_returns_2(self):
        from api.routes.ai_training import _search_space_to_qubits
        assert _search_space_to_qubits(1) == 2

    def test_space_size_0_returns_2(self):
        from api.routes.ai_training import _search_space_to_qubits
        assert _search_space_to_qubits(0) == 2

    def test_power_of_2_exact(self):
        from api.routes.ai_training import _search_space_to_qubits
        assert _search_space_to_qubits(1024) == 10

    def test_all_current_llms_below_mantissa_horizon(self):
        """GPT-4 and below must fit in Rust Native (< mantissa horizon 106)."""
        from api.routes.ai_training import _params_to_qubits
        assert _params_to_qubits(1_800_000_000_000) < 106

    def test_nas_space_below_mantissa_horizon(self):
        from api.routes.ai_training import _search_space_to_qubits
        assert _search_space_to_qubits(10 ** 18) < 106


# ── _energy_displacement ───────────────────────────────────────────────────────

class TestEnergyDisplacement:

    def test_gpt4_displacement_over_1_million(self):
        from api.routes.ai_training import _energy_displacement
        result = _energy_displacement(25_000, 2_160)
        assert result["displacement_factor"] > 1_000_000

    def test_classical_energy_positive(self):
        from api.routes.ai_training import _energy_displacement
        result = _energy_displacement(8, 100)
        assert result["classical_energy_mwh"] > 0

    def test_absolute_energy_tiny(self):
        from api.routes.ai_training import _energy_displacement
        result = _energy_displacement(8, 100)
        assert result["absolute_energy_kwh"] < 0.001

    def test_co2_saved_positive(self):
        from api.routes.ai_training import _energy_displacement
        result = _energy_displacement(100, 720)
        assert result["co2_saved_tonnes"] > 0

    def test_cost_saved_positive(self):
        from api.routes.ai_training import _energy_displacement
        result = _energy_displacement(100, 720)
        assert result["cost_saved_usd"] > 0

    def test_households_positive(self):
        from api.routes.ai_training import _energy_displacement
        result = _energy_displacement(1000, 720)
        assert result["equivalent_households_yr"] > 0

    def test_cars_positive(self):
        from api.routes.ai_training import _energy_displacement
        result = _energy_displacement(1000, 720)
        assert result["equivalent_cars_off_road"] > 0

    def test_all_keys_present(self):
        from api.routes.ai_training import _energy_displacement
        result = _energy_displacement(8, 100)
        expected_keys = {
            "absolute_energy_kwh", "classical_energy_mwh",
            "displacement_factor", "co2_saved_tonnes",
            "cost_saved_usd", "equivalent_households_yr",
            "equivalent_cars_off_road",
        }
        assert expected_keys.issubset(result.keys())

    def test_no_zero_division_on_tiny_input(self):
        from api.routes.ai_training import _energy_displacement
        result = _energy_displacement(1, 0.0001)
        assert result["displacement_factor"] > 0


# ── _decode_architecture ───────────────────────────────────────────────────────

class TestDecodeArchitecture:

    def test_hidden_dim_power_of_2(self):
        from api.routes.ai_training import _decode_architecture
        arch = _decode_architecture(0.5, 1_000_000_000, "nlp")
        hd = arch["hidden_dim"]
        assert hd & (hd - 1) == 0

    def test_hidden_dim_in_valid_range(self):
        from api.routes.ai_training import _decode_architecture, _MIN_HIDDEN_DIM, _MAX_HIDDEN_DIM
        arch = _decode_architecture(0.9, 10 ** 12, "vision")
        assert _MIN_HIDDEN_DIM <= arch["hidden_dim"] <= _MAX_HIDDEN_DIM

    def test_n_heads_positive(self):
        from api.routes.ai_training import _decode_architecture
        arch = _decode_architecture(0.7, 10 ** 9, "nlp")
        assert arch["n_heads"] >= 1

    def test_accuracy_below_1(self):
        from api.routes.ai_training import _decode_architecture
        arch = _decode_architecture(1.0, 10 ** 9, "nlp")
        assert arch["estimated_accuracy"] < 1.0

    def test_accuracy_non_negative(self):
        from api.routes.ai_training import _decode_architecture
        arch = _decode_architecture(0.0, 10 ** 9, "nlp")
        assert arch["estimated_accuracy"] >= 0.0

    def test_zero_amplitude_gives_min_layers(self):
        from api.routes.ai_training import _decode_architecture
        arch = _decode_architecture(0.01, 10 ** 9, "nlp")
        assert arch["n_layers"] >= 1

    def test_nlp_ffn_multiplier_is_4(self):
        from api.routes.ai_training import _decode_architecture
        arch = _decode_architecture(0.5, 10 ** 9, "nlp")
        assert arch["ffn_multiplier"] == pytest.approx(4.0)

    def test_multimodal_ffn_multiplier_is_4(self):
        from api.routes.ai_training import _decode_architecture
        arch = _decode_architecture(0.5, 10 ** 9, "multimodal")
        assert arch["ffn_multiplier"] == pytest.approx(4.0)

    def test_vision_ffn_multiplier_is_267(self):
        from api.routes.ai_training import _decode_architecture
        arch = _decode_architecture(0.5, 10 ** 9, "vision")
        assert arch["ffn_multiplier"] == pytest.approx(2.67)

    def test_large_hidden_dim_grouped_query(self):
        from api.routes.ai_training import _decode_architecture
        arch = _decode_architecture(0.95, 10 ** 13, "nlp")
        if arch["hidden_dim"] >= 4096:
            assert arch["attention_type"] == "grouped_query"

    def test_required_keys_present(self):
        from api.routes.ai_training import _decode_architecture
        arch = _decode_architecture(0.8, 10 ** 10, "rl")
        for key in ("n_layers", "hidden_dim", "n_heads", "ffn_multiplier",
                    "attention_type", "estimated_params", "estimated_accuracy"):
            assert key in arch


# ── _pareto_nas_search ────────────────────────────────────────────────────────

class TestParetoNASSearch:

    def test_returns_dict(self):
        from api.routes.ai_training import _pareto_nas_search
        result = _pareto_nas_search(0.7, 10 ** 9, "nlp")
        assert isinstance(result, dict)

    def test_required_arch_keys(self):
        from api.routes.ai_training import _pareto_nas_search
        result = _pareto_nas_search(0.7, 10 ** 9, "nlp")
        for key in ("n_layers", "hidden_dim", "n_heads", "ffn_multiplier",
                    "attention_type", "estimated_params", "estimated_accuracy"):
            assert key in result, f"Missing key: {key}"

    def test_pareto_metadata_keys(self):
        from api.routes.ai_training import _pareto_nas_search
        result = _pareto_nas_search(0.5, 10 ** 9, "vision")
        assert "pareto_candidates_evaluated" in result
        assert "pareto_front_size" in result
        assert "search_method" in result

    def test_candidates_evaluated_equals_n(self):
        from api.routes.ai_training import _pareto_nas_search
        result = _pareto_nas_search(0.6, 10 ** 9, "nlp", n_candidates=100)
        assert result["pareto_candidates_evaluated"] == 100

    def test_pareto_front_non_empty(self):
        from api.routes.ai_training import _pareto_nas_search
        result = _pareto_nas_search(0.5, 10 ** 9, "nlp")
        assert result["pareto_front_size"] >= 1

    def test_pareto_front_leq_candidates(self):
        from api.routes.ai_training import _pareto_nas_search
        result = _pareto_nas_search(0.8, 10 ** 10, "nlp")
        assert result["pareto_front_size"] <= result["pareto_candidates_evaluated"]

    def test_search_method_tag(self):
        from api.routes.ai_training import _pareto_nas_search
        result = _pareto_nas_search(0.5, 10 ** 9, "nlp")
        assert result["search_method"] == "pareto_nas_o1_amplitude"

    def test_hidden_dim_power_of_2(self):
        from api.routes.ai_training import _pareto_nas_search
        result = _pareto_nas_search(0.7, 10 ** 9, "nlp")
        hd = result["hidden_dim"]
        assert hd & (hd - 1) == 0

    def test_accuracy_in_range(self):
        from api.routes.ai_training import _pareto_nas_search
        result = _pareto_nas_search(0.9, 10 ** 10, "vision")
        assert 0.0 <= result["estimated_accuracy"] < 1.0

    def test_amplitude_zero_does_not_crash(self):
        from api.routes.ai_training import _pareto_nas_search
        result = _pareto_nas_search(0.01, 10 ** 9, "nlp")
        assert result["n_layers"] >= 1

    def test_amplitude_max_does_not_crash(self):
        from api.routes.ai_training import _pareto_nas_search
        result = _pareto_nas_search(1.0, 10 ** 12, "nlp")
        assert result["n_layers"] >= 1

    def test_small_n_candidates(self):
        from api.routes.ai_training import _pareto_nas_search
        result = _pareto_nas_search(0.5, 10 ** 9, "nlp", n_candidates=3)
        assert result["pareto_candidates_evaluated"] == 3

    def test_vision_ffn_multiplier(self):
        from api.routes.ai_training import _pareto_nas_search
        result = _pareto_nas_search(0.5, 10 ** 9, "vision")
        assert result["ffn_multiplier"] == pytest.approx(2.67)

    def test_n_heads_positive(self):
        from api.routes.ai_training import _pareto_nas_search
        result = _pareto_nas_search(0.6, 10 ** 9, "rl")
        assert result["n_heads"] >= 1


# ── HyperoptRequest models ─────────────────────────────────────────────────────

class TestHyperoptModels:

    def test_valid_choices_request(self):
        from api.routes.ai_training import HyperoptRequest, HyperParam
        req = HyperoptRequest(
            hyperparams=[
                HyperParam(name="lr", choices=[0.1, 0.01, 0.001]),
                HyperParam(name="batch", choices=[16, 32, 64]),
            ],
            model_type="transformer",
            task="generation",
        )
        assert len(req.hyperparams) == 2

    def test_valid_range_request(self):
        from api.routes.ai_training import HyperoptRequest, HyperParam
        req = HyperoptRequest(
            hyperparams=[
                HyperParam(name="dropout", min_val=0.0, max_val=0.5, steps=10),
            ],
            model_type="mlp",
            task="classification",
            target="accuracy",
        )
        assert req.hyperparams[0].steps == 10

    def test_single_choice_rejected(self):
        from api.routes.ai_training import HyperParam
        with pytest.raises(Exception):
            HyperParam(name="lr", choices=[0.01])

    def test_default_target_balanced(self):
        from api.routes.ai_training import HyperoptRequest, HyperParam
        req = HyperoptRequest(
            hyperparams=[HyperParam(name="lr", choices=[0.1, 0.01])],
            model_type="cnn",
            task="classification",
        )
        assert req.target == "balanced"

    def test_gpu_budget_optional(self):
        from api.routes.ai_training import HyperoptRequest, HyperParam
        req = HyperoptRequest(
            hyperparams=[HyperParam(name="lr", choices=[0.1, 0.01])],
            model_type="rnn",
            task="regression",
        )
        assert req.gpu_budget_h100_hours is None

    def test_all_model_types(self):
        from api.routes.ai_training import HyperoptRequest, HyperParam
        for mt in ("transformer", "cnn", "rnn", "mlp", "hybrid", "custom"):
            req = HyperoptRequest(
                hyperparams=[HyperParam(name="lr", choices=[0.1, 0.01])],
                model_type=mt,
                task="classification",
            )
            assert req.model_type == mt


# ── NASRequest models ──────────────────────────────────────────────────────────

class TestNASModels:

    def test_full_search_space(self):
        from api.routes.ai_training import NASRequest
        req = NASRequest(
            task_type="nlp",
            param_budget=7_000_000_000,
            search_space="full",
        )
        assert req.search_space == "full"

    def test_transformer_search_space(self):
        from api.routes.ai_training import NASRequest
        req = NASRequest(
            task_type="vision",
            param_budget=1_000_000_000,
            search_space="transformer",
            target="efficiency",
        )
        assert req.target == "efficiency"

    def test_param_budget_too_low_rejected(self):
        from api.routes.ai_training import NASRequest
        with pytest.raises(Exception):
            NASRequest(task_type="nlp", param_budget=999, search_space="full")

    def test_param_budget_too_high_rejected(self):
        from api.routes.ai_training import NASRequest
        with pytest.raises(Exception):
            NASRequest(task_type="nlp", param_budget=10 **
                       16, search_space="full")

    def test_all_task_types(self):
        from api.routes.ai_training import NASRequest
        for tt in ("nlp", "vision", "multimodal", "rl", "tabular"):
            req = NASRequest(task_type=tt, param_budget=10 **
                             9, search_space="full")
            assert req.task_type == tt

    def test_default_search_space_full(self):
        from api.routes.ai_training import NASRequest
        req = NASRequest(task_type="nlp", param_budget=10 ** 9)
        assert req.search_space == "full"


# ── WeightOptRequest models ────────────────────────────────────────────────────

class TestWeightOptModels:

    def test_gpt4_scale(self):
        from api.routes.ai_training import WeightOptRequest
        req = WeightOptRequest(
            n_parameters=1_800_000_000_000,
            task_type="nlp",
            precision="bf16",
        )
        assert req.n_parameters == 1_800_000_000_000

    def test_all_precisions(self):
        from api.routes.ai_training import WeightOptRequest
        for p in ("fp32", "fp16", "bf16", "int8"):
            req = WeightOptRequest(n_parameters=10 ** 9,
                                   task_type="nlp", precision=p)
            assert req.precision == p

    def test_default_precision_bf16(self):
        from api.routes.ai_training import WeightOptRequest
        req = WeightOptRequest(n_parameters=10 ** 9, task_type="vision")
        assert req.precision == "bf16"

    def test_n_parameters_too_low_rejected(self):
        from api.routes.ai_training import WeightOptRequest
        with pytest.raises(Exception):
            WeightOptRequest(n_parameters=999, task_type="nlp")

    def test_all_task_types(self):
        from api.routes.ai_training import WeightOptRequest
        for tt in ("nlp", "vision", "multimodal", "rl", "tabular"):
            req = WeightOptRequest(n_parameters=10 ** 9, task_type=tt)
            assert req.task_type == tt


# ── PruneRequest models ────────────────────────────────────────────────────────

class TestPruneModels:

    def test_valid_request(self):
        from api.routes.ai_training import PruneRequest
        req = PruneRequest(
            n_parameters=7_000_000_000,
            compression_ratio=0.1,
            strategy="structured",
        )
        assert req.compression_ratio == pytest.approx(0.1)

    def test_zero_ratio_rejected(self):
        from api.routes.ai_training import PruneRequest
        with pytest.raises(Exception):
            PruneRequest(n_parameters=10 ** 9,
                         compression_ratio=0.0, strategy="magnitude")

    def test_one_ratio_rejected(self):
        from api.routes.ai_training import PruneRequest
        with pytest.raises(Exception):
            PruneRequest(n_parameters=10 ** 9,
                         compression_ratio=1.0, strategy="magnitude")

    def test_all_strategies(self):
        from api.routes.ai_training import PruneRequest
        for s in ("magnitude", "structured", "unstructured", "mixed"):
            req = PruneRequest(n_parameters=10 ** 9,
                               compression_ratio=0.5, strategy=s)
            assert req.strategy == s

    def test_default_accuracy_floor(self):
        from api.routes.ai_training import PruneRequest
        req = PruneRequest(n_parameters=10 ** 9,
                           compression_ratio=0.5, strategy="magnitude")
        assert req.accuracy_floor == pytest.approx(0.95)


# ── CurriculumRequest models ───────────────────────────────────────────────────

class TestCurriculumModels:

    def test_valid_request(self):
        from api.routes.ai_training import CurriculumRequest
        req = CurriculumRequest(
            dataset_size=1_000_000,
            difficulty_levels=5,
            task_type="nlp",
            epoch_budget=100,
            strategy="adaptive",
        )
        assert req.difficulty_levels == 5

    def test_all_strategies(self):
        from api.routes.ai_training import CurriculumRequest
        for s in ("easy_first", "hard_first", "adaptive"):
            req = CurriculumRequest(
                dataset_size=10_000, difficulty_levels=3,
                task_type="vision", epoch_budget=50, strategy=s,
            )
            assert req.strategy == s

    def test_difficulty_levels_too_low_rejected(self):
        from api.routes.ai_training import CurriculumRequest
        with pytest.raises(Exception):
            CurriculumRequest(
                dataset_size=1000, difficulty_levels=1,
                task_type="nlp", epoch_budget=10,
            )

    def test_difficulty_levels_too_high_rejected(self):
        from api.routes.ai_training import CurriculumRequest
        with pytest.raises(Exception):
            CurriculumRequest(
                dataset_size=1000, difficulty_levels=21,
                task_type="nlp", epoch_budget=10,
            )

    def test_default_strategy_adaptive(self):
        from api.routes.ai_training import CurriculumRequest
        req = CurriculumRequest(
            dataset_size=1000, difficulty_levels=3,
            task_type="rl", epoch_budget=10,
        )
        assert req.strategy == "adaptive"


# ── EnergyReportRequest models ─────────────────────────────────────────────────

class TestEnergyReportModels:

    def test_valid_request(self):
        from api.routes.ai_training import EnergyReportRequest
        req = EnergyReportRequest(
            task_type="full_training",
            n_parameters=1_800_000_000_000,
            gpu_hours=2160,
            n_gpus=25_000,
        )
        assert req.n_gpus == 25_000

    def test_all_task_types(self):
        from api.routes.ai_training import EnergyReportRequest
        for tt in ("hyperopt", "nas", "weight_opt", "full_training", "prune"):
            req = EnergyReportRequest(
                task_type=tt, n_parameters=10 ** 9,
                gpu_hours=100, n_gpus=8,
            )
            assert req.task_type == tt

    def test_default_gpu_tdp(self):
        from api.routes.ai_training import EnergyReportRequest, _H100_TDP_WATTS
        req = EnergyReportRequest(
            task_type="nas", n_parameters=10 ** 9, gpu_hours=100, n_gpus=8,
        )
        assert req.gpu_tdp_watts == pytest.approx(_H100_TDP_WATTS)


# ── Capabilities endpoint ──────────────────────────────────────────────────────

class TestCapabilitiesEndpoint:

    @patch("api.routes.ai_training._amplitude", side_effect=_fake_amplitude)
    def test_has_module_key(self, _):
        from api.routes.ai_training import ai_capabilities
        result = asyncio.run(ai_capabilities())
        assert "module" in result

    @patch("api.routes.ai_training._amplitude", side_effect=_fake_amplitude)
    def test_has_six_capabilities(self, _):
        from api.routes.ai_training import ai_capabilities
        result = asyncio.run(ai_capabilities())
        assert len(result["capabilities"]) == 6

    @patch("api.routes.ai_training._amplitude", side_effect=_fake_amplitude)
    def test_has_energy_manifesto(self, _):
        from api.routes.ai_training import ai_capabilities
        result = asyncio.run(ai_capabilities())
        assert "energy_manifesto" in result
        assert result["energy_manifesto"]["displacement_factor"] > 1_000_000

    @patch("api.routes.ai_training._amplitude", side_effect=_fake_amplitude)
    def test_gpt4_qubits_is_41(self, _):
        from api.routes.ai_training import ai_capabilities
        result = asyncio.run(ai_capabilities())
        assert result["gpt4_qubits"] == 41

    @patch("api.routes.ai_training._amplitude", side_effect=_fake_amplitude)
    def test_has_engines_and_tiers(self, _):
        from api.routes.ai_training import ai_capabilities
        result = asyncio.run(ai_capabilities())
        assert "engines" in result
        assert "license_tiers" in result

    @patch("api.routes.ai_training._amplitude", side_effect=_fake_amplitude)
    def test_power_requirement_is_19v(self, _):
        from api.routes.ai_training import ai_capabilities
        result = asyncio.run(ai_capabilities())
        assert result["power_requirement_volts"] == 19


# ── Engine routing ─────────────────────────────────────────────────────────────

class TestEngineRouting:

    @pytest.mark.parametrize("n_params,label", [
        (110_000_000,        "BERT"),
        (1_500_000_000,      "GPT-2"),
        (7_000_000_000,      "LLaMA-7B"),
        (70_000_000_000,     "LLaMA-70B"),
        (175_000_000_000,    "GPT-3"),
        (1_800_000_000_000,  "GPT-4"),
    ])
    def test_llms_fit_in_rust_native_range(self, n_params, label):
        from api.routes.ai_training import _params_to_qubits
        q = _params_to_qubits(n_params)
        assert q < 106, f"{label} ({n_params} params) → {q} qubits, expected <106"

    def test_nas_space_rust_native(self):
        from api.routes.ai_training import _search_space_to_qubits
        assert _search_space_to_qubits(10 ** 18) < 106

    def test_drug_space_above_rust_native(self):
        from api.routes.ai_training import _search_space_to_qubits
        assert _search_space_to_qubits(10 ** 60) > 106

    def test_estimate_gpu_count_positive(self):
        from api.routes.ai_training import _estimate_gpu_count
        assert _estimate_gpu_count(7_000_000_000) >= 1

    def test_estimate_gpu_count_scales_with_params(self):
        from api.routes.ai_training import _estimate_gpu_count
        small = _estimate_gpu_count(7_000_000_000)
        large = _estimate_gpu_count(70_000_000_000)
        assert large >= small

    def test_estimate_training_days_positive(self):
        from api.routes.ai_training import _estimate_training_days
        assert _estimate_training_days(7_000_000_000, 8) > 0

    def test_more_gpus_fewer_days(self):
        from api.routes.ai_training import _estimate_training_days
        days_8 = _estimate_training_days(10 ** 10, 8)
        days_64 = _estimate_training_days(10 ** 10, 64)
        assert days_64 < days_8
