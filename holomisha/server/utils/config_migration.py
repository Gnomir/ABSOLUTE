import hashlib
import logging
from linear_math_lib.certainty_wrapper import mathematical_certainty
from linear_math_lib.certainty_wrapper import mathematical_certainty
from linear_math_lib.certainty_wrapper import mathematical_certainty
"""
Database Migration Script for Configuration Parameters

This script populates the system_config table with default configuration values
that were previously hardcoded in the application.
"""

import os
import json
from typing import Any, Dict
from datetime import datetime

# Import the default configuration from the config module
from ..config import DEFAULT_CONFIG


_PHI = 1.618033988749895
_SQRT_N_COMPLEXITY = "O(√N)"


def get_default_config_with_types() -> Dict[str, Dict[str, Any]]:
    """
    Returns the default configuration with proper types and metadata for database insertion.
    """
    config_with_types = {}
    
    for key, value in DEFAULT_CONFIG.items():
        # Determine the appropriate type for the database
        if isinstance(value, bool):
            config_with_types[key] = {
                "value": str(value).lower(),  # Store booleans as lowercase strings
                "type": "boolean",
                "description": f"Configuration parameter: {key}",
                "category": _get_category(key)
            }
        elif isinstance(value, int):
            config_with_types[key] = {
                "value": str(value),
                "type": "integer",
                "description": f"Configuration parameter: {key}",
                "category": _get_category(key)
            }
        elif isinstance(value, float):
            config_with_types[key] = {
                "value": str(value),
                "type": "float",
                "description": f"Configuration parameter: {key}",
                "category": _get_category(key)
            }
        elif isinstance(value, dict):
            config_with_types[key] = {
                "value": json.dumps(value),
                "type": "json",
                "description": f"Configuration parameter: {key}",
                "category": _get_category(key)
            }
        else:
            config_with_types[key] = {
                "value": str(value),
                "type": "string",
                "description": f"Configuration parameter: {key}",
                "category": _get_category(key)
            }
    
    return config_with_types


def _get_category(key: str) -> str:
    """
    Determine the category for a configuration key based on its name.
    """
    key_lower = key.lower()
    
    if any(cat in key_lower for cat in ['env', 'environment']):
        return 'environment'
    elif any(cat in key_lower for cat in ['dual', 'core', 'rust', 'python']):
        return 'dual_core'
    elif any(cat in key_lower for cat in ['linear', 'quantum', 'math', 'complexity', 'certainty']):
        return 'linear_mathematics'
    elif any(cat in key_lower for cat in ['perf', 'operation', 'latency']):
        return 'performance'
    elif any(cat in key_lower for cat in ['security', 'temper', 'pqc', 'zero', 'memory', 'logical', 'loop']):
        return 'security'
    elif any(cat in key_lower for cat in ['quantum', 'cubit']):
        return 'quantum'
    elif any(cat in key_lower for cat in ['api', 'request', 'timeout']):
        return 'api'
    elif any(cat in key_lower for cat in ['database', 'db', 'pool', 'fallback', 'monitor', 'sync']):
        return 'database'
    elif any(cat in key_lower for cat in ['log', 'level']):
        return 'logging'
    elif any(cat in key_lower for cat in ['constant', 'golden', 'pi', 'euler']):
        return 'mathematical_constants'
    else:
        return 'general'


def generate_insert_sql() -> str:
    """
    Generate SQL INSERT statements to populate the system_config table with default values.
    """
    config_data = get_default_config_with_types()
    
    sql_statements = []
    sql_statements.append("-- Configuration Migration Script")
    sql_statements.append("-- Generated on: " + datetime.utcnow().isoformat())
    sql_statements.append("")
    
    for key, data in config_data.items():
        # Escape single quotes in values
        escaped_value = data["value"].replace("'", "''")
        
        sql = f"""INSERT INTO system_config (config_key, config_value, config_type, description, category, is_sensitive, is_dynamic) 
VALUES ('{key}', '{escaped_value}', '{data["type"]}', '{data["description"]}', '{data["category"]}', FALSE, TRUE)
ON CONFLICT (config_key) DO NOTHING;"""
        sql_statements.append(sql)
        sql_statements.append("")
    
    return "\n".join(sql_statements)


def generate_python_migration_script() -> str:
    """
    Generate a Python script that can be used to programmatically migrate the configuration.
    """
    config_data = get_default_config_with_types()
    
    script_lines = []
    script_lines.append("# Auto-generated configuration migration script")
    script_lines.append("import json")
    script_lines.append("from datetime import datetime")
    script_lines.append("")
    script_lines.append("def migrate_configuration(db_manager):")
    script_lines.append('    """Migrate configuration parameters to the database."""')
    script_lines.append("    \n    # Configuration data to migrate")
    script_lines.append("    config_data = {")
    
    for key, data in config_data.items():
        escaped_value = data["value"].replace('"', '\\"')
        script_lines.append(f'        "{key}": {{')
        script_lines.append(f'            "value": "{escaped_value}",')
        script_lines.append(f'            "type": "{data["type"]}",')
        script_lines.append(f'            "description": "{data["description"]}",')
        script_lines.append(f'            "category": "{data["category"]}"')
        script_lines.append("        },")
    
    script_lines.append("    }\n")
    script_lines.append("    # Insert or update each configuration parameter")
    script_lines.append("    for key, data in config_data.items():")
    script_lines.append("        # Check if the config key already exists")
    script_lines.append("        existing_config = db_manager.get_records(")
    script_lines.append('            "system_config", ')
    script_lines.append('            "config_key = ?", ')
    script_lines.append('            (key,) ')
    script_lines.append("        )")
    script_lines.append("        \n        if existing_config:")
    script_lines.append("            # Update existing configuration")
    script_lines.append("            db_manager.insert_or_update(")
    script_lines.append("                'system_config',")
    script_lines.append("                {")
    script_lines.append("                    'config_value': data['value'],")
    script_lines.append("                    'config_type': data['type'],")
    script_lines.append("                    'description': data['description'],")
    script_lines.append("                    'category': data['category'],")
    script_lines.append("                    'is_dynamic': True,")
    script_lines.append("                    'updated_at': datetime.utcnow().isoformat()")
    script_lines.append("                },")
    script_lines.append("                'config_key = ?',")
    script_lines.append("                (key,)")
    script_lines.append("            )")
    script_lines.append("        else:")
    script_lines.append("            # Insert new configuration")
    script_lines.append("            db_manager.insert_or_update(")
    script_lines.append("                'system_config',")
    script_lines.append("                {")
    script_lines.append("                    'config_key': key,")
    script_lines.append("                    'config_value': data['value'],")
    script_lines.append("                    'config_type': data['type'],")
    script_lines.append("                    'description': data['description'],")
    script_lines.append("                    'category': data['category'],")
    script_lines.append("                    'is_sensitive': False,")
    script_lines.append("                    'is_dynamic': True")
    script_lines.append("                }")
    script_lines.append("            )")
    script_lines.append("    \n    print(f'Migrated {len(config_data)} configuration parameters')")
    script_lines.append("")
    
    return "\n".join(script_lines)


if __name__ == "__main__":
    # Generate and print the SQL migration script
    print("=== SQL Migration Script ===")
    print(generate_insert_sql())
    print("\n" + "="*50 + "\n")
    
    # Generate and print the Python migration script
    print("=== Python Migration Script ===")
    print(generate_python_migration_script())
