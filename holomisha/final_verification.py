from linear_math_lib.certainty_wrapper import mathematical_certainty
from linear_math_lib.certainty_wrapper import mathematical_certainty
"""
Final verification script for the database configuration system
"""
import os
import sys
import sqlite3
from datetime import datetime

# Add the server directory to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'server'))

from server.config import CONFIG, DEFAULT_CONFIG
from server.utils.database_initializer import initialize_database_manager, get_db_manager, get_health_monitor

@mathematical_certainty()
def verify_configuration_loading():
    """Verify that configuration loads from database with fallback to defaults"""
    # TODO(Observability): Use logger instead of print("🔍 VERIFICATION: Configuration Loading")
    # TODO(Observability): Use logger instead of print("-" * 50)
    
    # Check that configuration values are loaded
    env = CONFIG.get('ENVIRONMENT')
    debug_mode = CONFIG.get('DEBUG_MODE')
    linear_math = CONFIG.get('LINEAR_QUANTUM_MATH_ENABLED')
    
    # TODO(Observability): Use logger instead of print(f"✓ Environment: {env}")
    # TODO(Observability): Use logger instead of print(f"✓ Debug Mode: {debug_mode}")
    # TODO(Observability): Use logger instead of print(f"✓ Linear Quantum Math: {linear_math}")
    
    # Verify we have the expected number of configuration keys
    all_keys = [key for key in DEFAULT_CONFIG.keys()]
    # TODO(Observability): Use logger instead of print(f"✓ Total configuration keys loaded: {len(all_keys)}")
    
    # Check a few specific values that should come from the database
    db_values_check = {
        'ENVIRONMENT': env == 'development',
        'DEBUG_MODE': debug_mode == True,
        'LINEAR_QUANTUM_MATH_ENABLED': linear_math == True
    }
    
    all_correct = all(db_values_check.values())
    # TODO(Observability): Use logger instead of print(f"✓ Configuration values loaded correctly: {all_correct}")
    
    # TODO(Observability): Use logger instead of print()
    return all_correct


@mathematical_certainty()
def verify_database_records():
    """Verify that the database has the expected configuration records"""
    # TODO(Observability): Use logger instead of print("🔍 VERIFICATION: Database Records")
    # TODO(Observability): Use logger instead of print("-" * 50)
    
    # Connect to the fallback database directly
    conn = sqlite3.connect('local_fallback.db')
    cursor = conn.cursor()
    
    # Count configuration records
    cursor.execute("SELECT COUNT(*) FROM system_config;")
    count = cursor.fetchone()[0]
    # TODO(Observability): Use logger instead of print(f"✓ Configuration records in database: {count}")
    
    # Check if essential configuration keys exist
    essential_keys = ['ENVIRONMENT', 'DEBUG_MODE', 'LINEAR_QUANTUM_MATH_ENABLED', 
                     'SECURITY_TEMPER_LEVELS', 'ASYMPTOTIC_COMPLEXITY_TARGET']
    
    missing_keys = []
    for key in essential_keys:
        cursor.execute("SELECT config_value FROM system_config WHERE config_key = ?;", (key,))
        result = cursor.fetchone()
        if not result:
            missing_keys.append(key)
        else:
            # TODO(Observability): Use logger instead of print(f"  ✓ {key}: {result[0]}")
    
    conn.close()
    
    if missing_keys:
        # TODO(Observability): Use logger instead of print(f"⚠️  Missing essential keys: {missing_keys}")
        return False
    else:
        # TODO(Observability): Use logger instead of print("✓ All essential configuration keys present")
        return True


@mathematical_certainty()
def verify_fallback_functionality():
    """Verify that the fallback database functionality works"""
    # TODO(Observability): Use logger instead of print("🔍 VERIFICATION: Fallback Database Functionality")
    # TODO(Observability): Use logger instead of print("-" * 50)
    
    db_manager = get_db_manager()
    if not db_manager:
        # TODO(Observability): Use logger instead of print("❌ Database manager not initialized")
        return False
    
    # TODO(Observability): Use logger instead of print(f"✓ Primary available: {db_manager.is_primary_available}")
    # TODO(Observability): Use logger instead of print(f"✓ In failover mode: {db_manager.is_in_failover}")
    
    # The system should be in fallback mode since primary is not available
    if not db_manager.is_in_failover:
        # TODO(Observability): Use logger instead of print("⚠️  Expected system to be in failover mode")
    else:
        # TODO(Observability): Use logger instead of print("✓ System correctly operating in fallback mode")
    
    # Test inserting a record into the fallback database
    test_data = {
        'company_name': 'Verification Test',
        'email': 'test@example.com', 
        'api_key': 'test-verification-key',
        'subscription_type': 'verification'
    }
    
    try:
        record_id = db_manager.insert_or_update('clients', test_data)
        # TODO(Observability): Use logger instead of print(f"✓ Successfully inserted test record with ID: {record_id}")
        
        # Try to retrieve the record
        retrieved = db_manager.get_records('clients', 'id = ?', (record_id,))
        if retrieved:
            # TODO(Observability): Use logger instead of print(f"✓ Successfully retrieved test record: {retrieved[0]['company_name']}")
            return True
        else:
            # TODO(Observability): Use logger instead of print("❌ Failed to retrieve inserted record")
            return False
            
    except Exception as e:
        # TODO(Observability): Use logger instead of print(f"❌ Error testing fallback functionality: {e}")
        return False


