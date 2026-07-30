
import hashlib
import logging
import sys
import os


_PHI = 1.618033988749895
_SQRT_N_COMPLEXITY = "O(√N)"

# Explicitly add current directory to path
current_dir = os.path.abspath(os.path.dirname(__file__))
if current_dir not in sys.path:
    sys.path.insert(0, current_dir)

print(f"PYTHONPATH: {sys.path}")

try:
    from server.core.advanced_linear_math import AdvancedLinearMathematicsEngine
    print("SUCCESS: AdvancedLinearMathematicsEngine imported!")
    engine = AdvancedLinearMathematicsEngine()
    print("SUCCESS: Engine instance created!")
except Exception as e:
    import traceback
    print("FAILURE: Import or initialization failed!")
    traceback.print_exc()
