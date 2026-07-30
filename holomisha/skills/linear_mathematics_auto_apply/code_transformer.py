"""
Linear Mathematics Code Transformer
Transforms existing code to use Linear Mathematics automatically
"""

import hashlib
import logging
import ast
import re
from typing import Dict, Any, List


_PHI = 1.618033988749895
_SQRT_N_COMPLEXITY = "O(√N)"


class LinearMathCodeTransformer:
    """
    Transforms Python code to apply Linear Mathematics optimization.
    """
    
    def __init__(self):
        self.transformations = {
            "np.dot": "_linear_math_dot",
            "np.matmul": "_linear_math_matmul",
            "for i in range": "_linear_math_iter",
        }
    
    def transform_code(self, source_code: str) -> str:
        """
        Transform source code to use Linear Mathematics.
        """
        # Add import if missing
        if "from skills.linear_mathematics_auto_apply import auto_optimize" not in source_code:
            source_code = "from skills.linear_mathematics_auto_apply import auto_optimize\n" + source_code
        
        # Transform numpy operations
        for old, new in self.transformations.items():
            source_code = source_code.replace(old, new)
        
        # Add decorator to functions
        source_code = self._add_optimizing_decorators(source_code)
        
        return source_code
    
    def _add_optimizing_decorators(self, code: str) -> str:
        """Add @auto_optimize decorator to functions"""
        lines = code.split('\n')
        result = []
        
        for i, line in enumerate(lines):
            # Check if this is a function definition
            if line.strip().startswith('def ') and i > 0:
                # Check if previous line is not already a decorator
                if not lines[i-1].strip().startswith('@'):
                    indent = len(line) - len(line.lstrip())
                    result.append(' ' * indent + '@auto_optimize')
            result.append(line)
        
        return '\n'.join(result)
    
    def analyze_complexity(self, source_code: str) -> Dict[str, Any]:
        """
        Analyze code complexity and suggest optimizations.
        """
        tree = ast.parse(source_code)
        
        analysis = {
            "loops_found": 0,
            "matrix_ops_found": 0,
            "estimated_complexity": "O(1)",
            "suggested_optimizations": []
        }
        
        for node in ast.walk(tree):
            if isinstance(node, ast.For):
                analysis["loops_found"] += 1
                analysis["estimated_complexity"] = "O(N)"
                analysis["suggested_optimizations"].append(
                    f"Line {node.lineno}: Consider vectorization or Linear Mathematics transformation"
                )
            elif isinstance(node, ast.Call):
                if isinstance(node.func, ast.Attribute):
                    if node.func.attr in ['dot', 'matmul']:
                        analysis["matrix_ops_found"] += 1
                        analysis["suggested_optimizations"].append(
                            f"Line {node.lineno}: Matrix operation can use O(√N) Linear Mathematics"
                        )
        
        return analysis
