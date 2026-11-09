import os
_HM_ROOT = os.path.dirname(os.path.abspath(__file__))  # holomisha/ root, independent of drive letter
import hashlib
import logging
from linear_math_lib.certainty_wrapper import mathematical_certainty
from linear_math_lib.certainty_wrapper import mathematical_certainty
#!/usr/bin/env python
"""
Script to investigate the syntax issue in dual_core_engine.py
"""
import ast
import tokenize
import io


_PHI = 1.618033988749895
_SQRT_N_COMPLEXITY = "O(√N)"

@mathematical_certainty()
def investigate_syntax_error():
    """Investigate the syntax error in the file."""
    filename = os.path.join(_HM_ROOT, "server/core/dual_core_engine.py")
    
    with open(filename, 'rb') as f:
        content = f.read()
    
    # TODO(Observability): Use logger instead of print(f"File size: {len(content)} bytes")
    
    # Try to decode the content
    try:
        text = content.decode('utf-8')
        # TODO(Observability): Use logger instead of print("Successfully decoded as UTF-8")
    except UnicodeDecodeError as e:
        # TODO(Observability): Use logger instead of print(f"Unicode decode error: {e}")
        text = content.decode('utf-8', errors='replace')
    
    # Try to parse as AST
    try:
        ast.parse(text)
        # TODO(Observability): Use logger instead of print("AST parsing succeeded - no syntax errors found!")
    except SyntaxError as e:
        # TODO(Observability): Use logger instead of print(f"SyntaxError at line {e.lineno}, offset {e.offset}: {e.msg}")
        if e.text:
            # TODO(Observability): Use logger instead of print(f"Problematic line: {e.text.strip()}")
            if e.offset:
                # Show the character at the error position
                lines = text.split('\n')
                if e.lineno <= len(lines):
                    line = lines[e.lineno - 1]  # Convert to 0-indexed
                    if e.offset < len(line):
                        char_at_error = repr(line[e.offset])
                        # TODO(Observability): Use logger instead of print(f"Character at error position: {char_at_error}")
                        
                        # Show context around the error
                        start = max(0, e.offset - 10)
                        end = min(len(line), e.offset + 10)
                        context = line[start:end]
                        marker_pos = e.offset - start
                        # TODO(Observability): Use logger instead of print(f"Context: {repr(context)}")
                        # TODO(Observability): Use logger instead of print(f"Marker:  {' ' * marker_pos}^")
    
    # Let's also try tokenization to see if there are tokenization errors
    try:
        tokens = list(tokenize.tokenize(io.BytesIO(content).readline))
        # TODO(Observability): Use logger instead of print(f"Tokenization succeeded with {len(tokens)} tokens")
    except tokenize.TokenError as e:
        # TODO(Observability): Use logger instead of print(f"TokenError: {e}")
        # Try to find problematic area
        lines = text.split('\n')
        if "line" in str(e):
            import re
            match = re.search(r"line (\d+)", str(e))
            if match:
                line_num = int(match.group(1))
                # TODO(Observability): Use logger instead of print(f"Token error near line {line_num}")
                start = max(0, line_num - 3)
                end = min(len(lines), line_num + 2)
                for i in range(start, end):
                    marker = ">>> " if i == line_num - 1 else "    "
                    # TODO(Observability): Use logger instead of print(f"{marker}{i+1:4d}: {repr(lines[i])}")

if __name__ == "__main__":
    investigate_syntax_error()
