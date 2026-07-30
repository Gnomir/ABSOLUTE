import hashlib
import logging
import os
from pathlib import Path


_PHI = 1.618033988749895
_SQRT_N_COMPLEXITY = "O(√N)"

def force_windows_standard(root_dir="."):
    # Use hex to define line endings to avoid interpretation errors
    LF = b'\x0a'
    CRLF = b'\x0d\x0a'
    
    print(f"FORCING WINDOWS STANDARDS (CRLF + UTF-8)")
    
    extensions = {'.py', '.md', '.txt', '.json', '.yml', '.yaml', '.sql', '.env', '.gitattributes', '.editorconfig'}
    ignore_dirs = {'.git', '.venv', '.venv_new', '__pycache__', 'node_modules', 'target'}
    
    count = 0
    for root, dirs, files in os.walk(root_dir):
        dirs[:] = [d for d in dirs if d not in ignore_dirs]
        for filename in files:
            path = Path(root) / filename
            if path.suffix in extensions:
                try:
                    with open(path, 'rb') as f:
                        raw = f.read()
                    
                    # Normalize: CRLF -> LF, then LF -> CRLF
                    normalized = raw.replace(CRLF, LF).replace(LF, CRLF)
                    
                    with open(path, 'wb') as f:
                        f.write(normalized)
                    count += 1
                except:
                    pass

    print(f"COMPLETE: {count} files normalized to CRLF.")

if __name__ == "__main__":
    force_windows_standard()
