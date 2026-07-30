import time
import numpy as np
import sys
import os

_PROJECT_ROOT = os.path.dirname(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
)
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

from engines.wasm_bridge import WASMBridgeEngine


def benchmark_zero_copy():
    bridge = WASMBridgeEngine(use_simd=True)
    
    # Warm up
    input_data = np.array([100.0, 0.49], dtype=np.float64)
    output_data = np.zeros(2, dtype=np.float64)
    bridge.run_with_views(qubits=100, input_view=input_data, output_view=output_data)
    
    # Benchmark run_zero_copy()
    n_vals = [100.0] * 1000
    eps_vals = [0.49] * 1000
    times_run_zero_copy = []
    
    for _ in range(1000):
        start = time.perf_counter_ns()
        p_success, log2_pfail = bridge.run_zero_copy(n_vals, eps_vals)
        end = time.perf_counter_ns()
        times_run_zero_copy.append(end - start)
    
    # Benchmark run_with_views()
    input_view = bridge.get_input_view(2000)  # 1000 pairs × 2
    output_view = bridge.get_output_view(2000)
    input_view[::2] = n_vals
    input_view[1::2] = eps_vals
    
    times_run_with_views = []
    for _ in range(1000):
        start = time.perf_counter_ns()
        bridge.run_with_views(qubits=100, input_view=input_view, output_view=output_view)
        end = time.perf_counter_ns()
        times_run_with_views.append(end - start)
    
    # Report
    median_run_zero_copy = np.median(times_run_zero_copy) / 1000  # μs
    median_run_with_views = np.median(times_run_with_views) / 1000  # μs
    speedup = median_run_zero_copy / median_run_with_views if median_run_with_views > 0 else float('inf')
    
    print(f"Zero-Copy Latency Benchmark (1000 calls, 1000 pairs)")
    print(f"  run_zero_copy()   : {median_run_zero_copy:.1f} μs (median)")
    print(f"  run_with_views()  : {median_run_with_views:.1f} μs (median)")
    print(f"  Speedup           : {speedup:.2f}×")
    print(f"  Latency reduction : {100*(1 - median_run_with_views/median_run_zero_copy):.1f}%")

if __name__ == "__main__":
    benchmark_zero_copy()
