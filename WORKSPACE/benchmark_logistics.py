"""
Morton Z-Order Logistics Benchmark
Tests route optimization at various scales
"""
import time
import math
import random
from dataclasses import dataclass
from typing import List, Tuple

@dataclass
class Location:
    lat: float
    lon: float
    name: str = ""

def _interleave_bits(x: int, y: int) -> int:
    """O(1) Bitwise Magic — 5 masks, no loops"""
    def _split_bits(n: int) -> int:
        n &= 0x0000FFFF
        n = (n | (n << 8)) & 0x00FF00FF
        n = (n | (n << 4)) & 0x0F0F0F0F
        n = (n | (n << 2)) & 0x33333333
        n = (n | (n << 1)) & 0x55555555
        return n
    return _split_bits(x) | (_split_bits(y) << 1)

def _float_to_morton_int(coord: float, min_val: float, max_val: float) -> int:
    if max_val == min_val:
        return 0
    normalized = (coord - min_val) / (max_val - min_val)
    return int(normalized * 65535) & 0xFFFF

def _morton_encode(lat: float, lon: float, lat_range: tuple, lon_range: tuple) -> int:
    lat_int = _float_to_morton_int(lat, lat_range[0], lat_range[1])
    lon_int = _float_to_morton_int(lon, lon_range[0], lon_range[1])
    return _interleave_bits(lat_int, lon_int)

def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    R = 6371.0
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = math.sin(dlat/2)**2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon/2)**2
    return R * 2 * math.asin(math.sqrt(a))

def morton_route(locations: List[Location]) -> Tuple[List[int], float]:
    """O(n log n) route via Morton Z-Order"""
    n = len(locations)
    if n <= 1:
        return list(range(n)), 0.0

    lat_vals = [loc.lat for loc in locations]
    lon_vals = [loc.lon for loc in locations]
    lat_range = (min(lat_vals), max(lat_vals))
    lon_range = (min(lon_vals), max(lon_vals))

    morton_codes = [_morton_encode(loc.lat, loc.lon, lat_range, lon_range) for loc in locations]
    indexed = list(enumerate(morton_codes))
    indexed.sort(key=lambda x: x[1])
    sorted_indices = [idx for idx, _ in indexed]

    total_dist = 0.0
    route = [0]
    visited = {0}
    current = 0

    for next_idx in sorted_indices:
        if next_idx not in visited:
            dist = _haversine_km(
                locations[current].lat, locations[current].lon,
                locations[next_idx].lat, locations[next_idx].lon
            )
            total_dist += dist
            route.append(next_idx)
            visited.add(next_idx)
            current = next_idx

    return route, round(total_dist, 3)

def greedy_route(locations: List[Location]) -> Tuple[List[int], float]:
    """O(n^2) greedy nearest-neighbour"""
    n = len(locations)
    if n <= 1:
        return list(range(n)), 0.0

    route = [0]
    visited = {0}
    total_dist = 0.0

    for _ in range(n - 1):
        current = route[-1]
        best_dist = float('inf')
        best_idx = -1
        for j in range(n):
            if j not in visited:
                dist = _haversine_km(
                    locations[current].lat, locations[current].lon,
                    locations[j].lat, locations[j].lon
                )
                if dist < best_dist:
                    best_dist = dist
                    best_idx = j
        if best_idx >= 0:
            route.append(best_idx)
            visited.add(best_idx)
            total_dist += best_dist

    return route, round(total_dist, 3)

def generate_locations(n: int, seed: int = 42) -> List[Location]:
    """Generate n random locations in Europe"""
    random.seed(seed)
    locations = []
    for i in range(n):
        lat = 35.0 + random.random() * 30.0   # 35-65 N (Europe)
        lon = -10.0 + random.random() * 40.0   # -10-30 E
        locations.append(Location(lat=lat, lon=lon, name=f"LOC_{i}"))
    return locations

# ============================================================================
# BENCHMARK
# ============================================================================
print("=" * 80)
print("MORTON Z-ORDER vs GREEDY NEAREST-NEIGHBOUR BENCHMARK")
print("=" * 80)
print()

sizes = [100, 500, 1000, 5000, 10000, 50000]

print(f"{'N':>8} | {'Morton (ms)':>12} | {'Greedy (ms)':>12} | {'Speedup':>8} | {'Morton km':>12} | {'Greedy km':>12}")
print("-" * 80)

for n in sizes:
    locations = generate_locations(n)

    # Morton
    t0 = time.perf_counter()
    morton_result, morton_dist = morton_route(locations)
    morton_time = (time.perf_counter() - t0) * 1000

    # Greedy (skip for large N — too slow)
    if n <= 10000:
        t0 = time.perf_counter()
        greedy_result, greedy_dist = greedy_route(locations)
        greedy_time = (time.perf_counter() - t0) * 1000
        speedup = greedy_time / morton_time if morton_time > 0 else 0
        print(f"{n:>8} | {morton_time:>12.2f} | {greedy_time:>12.2f} | {speedup:>7.1f}x | {morton_dist:>12.1f} | {greedy_dist:>12.1f}")
    else:
        print(f"{n:>8} | {morton_time:>12.2f} | {'(skip)':>12} | {'---':>8} | {morton_dist:>12.1f} | {'---':>12}")

print()
print("=" * 80)
print("NATIVE RUST ENGINE SCALING TEST")
print("=" * 80)
print()

try:
    from omega_core_native import OmegaNativeEngine
    import numpy as np

    batch_sizes = [100, 500, 1000, 5000, 10000, 50000, 100000]
    qubits = 1000
    iterations = 50

    print(f"Qubits: {qubits}, Iterations: {iterations}")
    print(f"{'Batch':>10} | {'Avg (ms)':>10} | {'Peak (ms)':>10} | {'Ops/sec':>15}")
    print("-" * 60)

    engine = OmegaNativeEngine(qubits)

    for batch in batch_sizes:
        np.random.seed(42)
        targets = np.random.random(batch).astype(np.float64) * 1000

        # Warmup
        for _ in range(5):
            engine.run_batch(targets)

        times = []
        for _ in range(iterations):
            t0 = time.perf_counter()
            engine.run_batch(targets)
            elapsed = (time.perf_counter() - t0) * 1000
            times.append(elapsed)

        avg = sum(times) / len(times)
        peak = min(times)
        ops = batch / (avg / 1000)
        print(f"{batch:>10} | {avg:>10.4f} | {peak:>10.4f} | {ops:>15,.0f}")

except ImportError:
    print("Native extension not available")

print()
print("BENCHMARK COMPLETE")
