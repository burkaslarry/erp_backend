"""
Payroll calculation engine
Handles commission and tax calculations using configurable tiers
"""
import pandas as pd
from typing import List, Dict, Any
from config_manager import config_manager


class PayrollCalculationEngine:
    """Calculates commissions and taxes based on configurable tiers"""
    
    def __init__(self):
        self.commission_tiers = config_manager.get_commission_tiers()
        self.tax_tiers = config_manager.get_tax_tiers()
    
    def calculate_commission(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        """
        Calculate sales commissions based on configured tiers
        Returns list of rows with calculated_commission field added
        """
        results = []
        
        for _, row in df.iterrows():
            try:
                sales_amount = float(row.get('sales_amount', 0))
                commission = self._calculate_tier_amount(sales_amount, self.commission_tiers)
                
                result_row = dict(row)
                result_row['calculated_commission'] = round(commission, 2)
                results.append(result_row)
            except (ValueError, TypeError) as e:
                raise ValueError(f"Error calculating commission for row: {str(e)}")
        
        return results
    
    def calculate_tax(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        """
        Calculate salary tax based on configured tiers
        Returns list of rows with calculated_tax field added
        """
        results = []
        
        for _, row in df.iterrows():
            try:
                sales_amount = float(row.get('sales_amount', 0))
                tax = self._calculate_tier_amount(sales_amount, self.tax_tiers)
                
                result_row = dict(row)
                result_row['calculated_tax'] = round(tax, 2)
                results.append(result_row)
            except (ValueError, TypeError) as e:
                raise ValueError(f"Error calculating tax for row: {str(e)}")
        
        return results
    
    def _calculate_tier_amount(self, amount: float, tiers: Dict[str, Any]) -> float:
        """
        Calculate amount based on tier configuration
        Tiers format:
        {
            "tier_1_threshold": 10000,
            "tier_1_rate": 0.15,
            "tier_2_threshold": 20000,
            "tier_2_rate": 0.20,
            ...
        }
        """
        # Sort tiers by threshold
        tier_entries = []
        for key in sorted(tiers.keys()):
            if key.endswith("_threshold"):
                tier_num = key.split("_")[1]
                rate_key = f"tier_{tier_num}_rate"
                if rate_key in tiers:
                    tier_entries.append((tiers[key], tiers[rate_key]))
        
        # Find applicable tier
        applicable_rate = 0.0
        for threshold, rate in tier_entries:
            if amount >= threshold:
                applicable_rate = rate
            else:
                break
        
        return amount * applicable_rate
    
    def validate_dataframe(self, df: pd.DataFrame, schema_type: str) -> bool:
        """Check if DataFrame has expected columns for calculation"""
        if schema_type == "schema_a":
            return "sales_amount" in df.columns
        elif schema_type == "schema_b":
            return "sales_amount" in df.columns
        return False
    
    def get_current_tiers(self) -> Dict[str, Any]:
        """Get current tier configurations"""
        return {
            "commission_tiers": self.commission_tiers,
            "tax_tiers": self.tax_tiers
        }


# Initialize global calculation engine
calculation_engine = PayrollCalculationEngine()
