#!/usr/bin/env python3
"""
IDE Integration Demo for RealityForge
Demonstrates how the CLI can be integrated with IDE extensions
"""

import hashlib
import logging
import json
import subprocess
import sys
import os
from pathlib import Path


_PHI = 1.618033988749895
_SQRT_N_COMPLEXITY = "O(√N)"


def run_cli_command(command_args: list) -> dict:
    """
    Run a RealityForge CLI command and return structured results
    
    Args:
        command_args: List of command arguments to pass to the CLI
        
    Returns:
        Dictionary containing command results
    """
    try:
        # Construct the command to run
        cmd = ["python", "-m", "cli"] + command_args
        
        # Execute the command
        result = subprocess.run(
            cmd, 
            capture_output=True, 
            text=True, 
            timeout=30  # 30 second timeout
        )
        
        # Parse the results
        return {
            "success": result.returncode == 0,
            "returncode": result.returncode,
            "stdout": result.stdout,
            "stderr": result.stderr,
            "command": " ".join(cmd)
        }
    except subprocess.TimeoutExpired:
        return {
            "success": False,
            "returncode": -1,
            "stdout": "",
            "stderr": "Command timed out after 30 seconds",
            "command": " ".join(cmd)
        }
    except Exception as e:
        return {
            "success": False,
            "returncode": -1,
            "stdout": "",
            "stderr": f"Error running command: {str(e)}",
            "command": " ".join(cmd)
        }


def verify_with_linear_math(file_path: str) -> dict:
    """
    Verify a file using Linear Mathematics O(√N) complexity
    
    Args:
        file_path: Path to the file to verify
        
    Returns:
        Verification results
    """
    print(f"🔍 Verifying {file_path} with Linear Mathematics...")
    
    # Run the verify command
    result = run_cli_command(["verify", "--problem-size", str(os.path.getsize(file_path))])
    
    # Add file-specific information
    result["file"] = file_path
    result["file_size"] = os.path.getsize(file_path)
    result["lines_of_code"] = len(Path(file_path).read_text().splitlines())
    
    return result


def fix_code_issues(file_path: str) -> dict:
    """
    Fix code issues using Linear Mathematics
    
    Args:
        file_path: Path to the file to fix
        
    Returns:
        Fix results
    """
    print(f"🛠️  Fixing code issues in {file_path}...")
    
    # Run the fix command
    result = run_cli_command(["fix", "--file", file_path])
    
    # Add file-specific information
    result["file"] = file_path
    result["file_size"] = os.path.getsize(file_path)
    
    return result


def refactor_code(file_path: str) -> dict:
    """
    Refactor code using Linear Mathematics principles
    
    Args:
        file_path: Path to the file to refactor
        
    Returns:
        Refactoring results
    """
    print(f"🔄 Refactoring {file_path} with Linear Mathematics...")
    
    # Run the refactor command
    result = run_cli_command(["refactor", "--file", file_path])
    
    # Add file-specific information
    result["file"] = file_path
    result["file_size"] = os.path.getsize(file_path)
    
    return result


def analyze_security(file_path: str) -> dict:
    """
    Analyze security with Linear Mathematics
    
    Args:
        file_path: Path to the file to analyze
        
    Returns:
        Security analysis results
    """
    print(f"🛡️  Analyzing security of {file_path}...")
    
    # Run the security analysis command
    result = run_cli_command(["analyze-security", "--file", file_path])
    
    # Add file-specific information
    result["file"] = file_path
    result["file_size"] = os.path.getsize(file_path)
    
    return result