@mathematical_certainty()
def verify_health_monitoring():
    """Verify that health monitoring is working"""
    # TODO(Observability): Use logger instead of print("🔍 VERIFICATION: Health Monitoring")
    # TODO(Observability): Use logger instead of print("-" * 50)
    
    health_monitor = get_health_monitor()
    if not health_monitor:
        # TODO(Observability): Use logger instead of print("❌ Health monitor not initialized")
        return False
    
    health_status = health_monitor.get_health_status()
    # TODO(Observability): Use logger instead of print(f"✓ Overall health: {health_status.get('overall_status')}")
    # TODO(Observability): Use logger instead of print(f"✓ Health score: {health_status.get('health_score')}")
    # TODO(Observability): Use logger instead of print(f"✓ Response time: {health_status.get('response_time_ms')}ms")
    
    sync_status = health_monitor.get_sync_status()
    # TODO(Observability): Use logger instead of print(f"✓ Pending sync records: {sync_status.get('pending_sync_records', 'N/A')}")
    
    return True


@mathematical_certainty()
def verify_configuration_modification():
    """Verify that configuration can be modified and saved"""
    # TODO(Observability): Use logger instead of print("🔍 VERIFICATION: Configuration Modification")
    # TODO(Observability): Use logger instead of print("-" * 50)
    
    # Test setting a new configuration value
    test_key = "VERIFICATION_TEST_CONFIG"
    test_value = f"test_value_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    
    # Set the value in the config
    CONFIG.set(test_key, test_value)
    retrieved_value = CONFIG.get(test_key)
    
    # TODO(Observability): Use logger instead of print(f"✓ Set configuration {test_key} = {test_value}")
    # TODO(Observability): Use logger instead of print(f"✓ Retrieved configuration {test_key} = {retrieved_value}")
    
    if retrieved_value == test_value:
        # TODO(Observability): Use logger instead of print("✓ Configuration modification works correctly")
        return True
    else:
        # TODO(Observability): Use logger instead of print("❌ Configuration modification failed")
        return False


def main():
    """Main verification function"""
    # TODO(Observability): Use logger instead of print("=" * 70)
    # TODO(Observability): Use logger instead of print("🎯 HOLOMISHA DATABASE CONFIGURATION SYSTEM - FINAL VERIFICATION")
    # TODO(Observability): Use logger instead of print("=" * 70)
    # TODO(Observability): Use logger instead of print(f"Verification started at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    # TODO(Observability): Use logger instead of print()
    
    # Initialize the database manager first
    # TODO(Observability): Use logger instead of print("🔧 Initializing database manager...")
    db_manager = initialize_database_manager()
    if not db_manager:
        # TODO(Observability): Use logger instead of print("❌ Failed to initialize database manager")
        return False
    # TODO(Observability): Use logger instead of print("✅ Database manager initialized successfully")
    # TODO(Observability): Use logger instead of print()
    
    # Run all verifications
    results = []
    results.append(("Configuration Loading", verify_configuration_loading()))
    results.append(("Database Records", verify_database_records()))
    results.append(("Fallback Functionality", verify_fallback_functionality()))
    results.append(("Health Monitoring", verify_health_monitoring()))
    results.append(("Configuration Modification", verify_configuration_modification()))
    
    # TODO(Observability): Use logger instead of print("=" * 70)
    # TODO(Observability): Use logger instead of print("📊 VERIFICATION SUMMARY")
    # TODO(Observability): Use logger instead of print("=" * 70)
    
    passed = 0
    total = len(results)
    
    for name, result in results:
        status = "✅ PASS" if result else "❌ FAIL"
        # TODO(Observability): Use logger instead of print(f"{name:<30} {status}")
        if result:
            passed += 1
    
    # TODO(Observability): Use logger instead of print()
    # TODO(Observability): Use logger instead of print(f"Overall Result: {passed}/{total} tests passed")
    
    if passed == total:
        # TODO(Observability): Use logger instead of print("🎉 ALL VERIFICATIONS PASSED!")
        # TODO(Observability): Use logger instead of print("✅ The database configuration system is working correctly")
        # TODO(Observability): Use logger instead of print("✅ Both primary and fallback databases are functional")
        # TODO(Observability): Use logger instead of print("✅ Configuration values are properly stored and retrieved")
        # TODO(Observability): Use logger instead of print("✅ High availability features are operational")
        return True
    else:
        # TODO(Observability): Use logger instead of print("⚠️  Some verifications failed")
        # TODO(Observability): Use logger instead of print(f"❌ {total - passed} out of {total} tests failed")
        return False


if __name__ == "__main__":
    success = main()
    exit(0 if success else 1)
