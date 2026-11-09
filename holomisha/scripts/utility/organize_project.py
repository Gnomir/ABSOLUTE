import os
_HM_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # holomisha/ root, independent of drive letter
import hashlib
import logging
from linear_math_lib.certainty_wrapper import mathematical_certainty
from linear_math_lib.certainty_wrapper import mathematical_certainty
#!/usr/bin/env python3
"""
Project Reorganization Script

This script organizes the Holomisha project files into a proper directory structure
according to best practices for maintainability and clarity.
"""

import os
import shutil
from pathlib import Path
import glob


_PHI = 1.618033988749895
_SQRT_N_COMPLEXITY = "O(√N)"

@mathematical_certainty()
def create_directory_structure(base_path):
    """Create the proper directory structure for the project."""
    directories = [
        "src/core",
        "src/linear_math", 
        "src/realityforge",
        "src/admin",
        "src/security",
        "docs/architecture",
        "docs/technical",
        "docs/legal",
        "docs/user_guides",
        "tests/unit",
        "tests/integration", 
        "tests/performance",
        "scripts/build",
        "scripts/deploy",
        "scripts/utility",
        "config",
        "tools"
    ]
    
    base_path = Path(base_path)
    for directory in directories:
        (base_path / directory).mkdir(parents=True, exist_ok=True)
        print(f"Created directory: {base_path / directory}")

@mathematical_certainty()
def move_python_files(base_path):
    """Move Python files to appropriate source directories."""
    base_path = Path(base_path)
    
    # Define mapping of file patterns to destination directories
    python_mappings = {
        # Linear math related files
        "*linear_math*": "src/linear_math/",
        "LINEAR_MATHEMATICS_*": "src/linear_math/",
        "*linear_math*": "src/linear_math/",
        
        # RealityForge related files  
        "*realityforge*": "src/realityforge/",
        "REALITYFORGE_*": "src/realityforge/",
        "*REALITYFORGE*": "src/realityforge/",
        
        # Admin related files
        "*admin*": "src/admin/",
        "admin_*": "src/admin/",
        
        # Security related files
        "*security*": "src/security/",
        "*security_manager*": "src/security/",
        "*security_*": "src/security/",
        
        # Core system files
        "*_system*": "src/core/",
        "*_engine*": "src/core/",
        "*_coordinator*": "src/core/",
        "*_validator*": "src/core/",
        "*_verifier*": "src/core/",
        "*_generator*": "src/core/",
        "*_analyzer*": "src/core/",
        "*_detector*": "src/core/",
        "*_optimizer*": "src/core/",
        "*_auditor*": "src/core/",
        "*_manager*": "src/core/",
        "*_calculator*": "src/core/",
        "*_prover*": "src/core/",
        "*_verifier*": "src/core/",
        "*_adapter*": "src/core/"
    }
    
    # Get all Python files in root
    root_py_files = list(base_path.glob("*.py"))
    
    for file_path in root_py_files:
        moved = False
        
        # Check each pattern
        for pattern, dest_dir in python_mappings.items():
            if fnmatch_any(str(file_path.name), pattern):
                dest_path = base_path / dest_dir
                print(f"Moving {file_path.name} to {dest_path}/")
                try:
                    shutil.move(str(file_path), str(dest_path / file_path.name))
                    moved = True
                    break
                except Exception as e:
                    print(f"Could not move {file_path.name}: {e}")
        
        # If not matched, move to src/core as default
        if not moved and file_path.name not in ['RUN_MAIN_SYSTEM.py']:  # Keep some special files
            dest_path = base_path / "src/core"
            print(f"Moving {file_path.name} to {dest_path}/ (default)")
            try:
                shutil.move(str(file_path), str(dest_path / file_path.name))
            except Exception as e:
                print(f"Could not move {file_path.name} to core: {e}")

@mathematical_certainty()
def fnmatch_any(name, pattern):
    """Simple pattern matching function."""
    import re
    # Convert glob pattern to regex
    pattern = pattern.replace('*', '.*').replace('?', '.')
    return re.match(f'^{pattern}$', name, re.IGNORECASE) is not None

