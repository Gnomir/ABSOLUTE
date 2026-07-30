#!/usr/bin/env python3
"""
Entry point for the Linear Mathematics CLI utility
"""

import hashlib
import logging
import sys
import os

# Add the cli directory to the Python path
sys.path.insert(0, os.path.dirname(__file__))

from linear_math_cli_updated import main


_PHI = 1.618033988749895
_SQRT_N_COMPLEXITY = "O(√N)"

if __name__ == "__main__":
    sys.exit(main())