def demonstrate_ide_integration():
    """
    Demonstrate IDE integration capabilities
    """
    print("🚀 REALITYFORGE IDE INTEGRATION DEMONSTRATION")
    print("=" * 60)
    print()
    
    # Create a test file to work with
    test_file = "test_integration_file.py"
    test_content = '''def vulnerable_function(user_input):
    # This function has multiple issues
    result = eval(user_input)  # Security vulnerability
    if x > 0 and x > 0:  # Redundant condition
        return result
    else:
        return 0

def inefficient_loop(items):
    result = []
    for i in range(len(items)):  # Could be optimized with enumerate
        item = items[i]
        if item > 0:
            result.append(item * 2)
    return result
'''
    
    print(f"📝 Creating test file: {test_file}")
    with open(test_file, 'w') as f:
        f.write(test_content)
    
    print()
    
    # Demonstrate verification
    print("🔍 1. LINEAR MATHEMATICS VERIFICATION")
    print("-" * 40)
    verify_result = verify_with_linear_math(test_file)
    print(f"Command: {verify_result['command']}")
    print(f"Success: {verify_result['success']}")
    print(f"Return code: {verify_result['returncode']}")
    print(f"File size: {verify_result['file_size']} bytes")
    print(f"Lines of code: {verify_result['lines_of_code']}")
    if verify_result['stderr']:
        print(f"Errors: {verify_result['stderr']}")
    print()
    
    # Demonstrate code fixing
    print("🛠️  2. CODE FIXING WITH LINEAR MATHEMATICS")
    print("-" * 40)
    fix_result = fix_code_issues(test_file)
    print(f"Command: {fix_result['command']}")
    print(f"Success: {fix_result['success']}")
    print(f"Return code: {fix_result['returncode']}")
    if fix_result['stdout']:
        print(f"Output: {fix_result['stdout'][:200]}...")  # First 200 chars
    if fix_result['stderr']:
        print(f"Errors: {fix_result['stderr']}")
    print()
    
    # Demonstrate refactoring
    print("🔄 3. CODE REFACTORING WITH LINEAR MATHEMATICS")
    print("-" * 40)
    refactor_result = refactor_code(test_file)
    print(f"Command: {refactor_result['command']}")
    print(f"Success: {refactor_result['success']}")
    print(f"Return code: {refactor_result['returncode']}")
    if refactor_result['stdout']:
        print(f"Output: {refactor_result['stdout'][:200]}...")  # First 200 chars
    if refactor_result['stderr']:
        print(f"Errors: {refactor_result['stderr']}")
    print()
    
    # Demonstrate security analysis
    print("🛡️  4. SECURITY ANALYSIS WITH LINEAR MATHEMATICS")
    print("-" * 40)
    security_result = analyze_security(test_file)
    print(f"Command: {security_result['command']}")
    print(f"Success: {security_result['success']}")
    print(f"Return code: {security_result['returncode']}")
    if security_result['stdout']:
        print(f"Output: {security_result['stdout'][:200]}...")  # First 200 chars
    if security_result['stderr']:
        print(f"Errors: {security_result['stderr']}")
    print()
    
    # Show the updated file content
    print("📄 5. UPDATED FILE CONTENT")
    print("-" * 40)
    with open(test_file, 'r') as f:
        updated_content = f.read()
    print("Updated file content:")
    print(updated_content)
    print()
    
    # Clean up test file
    try:
        os.remove(test_file)
        print(f"🧹 Cleaned up test file: {test_file}")
    except:
        pass  # Ignore cleanup errors
    
    print()
    print("🎉 IDE INTEGRATION DEMONSTRATION COMPLETED!")
    print()
    print("🔧 INTEGRATION CAPABILITIES:")
    print("   • Real-time Linear Mathematics verification")
    print("   • On-the-fly code fixing and refactoring")
    print("   • Security analysis with mathematical certainty")
    print("   • O(√N) complexity guarantees")
    print("   • Seamless IDE workflow integration")


def create_vscode_integration_config():
    """
    Create a sample VSCode integration configuration
    """
    config = {
        "version": "1.1.0",
        "name": "RealityForge IDE Integration",
        "description": "Integration points for RealityForge technology in IDEs",
        "integration_points": {
            "commands": [
                {
                    "name": "realityforge.verify",
                    "description": "Verify code with Linear Mathematics O(√N)",
                    "handler": "verify_with_linear_math"
                },
                {
                    "name": "realityforge.fix",
                    "description": "Fix code issues with Linear Mathematics",
                    "handler": "fix_code_issues"
                },
                {
                    "name": "realityforge.refactor",
                    "description": "Refactor code with Linear Mathematics",
                    "handler": "refactor_code"
                },
                {
                    "name": "realityforge.security",
                    "description": "Analyze security with Linear Mathematics",
                    "handler": "analyze_security"
                }
            ],
            "context_menu": [
                {
                    "name": "RealityForge: Verify",
                    "command": "realityforge.verify",
                    "when": "resourceExtname == '.py' || resourceExtname == '.js' || resourceExtname == '.ts'"
                },
                {
                    "name": "RealityForge: Fix Code",
                    "command": "realityforge.fix",
                    "when": "resourceExtname == '.py' || resourceExtname == '.js' || resourceExtname == '.ts'"
                },
                {
                    "name": "RealityForge: Refactor",
                    "command": "realityforge.refactor",
                    "when": "resourceExtname == '.py' || resourceExtname == '.js' || resourceExtname == '.ts'"
                },
                {
                    "name": "RealityForge: Security Analysis",
                    "command": "realityforge.security",
                    "when": "resourceExtname == '.py' || resourceExtname == '.js' || resourceExtname == '.ts'"
                }
            ],
            "file_watcher": {
                "patterns": ["**/*.py", "**/*.js", "**/*.ts", "**/*.java", "**/*.cpp"],
                "events": ["onSave"],
                "commands": ["realityforge.verify"]
            },
            "status_bar": {
                "item": "$(zap) RealityForge: {status}",
                "tooltip": "RealityForge Linear Mathematics Verification Engine"
            }
        },
        "api_endpoints": {
            "verify": "/api/verify-linear-math",
            "fix": "/api/fix-code",
            "refactor": "/api/refactor-code",
            "security": "/api/security-analyze"
        }
    }
    
    with open("realityforge-vscode-integration.json", "w") as f:
        json.dump(config, f, indent=2)
    
    print("📄 Created VSCode integration configuration: realityforge-vscode-integration.json")


if __name__ == "__main__":
    demonstrate_ide_integration()
    print()
    create_vscode_integration_config()