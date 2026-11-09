"""
Smoke tests for up poincare / up ricci / up riemann CLI commands.

These test the cmd_* functions via argparse.Namespace (no live HTTP, no subprocess).
Core modules are injected via sys.modules to bypass numpy dependency in this venv.
"""

import argparse
import importlib.util
import math
import sys
import types
from pathlib import Path

# up-cli/tests -> up-cli/src
_UPCLI_SRC = Path(__file__).parent.parent / "src"
_ABS_ROOT   = Path(__file__).parent.parent.parent
sys.path.insert(0, str(_UPCLI_SRC))

# ── Pre-inject core modules to bypass numpy dependency ────────────────────────

# core package placeholder (bypasses core/__init__.py)
_core_pkg = types.ModuleType("core")
sys.modules["core"] = _core_pkg

# core.poincare_disk_metric — loads fine without numpy
def _load_direct(mod_name: str, path: Path):
    spec = importlib.util.spec_from_file_location(mod_name, path)
    mod  = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = mod
    spec.loader.exec_module(mod)
    return mod

_load_direct("core.poincare_disk_metric",
             _ABS_ROOT / "core" / "poincare_disk_metric.py")

# core.riemann_sphere — needs numpy; provide a minimal stub
_rs = types.ModuleType("core.riemann_sphere")

def _vqe_gradient_atlas(epsilon: float, theta: float) -> float:
    if abs(epsilon) < 1e-7:
        return 16 * epsilon * theta**2
    return 16 * epsilon * theta * math.sin(4 * epsilon * theta)

def _vqe_gradient_chain_rule(epsilon: float, theta: float, d_eps: float) -> float:
    return _vqe_gradient_atlas(epsilon, theta) * d_eps

def _check_gradient_stability(epsilon: float = 0.0, theta: float = 0.5,
                               variations=None, epsilon_range=None,
                               num_points: int = 100, **kw):
    e_val = epsilon if epsilon_range is None else max(abs(epsilon_range[0]), abs(epsilon_range[1]))
    g = abs(_vqe_gradient_atlas(e_val, theta))
    return {"stable": True, "max_grad": g,
            "max_gradient": g, "min_gradient": 0.0,
            "continuity_error": 0.0, "at_zero": 0.0}

_rs.vqe_gradient_atlas       = _vqe_gradient_atlas
_rs.vqe_gradient_chain_rule  = _vqe_gradient_chain_rule
_rs.check_gradient_stability = _check_gradient_stability
sys.modules["core.riemann_sphere"] = _rs

# core.ricci_flow — numpy-only (no other exotic deps), loads fine directly.
# NOTE: a bare MagicMock() stub here previously broke cmd_ricci at runtime:
# `smoothed, iterations, history = ricci_flow_smooth(...)` unpacked the
# auto-generated MagicMock call-result, whose default __iter__ yields zero
# items -> "ValueError: not enough values to unpack (expected 3, got 0)".
# The comment that used to justify the stub ("numpy is absent") is false in
# this environment (numpy is installed), so cmd_ricci always reaches the
# real call and needs a real 3-tuple back.
_load_direct("core.ricci_flow",
             _ABS_ROOT / "core" / "ricci_flow.py")

import pytest
from up import cmd_poincare, cmd_ricci, cmd_riemann, build_parser


# ── helpers ───────────────────────────────────────────────────────────────────

def _poincare_args(**kw):
    defaults = dict(qubits=None, json=False)
    defaults.update(kw)
    return argparse.Namespace(**defaults)


def _ricci_args(**kw):
    defaults = dict(grid="5x5", max_iter=10, tol=1e-4, lr=0.01, seed=0,
                    verbose=False, json=False)
    defaults.update(kw)
    return argparse.Namespace(**defaults)


def _riemann_args(**kw):
    defaults = dict(epsilon=0.0, theta=0.5, d_eps_d_omega=None,
                    stability=False, json=False)
    defaults.update(kw)
    return argparse.Namespace(**defaults)


