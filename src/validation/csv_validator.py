"""
CSV validation module for schema validation
"""
import re
import pandas as pd
from typing import List, Dict, Any, Tuple
from config_manager import config_manager


class CSVValidator:
    """Validates CSV files against defined schemas"""
    
    SCHEMA_DEFINITIONS = {
        "schema_a": {
            "name": "Schema A - Sales Input",
            "columns": ["name", "email", "position", "group", "sales_amount"],
            "required": ["name", "email", "position", "group", "sales_amount"]
        },
        "schema_b": {
            "name": "Schema B - Full Payroll",
            "columns": ["name", "email", "position", "group", "sales_commission", "reimbursement", "ot"],
            "required": ["name", "email", "position", "group"]
        }
    }
    
    def __init__(self):
        self.validation_rules = config_manager.get_validation_rules()
        self.allowed_groups = self.validation_rules.get("allowed_groups", [1, 2, 3])
        self.email_regex = self.validation_rules.get("email_regex", "")
    
    def validate_file(self, df: pd.DataFrame, schema_type: str) -> Tuple[bool, List[Dict[str, Any]]]:
        """
        Validate a DataFrame against a schema
        Returns (is_valid, errors_list)
        """
        errors = []
        
        if schema_type not in self.SCHEMA_DEFINITIONS:
            errors.append({
                "type": "schema_error",
                "message": f"Unknown schema type: {schema_type}"
            })
            return False, errors
        
        schema = self.SCHEMA_DEFINITIONS[schema_type]
        
        # Validate columns
        column_errors = self._validate_columns(df, schema)
        errors.extend(column_errors)
        
        if column_errors:
            return False, errors
        
        # Validate rows
        row_errors = self._validate_rows(df, schema)
        errors.extend(row_errors)
        
        is_valid = len(errors) == 0
        return is_valid, errors
    
    def _validate_columns(self, df: pd.DataFrame, schema: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Validate that all required columns are present"""
        errors = []
        for col in schema["required"]:
            if col not in df.columns:
                errors.append({
                    "row": "header",
                    "column": col,
                    "error": f"Missing required column: {col}"
                })
        return errors
    
    def _validate_rows(self, df: pd.DataFrame, schema: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Validate each row of data"""
        errors = []
        
        for idx, row in df.iterrows():
            row_num = idx + 2  # CSV row numbers start at 2 (after header)
            
            # Validate email format
            if "email" in df.columns:
                email_error = self._validate_email(row.get("email", ""), row_num)
                if email_error:
                    errors.append(email_error)
            
            # Validate sales_amount format
            if "sales_amount" in df.columns:
                amount_error = self._validate_sales_amount(row.get("sales_amount", ""), row_num)
                if amount_error:
                    errors.append(amount_error)
            
            # Validate group value
            if "group" in df.columns:
                group_error = self._validate_group(row.get("group"), row_num)
                if group_error:
                    errors.append(group_error)
        
        return errors
    
    def _validate_email(self, email: str, row_num: int) -> Dict[str, Any] or None:
        """Validate email format"""
        if not re.match(self.email_regex, str(email)):
            return {
                "row": row_num,
                "column": "email",
                "error": "Invalid email format"
            }
        return None
    
    def _validate_sales_amount(self, amount: str, row_num: int) -> Dict[str, Any] or None:
        """Validate sales amount is numeric"""
        try:
            # Remove spaces and try to convert to float
            cleaned = str(amount).strip().replace(",", "")
            float(cleaned)
            return None
        except (ValueError, AttributeError):
            return {
                "row": row_num,
                "column": "sales_amount",
                "error": "Contains text (numbers only)"
            }
    
    def _validate_group(self, group: Any, row_num: int) -> Dict[str, Any] or None:
        """Validate group value is in allowed list"""
        try:
            group_val = int(group)
            if group_val not in self.allowed_groups:
                return {
                    "row": row_num,
                    "column": "group",
                    "error": f"Value '{group}' is invalid (allow {self.allowed_groups})"
                }
        except (ValueError, TypeError):
            return {
                "row": row_num,
                "column": "group",
                "error": f"Value '{group}' is invalid (allow {self.allowed_groups})"
            }
        return None
    
    def get_schema_info(self, schema_type: str) -> Dict[str, Any]:
        """Get information about a schema"""
        if schema_type in self.SCHEMA_DEFINITIONS:
            return self.SCHEMA_DEFINITIONS[schema_type]
        return {}


# Initialize global validator
csv_validator = CSVValidator()
