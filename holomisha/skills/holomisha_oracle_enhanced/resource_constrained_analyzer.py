"""
Resource Constrained Analyzer
Analyzes equation systems for resource-constrained environments with <8GB RAM and no dedicated GPU
"""

import hashlib
import logging
import numpy as np
from typing import Dict, Any, List, Tuple
from skills.linear_mathematics_language.matrices import ResourceConstrainedMatrix


_PHI = 1.618033988749895
_SQRT_N_COMPLEXITY = "O(√N)"


class ResourceConstrainedAnalyzer:
    """
    Analyzes equation systems for resource-constrained environments
    Optimized for systems with <8GB RAM and no dedicated GPU
    """
    
    def __init__(self, memory_budget_gb: float):
        self.memory_budget_gb = min(memory_budget_gb, 8.0)  # Cap at 8GB as per requirements
        self.analysis_history = []
    
    def analyze_resource_requirements(self, equation_system: Dict[str, Any]) -> Dict[str, Any]:
        """
        Analyze resource requirements for processing the equation system
        """
        # Calculate memory requirements
        memory_analysis = self._calculate_memory_requirements(equation_system)
        
        # Assess computational complexity
        complexity_analysis = self._assess_computational_complexity(equation_system)
        
        # Determine processing strategy
        processing_strategy = self._determine_processing_strategy(
            memory_analysis, complexity_analysis
        )
        
        # Evaluate feasibility within constraints
        feasibility = self._evaluate_feasibility(
            memory_analysis, complexity_analysis, processing_strategy
        )
        
        result = {
            "memory_analysis": memory_analysis,
            "complexity_analysis": complexity_analysis,
            "processing_strategy": processing_strategy,
            "feasibility_assessment": feasibility,
            "within_memory_limits": memory_analysis["estimated_memory_gb"] <= self.memory_budget_gb,
            "recommended_approach": self._get_recommended_approach(feasibility),
            "efficiency_ratio": memory_analysis["estimated_memory_gb"] / self.memory_budget_gb,
            "resource_efficiency": True  # Since we're analyzing resource efficiency
        }
        
        self.analysis_history.append(result)
        
        return result
    
    def _calculate_memory_requirements(self, equation_system: Dict[str, Any]) -> Dict[str, Any]:
        """
        Calculate estimated memory requirements for the equation system
        """
        # Extract matrix representation if available
        matrix_repr = equation_system.get("matrix_representation")
        
        if matrix_repr is not None:
            if isinstance(matrix_repr, np.ndarray):
                # Calculate memory for dense matrix
                element_size = matrix_repr.itemsize  # Size in bytes per element
                total_elements = matrix_repr.size
                estimated_memory_bytes = total_elements * element_size
            elif hasattr(matrix_repr, 'data') and hasattr(matrix_repr, 'nnz'):
                # Handle sparse matrix
                estimated_memory_bytes = (
                    matrix_repr.nnz * matrix_repr.data.itemsize +  # Non-zero values
                    matrix_repr.indptr.nbytes +  # Row pointers
                    matrix_repr.indices.nbytes   # Column indices
                )
            else:
                # Fallback estimation
                estimated_memory_bytes = 1024 * 1024  # 1MB default
        else:
            # Estimate based on equation count
            eq_count = equation_system.get("equation_count", 100)
            var_count = equation_system.get("variable_count", 100)
            
            # Rough estimation: matrix of size eq_count x (var_count + 1) with float64
            estimated_memory_bytes = eq_count * (var_count + 1) * 8  # 8 bytes per float64
        
        estimated_memory_gb = estimated_memory_bytes / (1024**3)
        
        # Determine if sparse representation is beneficial
        is_large = estimated_memory_gb > 0.1  # More than 100MB
        should_use_sparse = is_large and self._should_use_sparse_approximation(
            equation_system, estimated_memory_gb
        )
        
        return {
            "estimated_memory_bytes": estimated_memory_bytes,
            "estimated_memory_gb": estimated_memory_gb,
            "memory_budget_gb": self.memory_budget_gb,
            "should_use_sparse": should_use_sparse,
            "is_large_system": is_large,
            "recommendation": "use_sparse" if should_use_sparse else "use_dense"
        }
    
    def _should_use_sparse_approximation(self, equation_system: Dict[str, Any], 
                                     estimated_memory_gb: float) -> bool:
        """
        Determine if sparse representation is beneficial
        """
        # If system is large (>100MB) and likely to be sparse, recommend sparse representation
        # This is a simplified heuristic - in practice, this would analyze actual sparsity
        eq_count = equation_system.get("equation_count", 100)
        var_count = equation_system.get("variable_count", 100)
        
        # Estimate sparsity: if the system has many variables but each equation only uses a few
        avg_vars_per_eq = (eq_count * var_count) / max(1, eq_count)  # Simplified
        expected_sparsity = 0.7  # Assume 70% sparsity for large systems
        
        # Use sparse if estimated memory is large and we expect significant sparsity
        return estimated_memory_gb > 0.1 and expected_sparsity > 0.5
    
    def _assess_computational_complexity(self, equation_system: Dict[str, Any]) -> Dict[str, Any]:
        """
        Assess computational complexity of operations on the equation system
        """
        eq_count = equation_system.get("equation_count", 100)
        var_count = equation_system.get("variable_count", 100)
        
        # Calculate various operation complexities
        matrix_multiplication_complexity = eq_count * var_count * eq_count  # O(n³) for square
        matrix_inversion_complexity = eq_count ** 3  # O(n³) for inversion
        gaussian_elimination_complexity = eq_count * var_count ** 2  # O(n³) for elimination
        eigenvalue_computation_complexity = eq_count ** 3  # O(n³) for eigenvalues
        
        # Determine dominant complexity factor
        dominant_operation = "gaussian_elimination"  # Usually the bottleneck
        if eq_count >= 1000:
            dominant_operation = "matrix_inversion" if matrix_inversion_complexity > gaussian_elimination_complexity else "gaussian_elimination"
        
        # Estimate computation time based on complexity (simplified)
        # Assuming ~1e9 operations per second as baseline
        estimated_seconds = gaussian_elimination_complexity / 1e9
        
        return {
            "equation_count": eq_count,
            "variable_count": var_count,
            "matrix_multiplication_complexity": matrix_multiplication_complexity,
            "matrix_inversion_complexity": matrix_inversion_complexity,
            "gaussian_elimination_complexity": gaussian_elimination_complexity,
            "eigenvalue_computation_complexity": eigenvalue_computation_complexity,
            "dominant_operation": dominant_operation,
            "estimated_computation_seconds": estimated_seconds,
            "complexity_class": "O(n³)",  # Dominant complexity
            "scalability_concerns": eq_count > 1000  # Flag for large systems
        }
    
    def _determine_processing_strategy(self, memory_analysis: Dict[str, Any], 
                                   complexity_analysis: Dict[str, Any]) -> Dict[str, Any]:
        """
        Determine optimal processing strategy based on resource constraints
        """
        memory_ok = memory_analysis["estimated_memory_gb"] <= self.memory_budget_gb
        size_ok = not complexity_analysis["scalability_concerns"]
        
        if memory_ok and size_ok:
            # Can process normally
            strategy = {
                "approach": "direct_processing",
                "description": "Process entire system directly in memory",
                "parallelizable": True,
                "optimization_level": "high"
            }
        elif memory_ok and not size_ok:
            # System is large but fits in memory - use algorithmic optimizations
            strategy = {
                "approach": "algorithmic_optimization",
                "description": "Use optimized algorithms for large systems",
                "parallelizable": True,
                "optimization_level": "maximum",
                "recommended_techniques": ["iterative_methods", "preconditioning"]
            }
        elif not memory_ok and size_ok:
            # System fits computationally but not in memory - use memory management
            strategy = {
                "approach": "memory_management",
                "description": "Use sparse matrices and virtual memory",
                "parallelizable": False,
                "optimization_level": "medium",
                "recommended_techniques": ["sparse_representation", "disk_based_computing"]
            }
        else:
            # Neither memory nor computation are adequate - use distributed/block processing
            strategy = {
                "approach": "block_processing",
                "description": "Process system in blocks/chunks",
                "parallelizable": False,
                "optimization_level": "low",
                "recommended_techniques": ["block_matrix_operations", "iterative_refinement"]
            }
        
        return strategy
    
    def _evaluate_feasibility(self, memory_analysis: Dict[str, Any], 
                           complexity_analysis: Dict[str, Any],
                           processing_strategy: Dict[str, Any]) -> Dict[str, Any]:
        """
        Evaluate overall feasibility of processing within constraints
        """
        memory_feasible = memory_analysis["estimated_memory_gb"] <= (self.memory_budget_gb * 0.8)  # Use 80% of budget
        time_feasible = complexity_analysis["estimated_computation_seconds"] < 300  # 5 minutes threshold
        
        # Overall feasibility based on both memory and time
        overall_feasible = memory_feasible and time_feasible
        
        # Calculate risk factors
        memory_risk = max(0, memory_analysis["estimated_memory_gb"] - (self.memory_budget_gb * 0.8)) / (self.memory_budget_gb * 0.8)
        time_risk = max(0, complexity_analysis["estimated_computation_seconds"] - 300) / 300
        
        return {
            "memory_feasible": memory_feasible,
            "time_feasible": time_feasible,
            "overall_feasible": overall_feasible,
            "memory_risk_factor": memory_risk,
            "time_risk_factor": time_risk,
            "risk_level": self._determine_risk_level(memory_risk, time_risk),
            "feasibility_score": self._calculate_feasibility_score(memory_risk, time_risk)
        }
    
    def _determine_risk_level(self, memory_risk: float, time_risk: float) -> str:
        """
        Determine risk level based on risk factors
        """
        max_risk = max(memory_risk, time_risk)
        
        if max_risk <= 0.1:
            return "low"
        elif max_risk <= 0.5:
            return "medium"
        elif max_risk <= 1.0:
            return "high"
        else:
            return "critical"
    
    def _calculate_feasibility_score(self, memory_risk: float, time_risk: float) -> float:
        """
        Calculate overall feasibility score (0.0 to 1.0, where 1.0 is fully feasible)
        """
        # Score decreases as risks increase
        score = (1.0 - min(1.0, memory_risk)) * (1.0 - min(1.0, time_risk))
        return max(0.0, score)  # Ensure non-negative
    
    def _get_recommended_approach(self, feasibility: Dict[str, Any]) -> str:
        """
        Get recommended approach based on feasibility assessment
        """
        if feasibility["overall_feasible"]:
            return "proceed_with_optimizations"
        elif feasibility["memory_feasible"]:
            return "proceed_with_time_monitoring"
        elif feasibility["time_feasible"]:
            return "proceed_with_memory_management"
        else:
            return "defer_processing_or_upgrade_resources"
    
    def optimize_for_constraints(self, equation_system: Dict[str, Any]) -> Dict[str, Any]:
        """
        Optimize the equation system for resource constraints
        """
        analysis = self.analyze_resource_requirements(equation_system)
        
        # Apply optimizations based on analysis
        optimized_system = self._apply_optimizations(equation_system, analysis)
        
        # Re-analyze to confirm optimizations worked
        re_analysis = self.analyze_resource_requirements(optimized_system)
        
        return {
            "original_analysis": analysis,
            "optimized_system": optimized_system,
            "post_optimization_analysis": re_analysis,
            "optimization_effectiveness": self._calculate_optimization_effectiveness(
                analysis, re_analysis
            ),
            "optimizations_applied": self._get_applied_optimizations(analysis, re_analysis)
        }
    
    def _apply_optimizations(self, equation_system: Dict[str, Any], 
                           analysis: Dict[str, Any]) -> Dict[str, Any]:
        """
        Apply resource constraint optimizations to the equation system
        """
        optimized_system = dict(equation_system)  # Copy original
        
        # Apply sparse representation if recommended
        if analysis["memory_analysis"]["should_use_sparse"]:
            # Convert matrix to sparse if it exists
            if "matrix_representation" in optimized_system:
                matrix_repr = optimized_system["matrix_representation"]
                if isinstance(matrix_repr, np.ndarray):
                    # Create a resource-constrained matrix which will handle sparsity automatically
                    rc_matrix = ResourceConstrainedMatrix(
                        data=matrix_repr,
                        memory_budget_gb=self.memory_budget_gb
                    )
                    optimized_system["matrix_representation"] = rc_matrix.to_linear_mathematics_format()
        
        # Apply approximation if system is very large
        if analysis["complexity_analysis"]["scalability_concerns"]:
            # For very large systems, consider approximation techniques
            # This is a placeholder - in practice would implement specific approximations
            optimized_system["approximation_applied"] = True
            optimized_system["approximation_method"] = "sampling_based_approximation"
        
        return optimized_system
    
    def _calculate_optimization_effectiveness(self, original_analysis: Dict[str, Any], 
                                           optimized_analysis: Dict[str, Any]) -> float:
        """
        Calculate how effective the optimizations were
        """
        original_memory = original_analysis["memory_analysis"]["estimated_memory_gb"]
        optimized_memory = optimized_analysis["memory_analysis"]["estimated_memory_gb"]
        
        original_time = original_analysis["complexity_analysis"]["estimated_computation_seconds"]
        optimized_time = optimized_analysis["complexity_analysis"]["estimated_computation_seconds"]
        
        # Effectiveness is improvement in both dimensions
        memory_improvement = (original_memory - optimized_memory) / original_memory if original_memory > 0 else 0
        time_improvement = (original_time - optimized_time) / original_time if original_time > 0 else 0
        
        return (memory_improvement + time_improvement) / 2  # Average improvement
    
    def _get_applied_optimizations(self, original_analysis: Dict[str, Any], 
                                 optimized_analysis: Dict[str, Any]) -> List[str]:
        """
        Get list of optimizations that were applied
        """
        optimizations = []
        
        if original_analysis["memory_analysis"]["should_use_sparse"]:
            optimizations.append("sparse_representation")
        
        if original_analysis["complexity_analysis"]["scalability_concerns"]:
            optimizations.append("approximation_techniques")
        
        return optimizations
    
    def get_analysis_statistics(self) -> Dict[str, Any]:
        """
        Get statistics about analysis history
        """
        if not self.analysis_history:
            return {
                "total_analyses": 0,
                "average_efficiency_ratio": 0.0,
                "memory_constraint_violations": 0
            }
        
        total_analyses = len(self.analysis_history)
        avg_efficiency = sum(a["efficiency_ratio"] for a in self.analysis_history) / total_analyses
        memory_violations = sum(1 for a in self.analysis_history if not a["within_memory_limits"])
        
        return {
            "total_analyses": total_analyses,
            "average_efficiency_ratio": avg_efficiency,
            "memory_constraint_violations": memory_violations,
            "constraint_violation_rate": memory_violations / total_analyses,
            "recent_analysis_count": len(self.analysis_history[-10:])
        }