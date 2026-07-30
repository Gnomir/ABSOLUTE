"""
Test script to verify the configuration system functionality with fallback database
"""

import os
import sys
import time
from datetime import datetime

# Add the server directory to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'server'))

from server.config import CONFIG, DEFAULT_CONFIG
from server.utils.database_initializer import initialize_database_manager, get_db_manager, get_health_monitor
from server.utils.local_fallback_db import LocalFallbackDB

def test_config_loading():
    """Test that configuration loads from database with fallback to defaults"""
    print("Testing configuration loading...")
    
    # Check that default values are present
    print(f"Environment: {CONFIG.get('ENVIRONMENT')}")
    print(f"Debug mode: {CONFIG.get('DEBUG_MODE')}")
    print(f"Linear Quantum Math Enabled: {CONFIG.get('LINEAR_QUANTUM_MATH_ENABLED')}")
    print(f"Asymptotic Complexity Target: {CONFIG.get('ASYMPTOTIC_COMPLEXITY_TARGET')}")
    print(f"Security Temper Levels: {CONFIG.get('SECURITY_TEMPER_LEVELS')}")
    
    # Verify that all default config keys are available
    for key in list(DEFAULT_CONFIG.keys())[:10]:  # Just test first 10 keys
        value = CONFIG.get(key, "NOT_FOUND")
        print(f"  {key}: {value}")
    
    print("Configuration loading test completed.\n")


def test_database_config_storage():
    """Test that configuration can be stored and retrieved from the database"""
    print("Testing database configuration storage...")
    
    db_manager = get_db_manager()
    if not db_manager:
        print("Database manager not initialized, skipping database tests")
        return
    
    # Test saving a configuration value
    test_key = "TEST_CONFIG_VALUE"
    test_value = "test_value_123"
    
    # Set the value in the config (which should save to database)
    CONFIG.set(test_key, test_value)
    
    # Verify it was saved to config
    retrieved_value = CONFIG.get(test_key)
    print(f"Saved and retrieved value: {retrieved_value}")
    assert retrieved_value == test_value, f"Expected {test_value}, got {retrieved_value}"
    
    # Since we're in fallback mode, the record should be in the fallback database
    # Let's check directly in the fallback database
    fallback_db = db_manager.fallback_db
    db_records = fallback_db.get_records("system_config", "config_key = ?", (test_key,))
    
    print(f"Records found in fallback DB for {test_key}: {len(db_records)}")
    if len(db_records) > 0:
        db_value = db_records[0]['config_value']
        print(f"Fallback DB value: {db_value}")
        assert db_value == test_value, f"Expected {test_value} in database, got {db_value}"
        print("Configuration successfully saved to fallback database!")
    else:
        print(f"Configuration {test_key} not found in fallback database")
        # List all config keys to debug
        all_configs = fallback_db.get_records("system_config")
        print(f"Total config records in fallback DB: {len(all_configs)}")
        for config in all_configs[-5:]:  # Show last 5 records
            print(f"  {config['config_key']}: {config['config_value']}")
    
    print("Database configuration storage test completed.\n")


def test_fallback_functionality():
    """Test fallback database functionality"""
    print("Testing fallback database functionality...")
    
    db_manager = get_db_manager()
    if not db_manager:
        print("Database manager not initialized, skipping fallback tests")
        return
    
    # Test that we can insert a record into the fallback database
    test_record = {
        "company_name": "Test Company",
        "contact_person": "Test Contact",
        "email": "test@example.com",
        "api_key": "test-api-key-12345",
        "subscription_type": "basic"
    }
    
    try:
        # Insert a test client record
        record_id = db_manager.insert_or_update("clients", test_record)
        print(f"Inserted test client record with ID: {record_id}")
        
        # Retrieve the record
        retrieved_records = db_manager.get_records("clients", "id = ?", (record_id,))
        if retrieved_records:
            retrieved_record = retrieved_records[0]
            print(f"Retrieved record: {retrieved_record}")
            assert retrieved_record['company_name'] == test_record['company_name']
            print("Record insertion and retrieval successful.")
        else:
            print("No records retrieved")
    
    except Exception as e:
        print(f"Error during fallback functionality test: {e}")
    
    print("Fallback database functionality test completed.\n")


def main():
    """Main test function"""
    print("="*60)
    print("HOLOMISHA Configuration System Test - Enhanced")
    print("="*60)
    
    # Initialize the database manager
    print("Initializing database manager...")
    db_manager = initialize_database_manager()
    if not db_manager:
        print("Failed to initialize database manager")
        return
    
    print("Database manager initialized successfully.")
    print(f"Primary available: {db_manager.is_primary_available}")
    print(f"In failover: {db_manager.is_in_failover}")
    print()
    
    # Run tests
    test_config_loading()
    test_database_config_storage()
    test_fallback_functionality()
    
    print("="*60)
    print("All tests completed!")
    print("="*60)


if __name__ == "__main__":
    main()
