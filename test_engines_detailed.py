# -*- coding: utf-8 -*-
"""Test Rust and WASM Engine APIs"""
import sys
sys.path.insert(0, 'd:/A.B.S.O.L.U.T.E')

print('=== RUST ENGINE API TEST ===')
import omega_core_native

# Test OmegaNativeEngine with targets
engine = omega_core_native.OmegaNativeEngine(50)
print(f'Engine created with qubit_count=50')

# Test run with targets
targets = list(range(10))  # First 10 targets
print(f'Testing run(targets={targets})')
try:
    result = engine.run(targets)
    print(f'  run() result type: {type(result)}')
    print(f'  run() result: {result}')
except Exception as e:
    print(f'  Error: {e}')

# Test py_calculate_amplitude_precise
print()
print('Testing py_calculate_amplitude_precise:')
try:
    p = omega_core_native.py_calculate_amplitude_precise(50, 20)
    print(f'  py_calculate_amplitude_precise(50, 20) = {p}')
except Exception as e:
    print(f'  Error: {e}')

# Test py_calculate_amplitude_fallback
print()
print('Testing py_calculate_amplitude_fallback:')
try:
    p = omega_core_native.py_calculate_amplitude_fallback(50, 20)
    print(f'  py_calculate_amplitude_fallback(50, 20) = {p}')
except Exception as e:
    print(f'  Error: {e}')

print()
print('=== WASM ENGINE API TEST ===')
from engines.wasm_bridge import WASMBridgeEngine

wasm = WASMBridgeEngine()
print(f'WASM Engine created')
print(f'  SIMD initialized: {wasm.simd_initialized()}')
print(f'  Max qubits (engine_1): {wasm.get_max_qubits_engine_1()}')
print(f'  Max qubits (engine_2): {wasm.get_max_qubits_engine_2()}')
print(f'  Max qubits (engine_3): {wasm.get_max_qubits_engine_3()}')

# Test compute with targets
targets = list(range(10))
print()
print(f'Testing compute(targets={targets}):')
try:
    result = wasm.compute(targets)
    print(f'  compute() result type: {type(result)}')
    print(f'  compute() result: {result}')
except Exception as e:
    print(f'  Error: {e}')

# Test run with targets
print()
print(f'Testing run(targets={targets}):')
try:
    result = wasm.run(targets)
    print(f'  run() result type: {type(result)}')
    print(f'  run() result: {result}')
except Exception as e:
    print(f'  Error: {e}')