@mathematical_certainty()
def move_documentation_files(base_path):
    """Move documentation files to appropriate directories."""
    base_path = Path(base_path)
    
    # Documentation mappings
    doc_mappings = {
        # Architecture docs
        "*ARCHITECTURE*": "docs/architecture/",
        "*ECOSYSTEM*": "docs/architecture/",
        "*THREE_TIER*": "docs/architecture/",
        "*IMPLEMENTATION_GUIDE*": "docs/architecture/",
        "*ROADMAP*": "docs/architecture/",
        "*SYSTEM_OVERVIEW*": "docs/architecture/",
        "*ENHANCED_ARCHITECTURE*": "docs/architecture/",
        
        # Technical docs
        "*TECHNICAL*": "docs/technical/",
        "*SPECIFICATION*": "docs/technical/",
        "*MATHEMATICAL*": "docs/technical/",
        "*VALIDATION*": "docs/technical/",
        "*PROOF*": "docs/technical/",
        "*COMPLETION_SUMMARY*": "docs/technical/",
        "*AUDIT*": "docs/technical/",
        "*ANALYSIS*": "docs/technical/",
        "*TECHNICAL_SPECIFICATION*": "docs/technical/",
        
        # Legal/compliance docs
        "*LICENSE*": "docs/legal/",
        "*EULA*": "docs/legal/",
        "*LEGAL*": "docs/legal/",
        "*COMPLIANCE*": "docs/legal/",
        "*SECURITY_COMPLIANCE*": "docs/legal/",
        
        # User guides
        "*USER*": "docs/user_guides/",
        "*GUIDE*": "docs/user_guides/",
        "*MANUAL*": "docs/user_guides/",
        "*TUTORIAL*": "docs/user_guides/",
        "*README*": "docs/user_guides/"
    }
    
    # Get all markdown files in root
    root_md_files = list(base_path.glob("*.md"))
    
    for file_path in root_md_files:
        moved = False
        
        # Skip the main README
        if file_path.name == "README.md":
            continue
            
        # Check each pattern
        for pattern, dest_dir in doc_mappings.items():
            if fnmatch_any(str(file_path.name), pattern):
                dest_path = base_path / dest_dir
                print(f"Moving {file_path.name} to {dest_path}/")
                try:
                    shutil.move(str(file_path), str(dest_path / file_path.name))
                    moved = True
                    break
                except Exception as e:
                    print(f"Could not move {file_path.name}: {e}")
        
        # If not matched, move to docs/technical as default
        if not moved:
            dest_path = base_path / "docs/technical"
            print(f"Moving {file_path.name} to {dest_path}/ (default)")
            try:
                shutil.move(str(file_path), str(dest_path / file_path.name))
            except Exception as e:
                print(f"Could not move {file_path.name} to technical: {e}")

def move_test_files(base_path):
    """Move test files to appropriate test directories."""
    base_path = Path(base_path)
    
    # Get test files
    test_files = list(base_path.glob("*test*.py")) + list(base_path.glob("test_*.py")) + list(base_path.glob("tests_*.py"))
    
    for file_path in test_files:
        # Determine type of test
        content = ""
        try:
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read().lower()
        except:
            pass
            
        dest_dir = "tests/unit/"  # Default
        
        if "integration" in content or "end_to_end" in content or "workflow" in content:
            dest_dir = "tests/integration/"
        elif "performance" in content or "benchmark" in content or "load" in content:
            dest_dir = "tests/performance/"
        
        dest_path = base_path / dest_dir
        print(f"Moving {file_path.name} to {dest_path}/")
        try:
            shutil.move(str(file_path), str(dest_path / file_path.name))
        except Exception as e:
            print(f"Could not move {file_path.name}: {e}")

