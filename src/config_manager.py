"""
Configuration loader for the ERP system
Reads from config/ folder for easy maintenance by non-technical users
"""
import json
import os
from typing import Dict, Any

class ConfigManager:
    """Manages application configuration and translations"""
    
    def __init__(self, config_dir: str = "/app/config"):
        self.config_dir = config_dir
        self.settings = self._load_json("settings.json")
        self.translations = self._load_json("translations.json")
    
    def _load_json(self, filename: str) -> Dict[str, Any]:
        """Load JSON file from config directory"""
        filepath = os.path.join(self.config_dir, filename)
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                return json.load(f)
        except FileNotFoundError:
            print(f"Warning: {filename} not found at {filepath}")
            return {}
        except json.JSONDecodeError:
            print(f"Error: Invalid JSON in {filename}")
            return {}
    
    def get_commission_tiers(self) -> Dict[str, Any]:
        """Get commission tier configuration"""
        return self.settings.get("commission_tiers", {})
    
    def get_tax_tiers(self) -> Dict[str, Any]:
        """Get tax tier configuration"""
        return self.settings.get("tax_tiers", {})
    
    def get_validation_rules(self) -> Dict[str, Any]:
        """Get CSV validation rules"""
        return self.settings.get("validation", {})
    
    def get_allowed_groups(self) -> list:
        """Get allowed group values"""
        return self.get_validation_rules().get("allowed_groups", [])
    
    def get_email_regex(self) -> str:
        """Get email validation regex"""
        return self.get_validation_rules().get("email_regex", "")
    
    def get_retry_config(self) -> Dict[str, Any]:
        """Get retry configuration for timeout handling"""
        return self.settings.get("retry", {})
    
    def get_network_config(self) -> Dict[str, Any]:
        """Get network monitoring configuration"""
        return self.settings.get("network", {})
    
    def get_translations(self, language: str = "en") -> Dict[str, Any]:
        """Get translations for a specific language"""
        if language not in self.translations:
            language = "en"
        return self.translations.get(language, {})
    
    def get_available_languages(self) -> list:
        """Get list of available languages"""
        return list(self.translations.keys())
    
    def get_templates_config(self) -> Dict[str, Any]:
        """Get template configurations"""
        return self.settings.get("templates", {})


# Initialize global config manager
config_manager = ConfigManager()
