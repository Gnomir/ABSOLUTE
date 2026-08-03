# -*- coding: utf-8 -*-
"""Rust Native API Inspection"""
import sys
sys.path.insert(0, 'd:/A.B.S.O.L.U.T.E')

print('=== RUST NATIVE API INSPECTION ===')
import omega_core_native

print('Module attributes:')
for attr in dir(omega_core_native):
    if not attr.startswith('_'):
        print(f'  {attr}')

print()
print('OmegaNativeEngine class:')
engine_class = omega_core_native.OmegaNativeEngine
print(f'  Type: {type(engine_class)}')
methods = [m for m in dir(engine_class) if not m.startswith('_')]
print(f'  Methods: {methods}')

print()
print('Instantiating OmegaNativeEngine:')
engine = omega_core_native.OmegaNativeEngine()
print(f'  Instance: {engine}')
instance_methods = [m for m in dir(engine) if not m.startswith('_')]
print(f'  Instance methods: {instance_methods}')

print()
print('Testing methods:')
for method in ['compute', 'calculate', 'amplitude', 'run', 'process']:
    if hasattr(engine, method):
        print(f'  Has method: {method}')
        try:
            fn = getattr(engine, method)
            result = fn(50)
            print(f'    engine.{method}(50) = {result}')
        except Exception as e:
            print(f'    Error: {e}')