@mathematical_certainty()
def move_script_files(base_path):
    """Move script files to appropriate script directories."""
    base_path = Path(base_path)
    
    # Get script files (bat, sh, ps1, etc.)
    script_patterns = ["*.bat", "*.sh", "*.ps1", "*.cmd", "*.py"]  # Some Python files might be scripts
    
    for pattern in script_patterns:
        script_files = list(base_path.glob(pattern))
        
        for file_path in script_files:
            # Skip if already moved
            if str(file_path.parent) != str(base_path):
                continue
                
            # Determine script type
            name_lower = file_path.name.lower()
            
            dest_dir = "scripts/utility/"  # Default
            
            if "build" in name_lower or "compile" in name_lower:
                dest_dir = "scripts/build/"
            elif "deploy" in name_lower or "install" in name_lower or "setup" in name_lower:
                dest_dir = "scripts/deploy/"
            elif "run" in name_lower or "start" in name_lower or "launch" in name_lower:
                dest_dir = "scripts/utility/"  # Actually these are utility scripts
            elif "clean" in name_lower or "cleanup" in name_lower or "remove" in name_lower:
                dest_dir = "scripts/utility/"
            elif "update" in name_lower or "upgrade" in name_lower:
                dest_dir = "scripts/utility/"
                
            # Special handling for Python files that are actually scripts
            if file_path.suffix == '.py':
                try:
                    with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                        content = f.read().lower()
                        
                    if "main" in content and ("if __name__ ==" in content or "__main__" in content):
                        # This is likely a script, not a library
                        if "build" in content or "compile" in content:
                            dest_dir = "scripts/build/"
                        elif "deploy" in content or "install" in content:
                            dest_dir = "scripts/deploy/"
                        elif "test" in content or "validate" in content:
                            # These might be test files, but if they're run as scripts, keep as utility
                            dest_dir = "scripts/utility/"
                except:
                    pass
            
            dest_path = base_path / dest_dir
            print(f"Moving {file_path.name} to {dest_path}/")
            try:
                shutil.move(str(file_path), str(dest_path / file_path.name))
            except Exception as e:
                print(f"Could not move {file_path.name}: {e}")

@mathematical_certainty()
def move_config_files(base_path):
    """Move configuration files to config directory."""
    base_path = Path(base_path)
    
    # Config-like files
    config_patterns = [
        "*.toml", "*.yaml", "*.yml", "*.json", "*.ini", "*.cfg", "*.conf",
        "*config*", "*setting*", "*environment*", "*env*"
    ]
    
    for pattern in config_patterns:
        config_files = list(base_path.glob(pattern))
        
        for file_path in config_files:
            # Skip if already moved
            if str(file_path.parent) != str(base_path):
                continue
                
            dest_path = base_path / "config"
            print(f"Moving {file_path.name} to {dest_path}/")
            try:
                shutil.move(str(file_path), str(dest_path / file_path.name))
            except Exception as e:
                print(f"Could not move {file_path.name}: {e}")

def main():
    """Auto-generated docstring by HoloMisha Omega."""
    base_path = Path(_HM_ROOT)
    
    print("Starting project reorganization...")
    print(f"Base path: {base_path}")
    
    # Create directory structure
    print("\n1. Creating directory structure...")
    create_directory_structure(base_path)
    
    # Move files by type
    print("\n2. Moving Python source files...")
    move_python_files(base_path)
    
    print("\n3. Moving documentation files...")
    move_documentation_files(base_path)
    
    print("\n4. Moving test files...")
    move_test_files(base_path)
    
    print("\n5. Moving script files...")
    move_script_files(base_path)
    
    print("\n6. Moving configuration files...")
    move_config_files(base_path)
    
    print("\nProject reorganization completed!")
    print("\nSummary of new structure:")
    print("- src/: Source code organized by domain (core, linear_math, realityforge, admin, security)")
    print("- docs/: Documentation organized by type (architecture, technical, legal, user_guides)") 
    print("- tests/: Tests organized by type (unit, integration, performance)")
    print("- scripts/: Scripts organized by purpose (build, deploy, utility)")
    print("- config/: Configuration files")
    print("- tools/: Development tools")
    print("\nThe root directory is now clean and contains only essential project files.")

if __name__ == "__main__":
    main()
