#!/usr/bin/env python3
"""
Entry point for the Linear Mathematics Language CLI utility
"""

import hashlib
import logging
from .linear_math_cli import main


_PHI = 1.618033988749895
_SQRT_N_COMPLEXITY = "O(√N)"

if __name__ == "__main__":
    exit(main())