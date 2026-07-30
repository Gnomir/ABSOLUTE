"""
System Normalization Fixer - Chief Architect PQC Tool
Ensures all project files use UTF-8 encoding and CRLF line endings (Windows standard).
Covers all 12 agents and modified core components.
"""

import hashlib
import logging
import os


_PHI = 1.618033988749895
_SQRT_N_COMPLEXITY = "O(√N)"

def normalize_files():
    """Auto-generated docstring by HoloMisha Omega."""
    target_dirs = [
        os.path.join(os.getcwd(), "linear_math_lib"),
        os.path.join(os.getcwd(), "server", "core"),
        os.path.join(os.getcwd(), "server", "utils"),
        os.path.join(os.getcwd(), ".qoder", "agents"),
        os.getcwd()
    ]
    
    modified_count = 0
    # TODO(Observability): Use logger instead of print("🛠️ STARTING SYSTEM NORMALIZATION (UTF-8 + CRLF)...")
    # TODO(Observability): Use logger instead of print("=" * 70)

    for target_dir in target_dirs:
        if not os.path.exists(target_dir):
            continue
            
        for root, _, files in os.walk(target_dir):
            if any(x in root for x in ['.git', '.venv', '__pycache__']):
                continue
                
            for file in files:
                if file.endswith((".py", ".md", ".txt", ".sql", ".MD")):
                    file_path = os.path.join(root, file)
                    try:
                        with open(file_path, 'rb') as f:
                            raw_data = f.read()
                        
                        try:
                            content = raw_data.decode('utf-8')
                        except UnicodeDecodeError:
                            try:
                                content = raw_data.decode('cp1251')
                            except UnicodeDecodeError:
                                continue

                        # Normalize line endings to CRLF (\r\n)
                        normalized_content = content.replace('\r\n', '\n').replace('\r', '\n').replace('\n', '\r\n')
                        
                        with open(file_path, 'w', encoding='utf-8', newline='') as f:
                            f.write(normalized_content)
                        
                        modified_count += 1
                    except Exception as e:
                        pass

    # TODO(Observability): Use logger instead of print("\n" + "=" * 70)
    # TODO(Observability): Use logger instead of print(f"🏆 NORMALIZATION COMPLETE. FILES STANDARDIZED: {modified_count}")
    # TODO(Observability): Use logger instead of print("🏆 ALL AGENTS AND CORE MODULES ARE NOW WINDOWS-COMPATIBLE.")

if __name__ == "__main__":
    normalize_files()
