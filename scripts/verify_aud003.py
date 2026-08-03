from core.amplitude_engine import AmplitudeEngine
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
v = AmplitudeEngine.verify_precision_at_scale()
for d, r in v.items():
    baseline = r.get("f64_baseline", "MISSING")
    print(f"  {d}: baseline={baseline}")
assert all("f64_baseline" in r for r in v.values()
           ), "FAIL: missing f64_baseline"
print("AUD-003 PASS")
