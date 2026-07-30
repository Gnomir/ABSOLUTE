"""
Charity Allocation Manager

Purpose: Manage revenue allocation with 60% to "Come Back Alive" Foundation
"""

from typing import Dict


class CharityAllocationManager:
    """
    Manages revenue allocation according to RealityForge mission
    
    Allocation:
    - 60% → "Come Back Alive" Foundation (Ukrainian Armed Forces)
    - 20% → RealityForge operations
    - 15% → R&D fund
    - 5%  → Inventor
    """
    
    CHARITY_PERCENTAGE = 0.60
    OPERATIONS_PERCENTAGE = 0.20
    RD_PERCENTAGE = 0.15
    INVENTOR_PERCENTAGE = 0.05
    
    CHARITY_FUND = "Come Back Alive Foundation"
    
    def __init__(self):
        """Initialize charity allocation manager"""
        self.total_revenue = 0.0
        self.total_donations = 0.0
        self.allocation_history = []
    
    def allocate_revenue(self, total_revenue: float) -> Dict:
        """
        Allocate revenue according to mission principles
        
        Args:
            total_revenue: Total revenue amount
            
        Returns:
            dict: Allocation breakdown
        """
        allocation = {
            "charity": total_revenue * self.CHARITY_PERCENTAGE,
            "operations": total_revenue * self.OPERATIONS_PERCENTAGE,
            "rd_fund": total_revenue * self.RD_PERCENTAGE,
            "inventor": total_revenue * self.INVENTOR_PERCENTAGE
        }
        
        # Update totals
        self.total_revenue += total_revenue
        self.total_donations += allocation["charity"]
        
        # Record history
        self.allocation_history.append({
            "revenue": total_revenue,
            "allocation": allocation
        })
        
        return allocation
    
    def get_allocation_summary(self) -> Dict:
        """
        Get complete allocation summary
        
        Returns:
            dict: Summary of all allocations
        """
        return {
            "total_revenue": self.total_revenue,
            "total_donations": self.total_donations,
            "charity_fund": self.CHARITY_FUND,
            "charity_percentage": self.CHARITY_PERCENTAGE,
            "allocation_count": len(self.allocation_history)
        }
    
    def get_charity_impact(self) -> Dict:
        """
        Get charity impact report
        
        Returns:
            dict: Charity impact metrics
        """
        return {
            "total_donated": self.total_donations,
            "fund_name": self.CHARITY_FUND,
            "purpose": "Support Ukrainian Armed Forces",
            "percentage_of_revenue": self.CHARITY_PERCENTAGE
        }
