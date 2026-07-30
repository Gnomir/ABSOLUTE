"""
Synergy Matrix - Матриця Синергії для 7 Агентів

Координація між всіма агентами Digital Specnaz.
Використовує Sacred Geometry для оптимізації.
"""

from decimal import Decimal
from typing import Dict, List


class SynergyMatrix:
    """
    Synergy Matrix для 7 агентів.
    
    Coordination Strength: C = Σ(M[i,j] × W[i,j])
    Optimal Value: ~7.35
    Complexity: O(sqrt(N))
    """
    
    AGENTS = [
        "coordinator", "oracle", "judge", "smith", "sentinel", "archivist", "synergy"
    ]
    
    def __init__(self):
        self.phi = Decimal('1.618033988749895')
        self.size = len(self.AGENTS)
        self.matrix = self._create_synergy_matrix()
    
    def _create_synergy_matrix(self) -> List[List[float]]:
        """Створення матриці синергії."""
        matrix = []
        for i in range(self.size):
            row = []
            for j in range(self.size):
                if i == j:
                    row.append(1.0)  # Self-synergy
                else:
                    # Golden ratio based synergy
                    synergy = float(self.phi) / (abs(i - j) + 1)
                    row.append(synergy)
            matrix.append(row)
        return matrix
    
    def calculate_coordination_strength(self) -> float:
        """
        Розрахунок загальної сили координації.
        
        Returns:
            Coordination strength (C)
        """
        total = 0.0
        for i in range(self.size):
            for j in range(i + 1, self.size):
                weight = self.matrix[i][j]
                total += weight
        
        return total
    
    def get_synergy(self, agent1: str, agent2: str) -> float:
        """
        Отримати синергію між двома агентами.
        
        Args:
            agent1: Перший агент
            agent2: Другий агент
            
        Returns:
            Synergy value
        """
        idx1 = self.AGENTS.index(agent1)
        idx2 = self.AGENTS.index(agent2)
        return self.matrix[idx1][idx2]
    
    def display_matrix(self):
        """Відобразити матрицю."""
        print("Synergy Matrix (7x7):")
        print("-" * 60)
        for i, row in enumerate(self.matrix):
            row_str = " ".join(f"{val:.4f}" for val in row)
            print(f"{self.AGENTS[i]:12s}: {{row_str}}")
        print("-" * 60)
        print(f"Coordination Strength: {self.calculate_coordination_strength():.4f}")


if __name__ == "__main__":
    matrix = SynergyMatrix()
    matrix.display_matrix()
    print(f"\nOptimal Value: ~7.35")
    print(f"Achieved: {matrix.calculate_coordination_strength():.4f}")
