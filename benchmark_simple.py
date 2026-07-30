from core.omega_university import OmegaUniversity
import time

# Simple O(1) benchmark
university = OmegaUniversity()

print("Testing Engine 1 (1023 qubits)...")
start = time.time()
for i in range(50):
    university.teach('test', 'test', 1023)
end = time.time()
engine1_time = (end - start) / 50
print(f"Engine 1 average: {engine1_time:.6f}s")

print("Testing Engine 3 (18Q qubits)...")
start = time.time()
for i in range(50):
    university.teach('test', 'test', 18446744073709551615)
end = time.time()
engine3_time = (end - start) / 50
print(f"Engine 3 average: {engine3_time:.6f}s")

ratio = engine3_time / engine1_time
print(f"Ratio: {ratio:.2f}x")
if ratio <= 2.0:
    print("[OK] Within O(1) tolerance (<2x variation)")
else:
    print("[FAIL] Exceeds O(1) tolerance (>2x variation)")
