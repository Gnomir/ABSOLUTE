"""
WASM Bridge Deep Profiler
Identify exact bottleneck locations
"""
import numpy as np
import time
import cProfile
import pstats
from io import StringIO
from engines.wasm_bridge import WASMBridgeEngine

print("="*80)
print(" WASM Bridge Deep Performance Profiler")
print("="*80)
print()

# Initialize
engine = WASMBridgeEngine(use_simd=True)
qubits = 1000
batch_size = 10000
targets = np.random.random(batch_size).astype(np.float64) * 1000

# Warmup
for _ in range(10):
    engine.run(qubits, targets)

# Detailed timing breakdown
print("Running detailed timing analysis (100 iterations)...")
print()

# Manual instrumentation
total_time = 0
input_write_time = 0
wasm_exec_time = 0
output_read_time = 0
arena_alloc_time = 0
arena_reset_time = 0

for _ in range(100):
    # Arena allocation
    t0 = time.perf_counter()
    min_input_size = 1024
    min_output_size = 1024 * 3
    input_size = max(batch_size * 8, min_input_size)
    output_size = max(batch_size * 8 * 3, min_output_size)
    p_in = engine._fn_arena_alloc(engine._store, input_size)
    p_out = engine._fn_arena_alloc(engine._store, output_size)
    t1 = time.perf_counter()
    arena_alloc_time += (t1 - t0)

    # Input write
    t0 = time.perf_counter()
    data_ptr = engine._memory.data_ptr(engine._store)
    base_addr = __import__('ctypes').cast(
        data_ptr, __import__('ctypes').c_void_p).value
    input_addr = base_addr + p_in
    input_array_type = engine._get_array_type(batch_size * 8)
    input_array = input_array_type.from_address(input_addr)
    input_view = np.ctypeslib.as_array(input_array).view(np.float64)
    input_view[:batch_size] = targets
    t1 = time.perf_counter()
    input_write_time += (t1 - t0)

    # WASM execution
    t0 = time.perf_counter()
    engine._fn_process_universal(
        engine._store,
        qubits,
        batch_size,
        p_in,
        p_out,
        p_out + batch_size * 8,
        p_out + batch_size * 16
    )
    t1 = time.perf_counter()
    wasm_exec_time += (t1 - t0)

    # Output read
    t0 = time.perf_counter()
    output_base = base_addr + p_out
    output_array_type = engine._get_array_type(batch_size * 8 * 3)
    output_array = output_array_type.from_address(output_base)
    output_buffer = np.ctypeslib.as_array(output_array).view(np.float64)
    probs = output_buffer[:batch_size].copy()
    xs = output_buffer[batch_size:2*batch_size].copy()
    ys = output_buffer[2*batch_size:3*batch_size].copy()
    t1 = time.perf_counter()
    output_read_time += (t1 - t0)

    # Arena reset
    t0 = time.perf_counter()
    engine._fn_reset_arena(engine._store)
    t1 = time.perf_counter()
    arena_reset_time += (t1 - t0)

    total_time += (t1 - t0) + (t0 - t0)

# Calculate averages
avg_total = total_time / 100 * 1000
avg_alloc = arena_alloc_time / 100 * 1000
avg_input = input_write_time / 100 * 1000
avg_wasm = wasm_exec_time / 100 * 1000
avg_output = output_read_time / 100 * 1000
avg_reset = arena_reset_time / 100 * 1000

print("="*80)
print(" TIMING BREAKDOWN (averages over 100 runs)")
print("="*80)
print()
print(
    f"  Arena Allocation: {avg_alloc:>8.4f}ms  ({avg_alloc/avg_total*100:>5.1f}%)")
print(
    f"  Input Write:      {avg_input:>8.4f}ms  ({avg_input/avg_total*100:>5.1f}%)")
print(
    f"  WASM Execution:   {avg_wasm:>8.4f}ms  ({avg_wasm/avg_total*100:>5.1f}%)")
print(
    f"  Output Read:      {avg_output:>8.4f}ms  ({avg_output/avg_total*100:>5.1f}%)")
print(
    f"  Arena Reset:      {avg_reset:>8.4f}ms  ({avg_reset/avg_total*100:>5.1f}%)")
print(f"  {'─'*50}")
print(f"  TOTAL:            {avg_total:>8.4f}ms")
print()
print(f"  Peak Performance: {batch_size/(avg_total/1000):>12,.0f} ops/sec")
print()

# Identify bottleneck
components = [
    ('Arena Allocation', avg_alloc),
    ('Input Write', avg_input),
    ('WASM Execution', avg_wasm),
    ('Output Read', avg_output),
    ('Arena Reset', avg_reset),
]

components.sort(key=lambda x: x[1], reverse=True)

print("="*80)
print(" BOTTLENECK ANALYSIS")
print("="*80)
print()
print("  Ranked by time consumption:")
for i, (name, time_ms) in enumerate(components, 1):
    pct = time_ms / avg_total * 100
    bar = '█' * int(pct / 2)
    print(f"  {i}. {name:<20} {time_ms:>8.4f}ms  {pct:>5.1f}%  {bar}")
print()

if components[0][1] / avg_total > 0.5:
    print(f"  ⚠️  PRIMARY BOTTLENECK: {components[0][0]}")
    print(
        f"     Consumes {components[0][1]/avg_total*100:.1f}% of execution time")
