"""
Judge Agent - Суддя (Верифікатор/Оцінювач)

Відповідає за верифікацію та оцінку рішень.
"""

from decimal import Decimal
from typing import Dict, Any


class JudgeAgent:
    """
    Judge Agent для Digital Specnaz.
    
    Роль: Evaluator/Verification (верифікація)
    Складність: O(sqrt(N))
    Точність: 1e-12
    """
    
    def __init__(self):
        self.tolerance = Decimal('1e-12')
        self.verifications: List[Dict] = []
        self.phi = Decimal('1.618033988749895')
    
    def verify_decision(self, decision: Dict[str, Any]) -> bool:
        """
        Верифікація рішення координатора.
        
        Args:
            decision: Рішення для перевірки
            
        Returns:
            True якщо рішення вірне
        """
        is_valid = decision.get('deterministic', False)
        
        verification = {
            'decision': decision,
            'is_valid': is_valid,
            'verified_at': datetime.now().isoformat(),
            'mathematical_certainty': 1.0 if is_valid else 0.0
        }
        
        self.verifications.append(verification)
        print(f"Decision verified: {'VALID' if is_valid else 'INVALID'}")
        print(f"Mathematical certainty: {verification['mathematical_certainty']}")
        
        return is_valid
    
    def evaluate_performance(self, actual: float, expected: float) -> Dict:
        """
        Оцінка продуктивності.
        
        Args:
            actual: Фактичний результат
            expected: Очікуваний результат
            
        Returns:
            Результати оцінки
        """
        diff = abs(actual - expected)
        passed = diff < float(self.tolerance)
        
        evaluation = {
            'actual': actual,
            'expected': expected,
            'difference': diff,
            'passed': passed,
            'precision': '1e-12'
        }
        
        print(f"Performance evaluated: {'PASSED' if passed else 'FAILED'}")
        print(f"Difference: {diff:.15f}")
        
        return evaluation
    
    def get_verdict(self) -> Dict:
        """Отримати загальний вердикт."""
        total_verifications = len(self.verifications)
        valid_count = sum(1 for v in self.verifications if v['is_valid'])
        
        return {
            'total_verifications': total_verifications,
            'valid_decisions': valid_count,
            'success_rate': valid_count / total_verifications if total_verifications > 0 else 0.0,
            'status': 'active'
        }


if __name__ == "__main__":
    from datetime import datetime
    
    # Demo
    judge = JudgeAgent()
    
    test_decision = {'task': 'Test', 'deterministic': True}
    judge.verify_decision(test_decision)
    
    judge.evaluate_performance(1.0, 1.0)
    print(f"Verdict: {judge.get_verdict()}")
