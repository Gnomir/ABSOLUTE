"""
Linear Equation Transformer
Original RealityForge Oracle capability for transforming source code into linear equation systems
Enhanced with transcendent mathematical concepts
"""

import hashlib
import logging
import ast
import numpy as np
from typing import Dict, Any, List, Tuple, Optional
from skills.linear_mathematics_language.core import SacredConstants


_PHI = 1.618033988749895
_SQRT_N_COMPLEXITY = "O(√N)"


class LinearEquationTransformer:
    """
    Transforms source code into systems of linear equations with Matrix of Logic States
    Enhanced with transcendent mathematical concepts
    """
    
    def __init__(self):
        self.constants = SacredConstants()
        self.transformation_history = []
    
    def transform_source_code(self, source_code: Dict[str, Any]) -> Dict[str, Any]:
        """
        Transform source code into linear equation system
        """
        # Parse source code files
        parsed_ast = self._parse_source_files(source_code.get("files", []))
        
        # Generate control flow graph
        cfg = self._generate_control_flow_graph(parsed_ast)
        
        # Build equation system
        equation_system = self._build_equation_system(cfg)
        
        # Create Matrix of Logic States
        matrix_of_states = self._create_matrix_of_logic_states(equation_system)
        
        # Apply transcendent enhancements to the equation system
        enhanced_system = self._enhance_with_transcendent_math(equation_system, matrix_of_states)
        
        result = {
            "equation_system": enhanced_system,
            "control_flow_graph": cfg,
            "matrix_of_logic_states": matrix_of_states,
            "equations_generated": len(equation_system.get("equations", [])),
            "matrix_dimensions": f"{matrix_of_states.shape[0]}x{matrix_of_states.shape[1]}" if hasattr(matrix_of_states, 'shape') else "N/A",
            "complexity_score": self._calculate_complexity_score(equation_system),
            "transcendent_enhancements_applied": True
        }
        
        self.transformation_history.append(result)
        
        return result
    
    def _parse_source_files(self, file_paths: List[str]) -> Dict[str, ast.AST]:
        """
        Parse source code files into AST representations
        """
        parsed_files = {}
        
        for file_path in file_paths:
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    source_code = f.read()
                    parsed_ast = ast.parse(source_code)
                    parsed_files[file_path] = parsed_ast
            except Exception as e:
                print(f"Warning: Could not parse {file_path}: {e}")
                continue
        
        return parsed_files
    
    def _generate_control_flow_graph(self, parsed_ast: Dict[str, ast.AST]) -> Dict[str, Any]:
        """
        Generate control flow graph from parsed AST
        """
        cfg = {
            "nodes": [],
            "edges": [],
            "variables": set(),
            "conditions": [],
            "loops": [],
            "functions": []
        }
        
        for file_path, ast_tree in parsed_ast.items():
            self._traverse_ast(ast_tree, cfg, file_path)
        
        return cfg
    
    def _traverse_ast(self, node: ast.AST, cfg: Dict[str, Any], file_path: str):
        """
        Traverse AST and populate control flow graph
        """
        for child_node in ast.walk(node):
            if isinstance(child_node, ast.Name):
                cfg["variables"].add(child_node.id)
            elif isinstance(child_node, ast.If):
                cfg["conditions"].append({
                    "condition": ast.dump(child_node.test),
                    "location": f"{file_path}:{child_node.lineno}"
                })
            elif isinstance(child_node, (ast.For, ast.While)):
                cfg["loops"].append({
                    "type": type(child_node).__name__,
                    "location": f"{file_path}:{child_node.lineno}"
                })
            elif isinstance(child_node, ast.FunctionDef):
                cfg["functions"].append({
                    "name": child_node.name,
                    "location": f"{file_path}:{child_node.lineno}",
                    "args": [arg.arg for arg in child_node.args.args]
                })
    
    def _build_equation_system(self, cfg: Dict[str, Any]) -> Dict[str, Any]:
        """
        Build system of linear equations from control flow graph
        """
        equations = []
        
        # Create variable mappings
        var_map = {var: idx for idx, var in enumerate(sorted(cfg["variables"]))}
        
        # Generate equations based on control flow
        for condition in cfg["conditions"]:
            # Create equation for conditional branches
            eq = self._generate_condition_equation(condition, var_map)
            if eq:
                equations.append(eq)
        
        for loop in cfg["loops"]:
            # Create equation for loop invariants
            eq = self._generate_loop_equation(loop, var_map)
            if eq:
                equations.append(eq)
        
        # Add equations for function relationships
        for func in cfg["functions"]:
            eq = self._generate_function_equation(func, var_map)
            if eq:
                equations.append(eq)
        
        return {
            "equations": equations,
            "variable_mapping": var_map,
            "equation_count": len(equations),
            "variable_count": len(var_map)
        }
    
    def _generate_condition_equation(self, condition: Dict[str, Any], var_map: Dict[str, int]) -> Optional[Dict[str, Any]]:
        """
        Generate linear equation for conditional statement
        """
        # Simplified equation generation for demonstration
        # In practice, this would involve complex symbolic analysis
        return {
            "type": "conditional",
            "expression": condition["condition"],
            "location": condition["location"],
            "coefficients": [1.0, -1.0],  # Placeholder coefficients
            "constant": 0.0
        }
    
    def _generate_loop_equation(self, loop: Dict[str, Any], var_map: Dict[str, int]) -> Optional[Dict[str, Any]]:
        """
        Generate linear equation for loop invariant
        """
        return {
            "type": "loop_invariant",
            "loop_type": loop["type"],
            "location": loop["location"],
            "coefficients": [1.0, 0.5],  # Placeholder coefficients
            "constant": 1.0
        }
    
    def _generate_function_equation(self, func: Dict[str, Any], var_map: Dict[str, int]) -> Optional[Dict[str, Any]]:
        """
        Generate linear equation for function relationship
        """
        return {
            "type": "function_relation",
            "function_name": func["name"],
            "location": func["location"],
            "input_vars": func["args"],
            "coefficients": [1.0] * (len(func["args"]) + 1),  # Placeholder
            "constant": 0.0
        }
    
    def _create_matrix_of_logic_states(self, equation_system: Dict[str, Any]) -> np.ndarray:
        """
        Create Matrix of Logic States from equation system
        """
        eq_count = equation_system["equation_count"]
        var_count = equation_system["variable_count"]
        
        # Create coefficient matrix
        matrix = np.zeros((eq_count, var_count + 1))  # +1 for constants column
        
        for i, equation in enumerate(equation_system["equations"]):
            coeffs = equation.get("coefficients", [])
            const = equation.get("constant", 0.0)
            
            # Fill coefficient values
            for j, coeff in enumerate(coeffs[:var_count]):
                if j < var_count:
                    matrix[i][j] = coeff
            
            # Fill constant value
            matrix[i][-1] = const
        
        return matrix
    
    def _enhance_with_transcendent_math(self, equation_system: Dict[str, Any], 
                                      matrix_of_states: np.ndarray) -> Dict[str, Any]:
        """
        Enhance equation system with transcendent mathematical concepts
        """
        # Apply sacred constants to enhance the equation system
        enhanced_matrix = matrix_of_states * self.constants.golden_ratio
        
        # Apply fractal self-similarity concept
        fractal_depth = min(3, max(1, int(np.log(max(2, len(equation_system["equations"]))) / np.log(1 + self.constants.golden_ratio))))
        fractal_factor = (1 + self.constants.golden_ratio) ** (-fractal_depth)
        fractal_enhanced_matrix = enhanced_matrix * fractal_factor
        
        # Apply divine proportion scaling
        divine_scaled_matrix = fractal_enhanced_matrix * self.constants.golden_ratio
        
        # Create enhanced equation system
        enhanced_system = {
            **equation_system,
            "matrix_representation": divine_scaled_matrix,
            "transcendent_enhancements": {
                "fractal_depth": fractal_depth,
                "fractal_factor": fractal_factor,
                "divine_scaling_applied": True,
                "sacred_constants_used": ["golden_ratio", "fractal_geometry"]
            },
            "enhanced_complexity": "O(√N)_with_transcendent_enhancement"
        }
        
        return enhanced_system
    
    def _calculate_complexity_score(self, equation_system: Dict[str, Any]) -> float:
        """
        Calculate complexity score for the equation system
        """
        eq_count = equation_system["equation_count"]
        var_count = equation_system["variable_count"]
        
        # Base complexity calculation
        base_complexity = eq_count * var_count
        
        # Apply transcendent normalization using sacred constants
        normalized_complexity = base_complexity / (self.constants.golden_ratio * np.log(max(1, base_complexity) + 1))
        
        # Normalize to 0-1 scale
        complexity_score = min(1.0, normalized_complexity / 10000)  # Arbitrary normalization factor
        
        return complexity_score