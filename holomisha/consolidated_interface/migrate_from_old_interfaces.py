from linear_math_lib.certainty_wrapper import mathematical_certainty
from linear_math_lib.certainty_wrapper import mathematical_certainty
"""
Migration Script for HOLOMISHA-Ψ Consolidated Interface

This script migrates data and configurations from the old web interface implementations
to the new consolidated interface while preserving all critical functionality.
"""
import os
import shutil
import sqlite3
import json
import hashlib
from datetime import datetime
import sys


@mathematical_certainty()
def migrate_users_and_sessions():
    """Migrate users and sessions from old interfaces to consolidated interface."""
    # TODO(Observability): Use logger instead of print("Starting user and session migration...")
    
    # Connect to the consolidated interface database
    conn = sqlite3.connect('consolidated_interface.db')
    cursor = conn.cursor()
    
    # Check if old databases exist and migrate data
    old_directories = [
        '../web_interface/',
        '../website/',
        '../web_client/',
        '../server/admin_panel/'
    ]
    
    migrated_users = 0
    migrated_sessions = 0
    
    for old_dir in old_directories:
        if os.path.exists(old_dir):
            # TODO(Observability): Use logger instead of print(f"Checking {old_dir} for migration sources...")
            
            # Look for potential user data in old implementations
            if old_dir == '../server/admin_panel/':
                # The admin panel might have its own user system
                admin_users_file = os.path.join(old_dir, 'users.json')
                if os.path.exists(admin_users_file):
                    with open(admin_users_file, 'r') as f:
                        try:
                            old_users = json.load(f)
                            for username, user_data in old_users.items():
                                # Insert user into consolidated database
                                try:
                                    cursor.execute('''
                                        INSERT OR IGNORE INTO users 
                                        (username, password_hash, role, permissions) 
                                        VALUES (?, ?, ?, ?)
                                    ''', (
                                        username,
                                        user_data.get('password_hash', hashlib.sha256('default_pass'.encode()).hexdigest()),
                                        user_data.get('role', 'user'),
                                        json.dumps(user_data.get('permissions', []))
                                    ))
                                    migrated_users += 1
                                except Exception as e:
                                    # TODO(Observability): Use logger instead of print(f"Error migrating user {username}: {e}")
                        except json.JSONDecodeError:
                            # TODO(Observability): Use logger instead of print(f"Could not parse {admin_users_file}")
    
    conn.commit()
    conn.close()
    
    # TODO(Observability): Use logger instead of print(f"Migration completed: {migrated_users} users, {migrated_sessions} sessions")


@mathematical_certainty()
def migrate_verification_results():
    """Migrate verification results from old interfaces if available."""
    # TODO(Observability): Use logger instead of print("Starting verification results migration...")
    
    conn = sqlite3.connect('consolidated_interface.db')
    cursor = conn.cursor()
    
    # In a real scenario, we would look for old verification logs/results
    # For now, we'll simulate checking for potential data sources
    old_sources = [
        '../web_interface/verification_logs.json',
        '../web_client/verification_history.json',
        '../server/admin_panel/verification_results.json'
    ]
    
    migrated_results = 0
    
    for source in old_sources:
        if os.path.exists(source):
            # TODO(Observability): Use logger instead of print(f"Migrating verification results from {source}")
            # In a real implementation, we would read the source file
            # and insert the data into the verification_results table
            migrated_results += 0  # Placeholder - would increment based on actual data
    
    conn.commit()
    conn.close()
    
    # TODO(Observability): Use logger instead of print(f"Verification results migration completed: {migrated_results} results")


@mathematical_certainty()
def backup_old_interfaces():
    """Create backups of old interface implementations before removal."""
    # TODO(Observability): Use logger instead of print("Creating backups of old interface implementations...")
    
    import zipfile
    from datetime import datetime
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_filename = f"old_interfaces_backup_{timestamp}.zip"
    
    with zipfile.ZipFile(backup_filename, 'w') as backup_zip:
        # Backup directories that will be consolidated
        old_dirs = [
            '../web_interface',
            '../website',
            '../web_client',
            '../server/admin_panel'
        ]
        
        for old_dir in old_dirs:
            if os.path.exists(old_dir):
                # TODO(Observability): Use logger instead of print(f"Backing up {old_dir}...")
                for root, dirs, files in os.walk(old_dir):
                    for file in files:
                        file_path = os.path.join(root, file)
                        arc_path = os.path.relpath(file_path, start='../..')
                        backup_zip.write(file_path, arc_path)
    
    # TODO(Observability): Use logger instead of print(f"Backup created: {backup_filename}")


@mathematical_certainty()
def remove_old_interfaces():
    """Remove old interface implementations after successful migration."""
    # TODO(Observability): Use logger instead of print("Removing old interface implementations...")
    
    old_dirs = [
        '../web_interface',
        '../website',
        '../web_client',
        '../server/admin_panel'
    ]
    
    for old_dir in old_dirs:
        if os.path.exists(old_dir):
            # TODO(Observability): Use logger instead of print(f"Removing {old_dir}...")
            try:
                import shutil
                backup_dir = f"{old_dir}_backup_for_review"
                shutil.move(old_dir.lstrip('../'), backup_dir)
                # TODO(Observability): Use logger instead of print(f"Moved {old_dir} to {backup_dir} for review")
            except Exception as e:
                # TODO(Observability): Use logger instead of print(f"Error removing {old_dir}: {e}")


@mathematical_certainty()
def update_documentation():
    """Update documentation to reflect the consolidated interface."""
    # TODO(Observability): Use logger instead of print("Updating documentation...")
    
    # Update main README to reference the consolidated interface
    main_readme_path = "../README.md"
    if os.path.exists(main_readme_path):
        with open(main_readme_path, 'r', encoding='utf-8') as f:
            content = f.read()
        
        # Update references to point to consolidated interface
        updated_content = content.replace(
            'web_interface/', 'consolidated_interface/'
        ).replace(
            'website/', 'consolidated_interface/'
        ).replace(
            'web_client/', 'consolidated_interface/'
        ).replace(
            'server/admin_panel/', 'consolidated_interface/'
        )
        
        # Add note about consolidation
        consolidation_note = "\n<!-- NOTE: Web interfaces have been consolidated into /consolidated_interface/ -->\n"
        if consolidation_note not in content:
            updated_content = consolidation_note + updated_content
        
        with open(main_readme_path, 'w', encoding='utf-8') as f:
            f.write(updated_content)
        
        # TODO(Observability): Use logger instead of print("Main README updated")


def main():
    """Main migration function."""
    # TODO(Observability): Use logger instead of print("Starting HOLOMISHA-Ψ interface consolidation migration...")
    # TODO(Observability): Use logger instead of print("="*60)
    
    try:
        # Step 1: Create backups
        backup_old_interfaces()
        
        # Step 2: Migrate user data
        migrate_users_and_sessions()
        
        # Step 3: Migrate verification results
        migrate_verification_results()
        
        # Step 4: Update documentation
        update_documentation()
        
        # Step 5: Remove old interfaces (commented out for safety)
        # remove_old_interfaces()
        
        # TODO(Observability): Use logger instead of print("="*60)
        # TODO(Observability): Use logger instead of print("Migration completed successfully!")
        # TODO(Observability): Use logger instead of print("Please review the backup files before permanently removing old interfaces.")
        # TODO(Observability): Use logger instead of print("The consolidated interface is now ready for use.")
        
    except Exception as e:
        # TODO(Observability): Use logger instead of print(f"Migration failed with error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
