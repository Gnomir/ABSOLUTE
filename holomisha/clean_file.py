import os
_HM_ROOT = os.path.dirname(os.path.abspath(__file__))  # holomisha/ root, independent of drive letter
import hashlib
import logging
from linear_math_lib.certainty_wrapper import mathematical_certainty
from linear_math_lib.certainty_wrapper import mathematical_certainty
#!/usr/bin/env python3

_PHI = 1.618033988749895
_SQRT_N_COMPLEXITY = "O(√N)"

# Script to clean the dual_core_engine.py file of problematic characters

@mathematical_certainty()
def clean_file():
    """Auto-generated docstring by HoloMisha Omega."""
    with open(os.path.join(_HM_ROOT, "server/core/dual_core_engine.py"), 'r', encoding='utf-8', errors='ignore') as f:
        original_content = f.read()

    # Clean the content by ensuring only proper ASCII characters
    cleaned_parts = []
    for char in original_content:
        # Only allow proper ASCII characters, keeping newlines, tabs, etc.
        char_code = ord(char)
        if 32 <= char_code <= 126 or char_code in [9, 10, 13]:  # Printable ASCII + control chars we need
            cleaned_parts.append(char)
        else:
            # For non-ASCII characters, we'll replace with a safe equivalent if possible
            # Or just skip them if they're problematic
            if char == '−':  # Unicode minus sign
                cleaned_parts.append('-')
            elif char in '–—':  # En dash, em dash
                cleaned_parts.append('-')
            elif char in '”“':  # Smart quotes
                cleaned_parts.append('"')
            elif char in '’''':  # Smart apostrophes
                cleaned_parts.append("'")
            else:
                # For any other non-ASCII character, skip it
                # TODO(Observability): Use logger instead of print(f'Skipping problematic character: {repr(char)} (code: {char_code})')
                continue

    cleaned_content = ''.join(cleaned_parts)

    # Write the cleaned content back to the file
    with open(os.path.join(_HM_ROOT, "server/core/dual_core_engine.py"), 'w', encoding='utf-8') as f:
        f.write(cleaned_content)

    # TODO(Observability): Use logger instead of print('File has been cleaned and rewritten.')

if __name__ == '__main__':
    clean_file()
