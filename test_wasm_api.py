# -*- coding: utf-8 -*-
"""WASM Engine API Inspection"""
import sys
sys.path.insert(0, 'd:/A.B.S.O.L.U.T.E')

print('=== WASM ENGINE API INSPECTION ===')

try:
    from engines.wasm_bridge import WASMBridgeEngine
    
    print('WASMBridgeEngine class loaded')
    wasm = WASMBridgeEngine()
    print(f'  Instance: {wasm}')
    
    methods = [m for m in dir(wasm) if not m.startswith('_')]
    print(f'  Methods: {methods}')
    
    # Check attributes
    if hasattr(wasm, 'wasm_path'):
        print(f'  WASM path: {wasm.wasm_path}')
    if hasattr(wasm, 'is_available'):
        print(f'  Available: {wasm.is_available}')
    
    # Test compute
    print()
    print('Testing methods:')
    for method in ['compute', 'calculate', 'run', 'amplitude']:
        if hasattr(wasm, method):
            print(f'  Has method: {method}')
            try:
                fn = getattr(wasm, method)
                result = fn(50)
                print(f'    wasm.{method}(50) = {result}')
            except Exception as e:
                print(f'    Error: {e}')
    
except ImportError as e:
    print(f'WASM NOT AVAILABLE: {e}')
except Exception as e:
    print(f'WASM ERROR: {e}')

print()
print('=== WASM MODULE INSPECTION ===')
try:
    import engines.wasm_bridge as wb
    print('wasm_bridge module attributes:')
    for attr in dir(wb):
        if not attr.startswith('_'):
            print(f'  {attr}')
except Exception as e:
    print(f'Error: {e}')
