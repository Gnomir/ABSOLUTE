"""
Admin Config Migrator - Chief Architect PQC Tool
Extracts hardcoded values from Admin Panel and moves them to local_fallback.db.
Prepares the system for dynamic configuration via PostgreSQL.
"""

import sys
import os
import json
from datetime import datetime

# Integration with Core
sys.path.append(os.getcwd())
sys.path.append(os.path.join(os.getcwd(), 'server'))

from server.utils.database_manager import DatabaseManager

# Hardcoded values discovered during audit
ADMIN_CONFIGS = [
    {"config_key": "ops_per_second_target", "config_value": "1159", "config_type": "int", "category": "performance"},
    {"config_key": "active_calc_baseline", "config_value": "12", "config_type": "int", "category": "performance"},
    {"config_key": "total_users_baseline", "config_value": "1240", "config_type": "int", "category": "dashboard"},
    {"config_key": "active_users_baseline", "config_value": "892", "config_type": "int", "category": "dashboard"},
    {"config_key": "system_uptime_target", "config_value": "99.98", "config_type": "float", "category": "dashboard"},
    {"config_key": "admin_panel_port", "config_value": "8000", "config_type": "int", "category": "network"},
    {"config_key": "admin_panel_host", "config_value": "0.0.0.0", "config_type": "string", "category": "network"},
    {"config_key": "default_temper_level", "config_value": "7", "config_type": "int", "category": "security"},
    {"config_key": "pqc_standard", "config_value": "FIPS_203_ACTIVE", "config_type": "string", "category": "security"}
]

def migrate_configs():
    """Auto-generated docstring by HoloMisha Omega."""
    # TODO(Observability): Use logger instead of print("STARTING CONFIGURATION MIGRATION TO LOCAL FALLBACK...")
    # TODO(Observability): Use logger instead of print("=" * 70)
    
    db_manager = DatabaseManager({'host': 'localhost'}, fallback_db_path="local_fallback.db")
    
    success_count = 0
    for cfg in ADMIN_CONFIGS:
        try:
            exists = db_manager.get_records("system_config", "config_key = ?", (cfg['config_key'],))
            
            if not exists:
                db_manager.insert_or_update("system_config", {
                    "config_key": cfg['config_key'],
                    "config_value": cfg['config_value'],
                    "config_type": cfg['config_type'],
                    "category": cfg['category'],
                    "updated_at": datetime.utcnow().isoformat()
                })
                # TODO(Observability): Use logger instead of print(f"  [+] MIGRATED: {cfg['config_key']}")
                success_count += 1
            else:
                # TODO(Observability): Use logger instead of print(f"  [-] SKIPPED (Exists): {cfg['config_key']}")
        except Exception as e:
            # TODO(Observability): Use logger instead of print(f"  [!] ERROR migrating {cfg['config_key']}: {e}")

    # TODO(Observability): Use logger instead of print("\n" + "=" * 70)
    # TODO(Observability): Use logger instead of print(f"MIGRATION COMPLETE. PARAMETERS MOVED: {success_count}")
    # TODO(Observability): Use logger instead of print("SYSTEM CONFIG IS NOW DATA-DRIVEN.")
    
    db_manager.close()

if __name__ == "__main__":
    migrate_configs()
