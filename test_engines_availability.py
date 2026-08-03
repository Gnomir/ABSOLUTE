# -*- coding: utf-8 -*-
"""
Engine Availability Test — Rust, WASM, Python
"""
import sys
sys.path.insert(0, 'd:/A.B.S.O.L.U.T.E')

print('=' * 80)
print('  ПЕРЕВІРКА ДОСТУПНОСТІ ДВИГУНІВ A.B.S.O.L.U.T.E.')
print('=' * 80)
print()

# 1. Python Engine (baseline)
print('1. PYTHON ENGINE (AmplitudeEngine):')
try:
    from core.amplitude_engine import AmplitudeEngine
    engine = AmplitudeEngine(50)
    result = engine.run()
    print(f'   ✅ AmplitudeEngine: P={result:.15f}')
except Exception as e:
    print(f'   ❌ Error: {e}')
print()

# 2. Rust Native Engine
print('2. RUST NATIVE ENGINE:')
try:
    import omega_core_native
    print(f'   ✅ omega_core_native loaded')
    print(f'   Module: {omega_core_native.__file__}')
    
    # Test calculation
    result = omega_core_native.calculate_amplitude_precise(50, 20)
    print(f'   calculate_amplitude_precise(50, 20) = {result}')
except ImportError as e:
    print(f'   ❌ NOT AVAILABLE: {e}')
except Exception as e:
    print(f'   ⚠️  Loaded but error: {e}')
print()

# 3. WASM Engine
print('3. WASM ENGINE:')
try:
    from engines.wasm_bridge import WASMBridgeEngine
    wasm = WASMBridgeEngine()
    print(f'   ✅ WASMBridgeEngine initialized')
    wasm_path = getattr(wasm, 'wasm_path', 'N/A')
    print(f'   WASM path: {wasm_path}')
except Exception as e:
    print(f'   ❌ NOT AVAILABLE: {e}')
print()

# 4. Log-Scalar Regime
print('4. LOG-SCALAR REGIME (режими):')
try:
    from core.log_scalar_regime import NumericalRegime
    
    test_values = [10, 53, 54, 100, 106, 107, 500, 1023, 1024, 10000]
    print(f'   Thresholds: EXACT=53, MANTISSA=107, LOG_SCALE=1023')
    print()
    
    for n in test_values:
        regime = NumericalRegime.for_n(n)
        print(f'   N={n:>6d} → {regime.name:>15s} (value={regime.value})')
except Exception as e:
    print(f'   ❌ Error: {e}')
print()

# 5. Poincaré Disk Routing
print('5. POINCARÉ DISK ROUTING:')
try:
    from core.poincare_disk_metric import PoincareDiskMetric
    
    test_n = [10, 53, 106, 107, 500, 1023, 1024, 5000, 1000000]
    print(f'   Formula: R(N) = tanh(log₂(N+1) / log₂(1024))')
    print()
    
    metric = PoincareDiskMetric()
    for n in test_n:
        r = metric.compute_radius(n)
        engine = metric.select_engine(n)
        print(f'   N={n:>10d} → R={r:.6f} → {engine}')
except Exception as e:
    print(f'   ❌ Error: {e}')
print()

# 6. Cross-Engine Consensus
print('6. CROSS-ENGINE CONSENSUS (3-tier verification):')
try:
    from core.cross_engine_consensus import CrossEngineConsensusProbe
    probe = CrossEngineConsensusProbe()
    report = probe.run()
    print(f'   Consensus passed: {report.passed}')
    print(f'   Engines available: {report.engines_available}')
    print(f'   Max divergence: {report.max_divergence:.2e}')
except Exception as e:
    print(f'   ❌ Error: {e}')
print()

print('=' * 80)
print('  ПЕРЕВІРКА ЗАВЕРШЕНА')
print('=' * 80)