# ── cmd_poincare ──────────────────────────────────────────────────────────────

class TestCmdPoincare:
    def test_returns_int(self):
        rc = cmd_poincare(_poincare_args())
        assert isinstance(rc, int)

    def test_no_qubits_returns_zero(self):
        rc = cmd_poincare(_poincare_args(qubits=None))
        assert rc == 0

    def test_qubits_1023_returns_zero(self):
        rc = cmd_poincare(_poincare_args(qubits=1023))
        assert rc == 0

    def test_qubits_1_returns_zero(self):
        rc = cmd_poincare(_poincare_args(qubits=1))
        assert rc == 0

    def test_qubits_5e9_returns_zero(self):
        rc = cmd_poincare(_poincare_args(qubits=5_000_000_000))
        assert rc == 0

    def test_json_mode_returns_zero(self):
        rc = cmd_poincare(_poincare_args(qubits=100, json=True))
        assert rc == 0

    def test_parser_registers_poincare(self):
        parser = build_parser()
        args = parser.parse_args(["poincare", "--qubits", "512"])
        assert args.qubits == 512

    def test_parser_poincare_no_qubits_default(self):
        parser = build_parser()
        args = parser.parse_args(["poincare"])
        assert args.qubits is None

    def test_parser_poincare_json_flag(self):
        parser = build_parser()
        args = parser.parse_args(["poincare", "--json"])
        assert args.json is True


# ── cmd_ricci ─────────────────────────────────────────────────────────────────

class TestCmdRicci:
    def test_returns_int(self):
        rc = cmd_ricci(_ricci_args())
        assert isinstance(rc, int)

    def test_returns_zero_or_one(self):
        rc = cmd_ricci(_ricci_args(grid="5x5", max_iter=5))
        assert rc in (0, 1)

    def test_1d_grid_accepted(self):
        rc = cmd_ricci(_ricci_args(grid="8", max_iter=5))
        assert rc in (0, 1)

    def test_parser_registers_ricci(self):
        parser = build_parser()
        args = parser.parse_args(["ricci", "--grid", "10x10", "--max-iter", "50"])
        assert args.grid == "10x10"
        assert args.max_iter == 50

    def test_parser_ricci_defaults(self):
        parser = build_parser()
        args = parser.parse_args(["ricci"])
        assert args.tol == 1e-6
        assert args.lr == 0.01
        assert args.seed == 42


# ── cmd_riemann ───────────────────────────────────────────────────────────────

class TestCmdRiemann:
    def test_returns_int(self):
        rc = cmd_riemann(_riemann_args())
        assert isinstance(rc, int)

    def test_default_args_returns_zero(self):
        rc = cmd_riemann(_riemann_args())
        assert rc == 0

    def test_epsilon_nonzero(self):
        rc = cmd_riemann(_riemann_args(epsilon=0.1, theta=0.5))
        assert rc == 0

    def test_epsilon_very_small(self):
        rc = cmd_riemann(_riemann_args(epsilon=1e-10, theta=0.5))
        assert rc == 0

    def test_with_d_eps_d_omega(self):
        rc = cmd_riemann(_riemann_args(epsilon=0.1, theta=0.5, d_eps_d_omega=0.3))
        assert rc == 0

    def test_stability_flag(self):
        rc = cmd_riemann(_riemann_args(stability=True, epsilon=0.05, theta=0.5))
        assert rc == 0

    def test_parser_registers_riemann(self):
        parser = build_parser()
        args = parser.parse_args(["riemann", "--epsilon", "0.1", "--theta", "1.0"])
        assert args.epsilon == pytest.approx(0.1)
        assert args.theta == pytest.approx(1.0)

    def test_parser_riemann_defaults(self):
        parser = build_parser()
        args = parser.parse_args(["riemann"])
        assert args.epsilon == pytest.approx(0.0)
        assert args.theta == pytest.approx(0.5)
        assert args.d_eps_d_omega is None
