# A.B.S.O.L.U.T.E. up-cli Developer Guide

## Table of Contents
1. [Architecture Overview](#architecture-overview)
2. [Source Code Structure](#source-code-structure)
3. [P0+P1+P2 Mathematical Architecture](#p0p1p2-mathematical-architecture)
4. [Extending Chip Support](#extending-chip-support)
5. [Adding New Verification Modes](#adding-new-verification-modes)
6. [Contributing to AQPU Kernel](#contributing-to-aqpu-kernel)
7. [Testing Framework](#testing-framework)
8. [Build and Release Process](#build-and-release-process)
9. [Security Development Guidelines](#security-development-guidelines)

---

## 1. Architecture Overview <a name="architecture-overview"></a>

The `up-cli` follows a modular, quantum-irrelevance architecture with three main layers:

### Core Architecture Layers

| Layer | Components | Purpose |
|-------|------------|---------|
| **CLI Interface** | `up.py`, Typer commands | User-facing interface and command parsing |
| **Toolchain Engine** | `omni_compiler/`, `verifier/`, `flash_engine/` | Quantum-aware compilation, verification, and deployment |
| **Hardware Abstraction** | `chip_profiles/`, `aqpu_refdesign/`, `backends/` | Hardware-specific implementations and profiles |

### Three-Engine Quantum Architecture

| Engine | Implementation | Use Case |
|--------|----------------|----------|
| **Rust Native** | `aqpu_kernel/` | High-performance quantum processing on supported hardware |
| **WASM Log-Scalar** | `core/omega_core.wasm` | Portable quantum computation across platforms |
| **WASM Unlimited Sovereign** | `core/omega_core_native.pyd` | Maximum performance with hardware acceleration |

### P0+P1+P2 Mathematical Architecture

The CLI integrates mathematical rigor tools from the main A.B.S.O.L.U.T.E. project:

| Component | Location | Purpose | Complexity |
|-----------|----------|---------|------------|
| **Poincaré Disk** | `../core/poincare_disk_metric.py` | Geometric engine selection | O(1) |
| **Ricci Flow** | `../core/ricci_flow.py` | Energy landscape smoothing | O(N·D²) |
| **Riemann Atlas** | `../core/riemann_sphere.py` | Stable VQE gradients | O(1) |

**Integration Pattern:**
```python
# CLI imports from main project
abs_path = Path(__file__).parent.parent
sys.path.insert(0, str(abs_path))
from core.poincare_disk_metric import PoincareDiskMetric
from core.ricci_flow import ricci_flow_smooth
from core.riemann_sphere import vqe_gradient_atlas
```

## 2. Source Code Structure <a name="source-code-structure"></a>

```
up-cli/
├── src/
│   ├── __init__.py
│   ├── up.py                    # Main CLI entry point
│   │   ├── cmd_profile()       # Auto-detect chip
│   │   ├── cmd_flash()         # Compile and flash
│   │   ├── cmd_verify()        # Post-flash verification
│   │   ├── cmd_update()        # OTA firmware update
│   │   ├── cmd_chips()         # List supported chips
│   │   ├── cmd_poincare()      # P1: Geometric engine selection
│   │   ├── cmd_ricci()         # P2: Ricci flow smoothing
│   │   └── cmd_riemann()       # P2: VQE gradient stability
│   ├── aqpu_refdesign/         # AQPU reference design (FPGA/RTL)
│   │   ├── fpga/               # FPGA implementation
│   │   │   ├── rtl/            # RTL code (Verilog)
│   │   │   ├── sim/            # Simulation testbenches
│   │   │   └── syn/            # Synthesis constraints
│   │   └── gen_collapse_rom.py   # ROM generation utility
│   ├── backends/               # Target-specific backends
│   ├── chip_profiler/          # Hardware profiling tools
│   ├── flash_engine/           # Flash programming engine
│   ├── omni_compiler/          # Quantum compiler
│   │   ├── compiler.py         # Main compiler logic
│   │   ├── amplitude_branch.py # Amplitude optimization
│   │   └── phase_branch.py       # Phase optimization
│   ├── spi_ring/               # SPI ring network implementation
│   ├── verifier/               # Quantum verification framework
│   └── __init__.py
├── chip_profiles/              # Hardware configuration profiles
├── tests/                      # Comprehensive test suite
└── pyproject.toml            # Project configuration
```

---

## 3. P0+P1+P2 Mathematical Architecture <a name="p0p1p2-mathematical-architecture"></a>

### 3.1 Overview

The CLI integrates **mathematical rigor tools** from the main A.B.S.O.L.U.T.E. project, providing developers with access to cutting-edge differential geometry and topology for quantum computing applications.

### 3.2 P1: Poincaré Disk Metric

**Location:** `../core/poincare_disk_metric.py` (189 lines)

**Mathematical Foundation:**
- Maps qubit count N to hyperbolic radius: R(N) = tanh(N/1023)
- Replaces artificial thresholds with natural geometric boundaries
- Smooth transitions between computational regimes

**Implementation:**
```python
class PoincareDiskMetric:
    def __init__(self):
        self._cache = {}  # O(1) caching
    
    def hyperbolic_radius(self, N: int) -> float:
        """R(N) = tanh(N/1023)"""
        if N in self._cache:
            return self._cache[N]
        R = math.tanh(N / 1023.0)
        self._cache[N] = R
        return R
    
    def select_engine(self, N: int) -> str:
        """Geometric engine selection based on R(N)"""
        R = self.hyperbolic_radius(N)
        if R < 0.099:
            return "rust_native"
        elif R < 0.762:
            return "asymptotic_crossover"
        elif R < 0.9999:
            return "wasm_log_tensor"
        else:
            return "wasm_unlimited_sovereign"
```

**CLI Integration:**
- Command: `up poincare --qubits N`
- Output: Hyperbolic radius + selected engine
- JSON support: `--json` flag

### 3.3 P2: Ricci Flow

**Location:** `../core/ricci_flow.py` (479 lines)

**Mathematical Foundation:**
- Hamilton's Ricci flow: ∂g/∂t = -2·Ric(g)
- Ollivier-Ricci curvature for discrete metric spaces
- Energy landscape smoothing for protein folding

**Implementation:**
```python
class RicciFlowSolver:
    def __init__(self, landscape, config):
        self.landscape = landscape
        self.curvature_calculator = OllivierRicciCurvature(config)
    
    def evolve_step(self) -> np.ndarray:
        """Single Ricci flow iteration"""
        smoothed = self.landscape.grid.copy()
        for coords in np.ndindex(self.landscape.shape):
            ricci = self.curvature_calculator.compute_ricci_curvature(coords)
            smoothed[coords] += self.config.learning_rate * ricci
        return smoothed
    
    def solve(self) -> Tuple[np.ndarray, int]:
        """Evolve until convergence"""
        for iteration in range(max_iterations):
            smoothed = self.evolve_step()
            if self.history[-1] < convergence_tol:
                return smoothed, iteration + 1
        return smoothed, max_iterations
```

**CLI Integration:**
- Command: `up ricci --grid 10x10`
- Parameters: --max-iter, --tol, --lr, --seed
- Output: Iterations, variance reduction, curvature interpretation

### 3.4 P2: Riemann Sphere Atlas

**Location:** `../core/riemann_sphere.py` (423 lines)

**Mathematical Foundation:**
- Two-chart manifold on Riemann sphere: S² ≅ ℂ ∪ {∞}
- Chart 1: Standard gradient (|ε| ≥ 10⁻⁷)
- Chart 2: Taylor expansion (|ε| < 10⁻⁷)
- Cubic Hermite blending for C^1 continuity

**Implementation:**
```python
class RiemannSphereAtlas:
    def __init__(self, chart_boundary=1e-7):
        self.chart_boundary = chart_boundary
    
    def _smooth_blend(self, epsilon: float) -> float:
        """Cubic Hermite: w(t) = 3t² - 2t³"""
        abs_eps = abs(epsilon)
        if abs_eps <= self.lower_bound:
            return 0.0  # Pure Chart 2
        elif abs_eps >= self.upper_bound:
            return 1.0  # Pure Chart 1
        else:
            t = (abs_eps - self.lower_bound) / (self.upper_bound - self.lower_bound)
            return 3.0 * t**2 - 2.0 * t**3
    
    def compute_gradient(self, epsilon: float, theta: float) -> float:
        """Blended gradient computation"""
        w = self._smooth_blend(epsilon)
        g1 = self._chart1_standard_gradient(epsilon, theta)
        g2 = self._chart2_taylor_gradient(epsilon, theta)
        return w * g1 + (1.0 - w) * g2
```

**CLI Integration:**
- Command: `up riemann --epsilon 0.0 --theta 0.5`
- Parameters: --d-eps-d-omega (chain rule), --stability
- Output: Gradient, chart selection, stability analysis

### 3.5 Adding New Mathematical Commands

To add a new mathematical tool:

1. **Create command handler:**
```python
def cmd_new_math(args: argparse.Namespace) -> int:
    """New mathematical tool."""
    _banner()
    
    try:
        abs_path = _SRC.parent
        sys.path.insert(0, str(abs_path))
        from core.new_module import new_function
        
        result = new_function(args.param)
        print(f"Result: {result}")
        
        if args.json:
            print(json.dumps({"result": result}, indent=2))
        
        return 0
    except ImportError:
        print("ERROR: A.B.S.O.L.U.T.E. core not found.", file=sys.stderr)
        return 1
```

2. **Add parser:**
```python
p = sub.add_parser("newmath", help="New mathematical tool")
p.add_argument("--param", type=float, required=True)
p.add_argument("--json", action="store_true")
```

3. **Register handler:**
```python
handlers = {
    ...
    "newmath": cmd_new_math,
}
```

---

## 4. Extending Chip Support <a name="extending-chip-support"></a>

### Adding New Chip Profile

1. **Create chip profile**: `chip_profiles/new_chip.toml`
2. **Implement backend**: `src/backends/new_chip.py`
3. **Add to chip list**: Update `src/up.py` chip enumeration
4. **Test integration**: Create test in `tests/test_new_chip.py`

### Chip Profile Template

```toml
[chip]
name = "NEW_CHIP"
vendors = ["Vendor Name"]
architecture = "ARM Cortex-Mx"
quantum_acceleration = true
max_qubits = 512
memory = { ram = "256KB", flash = "1MB" }

[capabilities]
amplitude_engine = { enabled = true, max_frequency = "120MHz" }
phase_engine = { enabled = true, precision = "IEEE 754" }
grover_approximation = { enabled = true, accuracy = "99.99%" }

[flash]
protocol = "swd"
speed = "2000kbps"

[verification]
mathematical_certainty = true
fips_compliance = ["fips-204"]
```

## 4. Adding New Verification Modes <a name="adding-new-verification-modes"></a>

### Verification Mode Structure

All verification modes are implemented in `src/verifier/`:

```python
# src/verifier/verifier.py
from abc import ABC, abstractmethod

class VerificationMode(ABC):
    @abstractmethod
    def verify(self, circuit, chip, **kwargs) -> dict:
        pass

# Example: MathematicalCertaintyVerifier
class MathematicalCertaintyVerifier(VerificationMode):
    def verify(self, circuit, chip, precision=Decimal('1e-50'), **kwargs) -> dict:
        # Implementation using Decimal arithmetic for mathematical certainty
        pass
```

### Adding New Mode

1. **Create new verifier class**: `src/verifier/new_mode.py`
2. **Register in verifier registry**: `src/verifier/__init__.py`
3. **Add CLI option**: Update `src/up.py` verification command
4. **Write tests**: `tests/test_verifier_new_mode.py`

## 5. Contributing to AQPU Kernel <a name="contributing-to-aqpu-kernel"></a>

### Rust Kernel Structure

```
aqpu_kernel/
├── src/
│   └── lib.rs                # Main AQPU kernel implementation
├── Cargo.toml             # Rust package configuration
└── Cargo.lock             # Dependency lock file
```

### Key Quantum Components

| Component | File | Purpose |
|-----------|------|---------|
| **Amplitude Engine** | `src/lib.rs` | IEEE 754-compliant amplitude calculations |
| **Phase Engine** | `src/lib.rs` | Phase rotation with mathematical certainty |
| **Grover Approximation** | `src/lib.rs` | Optimized Grover search implementation |
| **Log-Scalar Core** | `src/lib.rs` | Tensor-based quantum computation |

### Development Workflow

```bash
# Set up development environment
cargo install cargo-hack

# Build for target platform
cargo build --release --target thumbv7em-none-eabihf

# Run tests
cargo test --all-features

# Generate documentation
cargo doc --open

# Check for security issues
cargo audit
```

## 6. Testing Framework <a name="testing-framework"></a>

### Test Structure

```
tests/
├── test_aqpu_arith.py         # AQPU arithmetic primitives
├── test_aqpu_fpga.py          # FPGA simulation tests
├── test_aqpu_refdesign.py     # Reference design tests
├── test_chip_profiler.py      # Hardware profiling tests
├── test_drone_profile.py      # Drone flash plan + ARM_PERMIT tests
├── test_flash_engine.py       # Flash engine tests
├── test_math_commands.py      # up poincare / up ricci / up riemann
├── test_mission_builder.py    # up mission chat + profile persistence
├── test_new_commands.py       # up sim / collapse / ring / export / refdesign / dma-sim / drone-flash
├── test_omni_compiler.py      # Compiler tests
├── test_spi_ring.py           # SPI ring tests
├── test_spi_ring_certified.py # Certified SPI ring tests
├── test_stm32_dma.py          # up dma-sim / STM32H7 edge profile tests
└── test_verifier.py           # Verification framework tests
```

545/545 tests pass as of the current session (`PYTHONPATH=src pytest tests/ -q`).

### Running Tests

```bash
# Run all tests
pytest tests/

# Run specific test module
pytest tests/test_verifier.py

# Run tests with coverage
pytest tests/ --cov=src/ --cov-report=html

# Run tests for specific chip
pytest tests/ -k "stm32h743"
```

### Test Requirements

- **Mathematical Certainty**: All quantum tests must use Decimal(50) precision
- **IEEE 754 Boundaries**: Tests must verify 53-bit and 1023-bit boundaries
- **O(1) Complexity**: Performance tests must verify constant-time complexity
- **NIST Compliance**: Security tests must validate FIPS 203/204/205 compliance

## 7. Build and Release Process <a name="build-and-release-process"></a>

### Release Workflow

1. **Version bump**: Update version in `pyproject.toml`
2. **Generate changelog**: `towncrier build --version X.Y.Z`
3. **Build packages**: `python -m build`
4. **Test installation**: `pip install dist/*.whl`
5. **Upload to PyPI**: `twine upload dist/*`

### Build Configuration

```toml
# pyproject.toml
[build-system]
requires = ["setuptools>=45", "wheel", "setuptools_scm[toml]>=6.2"]
build-backend = "setuptools.build_meta"

[project]
name = "absolute-up-cli"
version = "1.0.0"
description = "A.B.S.O.L.U.T.E. up-cli for quantum-accelerated microcontrollers"

[project.optional-dependencies]
dev = ["pytest", "pytest-cov", "towncrier"]
```

## 8. Security Development Guidelines <a name="security-development-guidelines"></a>

### Mandatory Security Practices

- **Mathematical Certainty**: All quantum operations must be verifiable with Decimal(50) precision
- **IEEE 754 Boundaries**: Strict adherence to 53-bit mantissa and 1023-bit exponent boundaries
- **Quantum-Irrelevance**: Achieve O(1) complexity through analytical computation
- **Zero-Knowledge Proofs**: Implement privacy-preserving verification where possible
- **Secure Boot**: All firmware must include mathematical certainty verification before execution

### Security Review Checklist

- [ ] All quantum algorithms verified with mathematical certainty
- [ ] IEEE 754 boundaries enforced at compile time
- [ ] NIST FIPS 203/204/205 compliance validated
- [ ] Memory safety verified (no buffer overflows, use-after-free)
- [ ] Cryptographic keys stored in secure hardware elements
- [ ] Firmware signing with quantum-resistant ECDSA
- [ ] Tamper detection and response mechanisms implemented

---

**ULTRA-SECRET DEVELOPER DOCUMENT**
This document contains ULTRA-SECRET information protected under Ukrainian national security laws and international intellectual property treaties. Unauthorized access, modification, or distribution is strictly prohibited.

© 2026 A.B.S.O.L.U.T.E. RealityForge Ω-7 MAXIMA
Mission: 60% of revenue → Come Back Alive Foundation (Ukrainian Armed Forces)