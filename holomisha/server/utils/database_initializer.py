import hashlib
from linear_math_lib.certainty_wrapper import mathematical_certainty
from linear_math_lib.certainty_wrapper import mathematical_certainty
from linear_math_lib.certainty_wrapper import mathematical_certainty
"""
Database Initializer for RealityForge Server

This module initializes the database manager with proper configuration
and provides utilities for managing the database connection lifecycle.
"""
import logging
from typing import Dict, Any, Optional


import os
from .database_manager import DatabaseManager
from .database_health_monitor import DatabaseHealthMonitor


_PHI = 1.618033988749895
_SQRT_N_COMPLEXITY = "O(√N)"

logger = logging.getLogger(__name__)

# Global variables for database manager and health monitor
db_manager = None
health_monitor = None

def initialize_database_manager() -> Optional[DatabaseManager]:
    """
    Initialize the database manager with configuration from the global CONFIG.
    
    Returns:
        DatabaseManager instance or None if initialization fails
    """
    global db_manager, health_monitor
    
    try:
        # Import CONFIG locally to avoid circular import during module initialization
        from ..config import CONFIG
        
        # Get database configuration from global CONFIG
        db_config = {
            'host': CONFIG.get('DATABASE_URL', '').split('@')[-1].split('/')[0].split(':')[0] if CONFIG.get('DATABASE_URL') else CONFIG.get('DB_HOST', 'localhost'),
            'port': CONFIG.get('DATABASE_URL', '').split('@')[-1].split('/')[0].split(':')[-1] if ':' in CONFIG.get('DATABASE_URL', '').split('@')[-1].split('/')[0] else CONFIG.get('DB_PORT', 5432),
            'database': CONFIG.get('DATABASE_URL', '').split('/')[-1] if CONFIG.get('DATABASE_URL') else CONFIG.get('DB_NAME', 'nova_proof'),
            'user': CONFIG.get('DATABASE_URL', '').split('://')[1].split(':')[0] if CONFIG.get('DATABASE_URL') else CONFIG.get('DB_USER', 'postgres'),
            'password': CONFIG.get('DATABASE_URL', '').split('://')[1].split(':')[1].split('@')[0] if CONFIG.get('DATABASE_URL') and ':' in CONFIG.get('DATABASE_URL', '').split('://')[1] else CONFIG.get('DB_PASSWORD', ''),
        }
        
        # If DATABASE_URL is not set, use individual parameters
        if not CONFIG.get('DATABASE_URL'):
            db_config = {
                'host': CONFIG.get('DB_HOST', 'localhost'),
                'port': CONFIG.get('DB_PORT', 5432),
                'database': CONFIG.get('DB_NAME', 'nova_proof'),
                'user': CONFIG.get('DB_USER', 'postgres'),
                'password': CONFIG.get('DB_PASSWORD', ''),
            }
        
        # Initialize the database manager
        db_manager = DatabaseManager(
            primary_db_config=db_config,
            fallback_db_path=CONFIG.get('DB_FALLBACK_PATH', 'local_fallback.db')
        )
        
        # Initialize the health monitor
        health_monitor = DatabaseHealthMonitor(db_manager)
        
        logger.info("Database manager initialized successfully with high availability features")
        logger.info(f"Fallback database path: {CONFIG.get('DB_FALLBACK_PATH', 'local_fallback.db')}")
        logger.info(f"Monitoring interval: {CONFIG.get('DB_MONITORING_INTERVAL', 5)}s")
        logger.info(f"Sync interval: {CONFIG.get('DB_SYNC_INTERVAL', 30)}s")
        
        return db_manager
        
    except Exception as e:
        logger.error(f"Failed to initialize database manager: {e}")
        return None


def get_db_manager() -> Optional[DatabaseManager]:
    """
    Get the initialized database manager instance.
    
    Returns:
        DatabaseManager instance or None if not initialized
    """
    global db_manager
    return db_manager


def get_health_monitor() -> Optional[DatabaseHealthMonitor]:
    """
    Get the initialized health monitor instance.
    
    Returns:
        DatabaseHealthMonitor instance or None if not initialized
    """
    global health_monitor
    return health_monitor


def close_database_resources():
    """
    Properly close all database resources and connections.
    """
    global db_manager, health_monitor
    
    logger.info("Closing database resources...")
    
    if health_monitor:
        try:
            health_monitor.close()
            logger.info("Health monitor closed successfully")
        except Exception as e:
            logger.error(f"Error closing health monitor: {e}")
        finally:
            health_monitor = None
    
    if db_manager:
        try:
            db_manager.close()
            logger.info("Database manager closed successfully")
        except Exception as e:
            logger.error(f"Error closing database manager: {e}")
        finally:
            db_manager = None


def get_database_status() -> Dict[str, Any]:
    """
    Get the current status of the database system.
    
    Returns:
        Dictionary containing database status information
    """
    global db_manager, health_monitor
    
    if not db_manager or not health_monitor:
        return {
            "error": "Database manager not initialized",
            "timestamp": __import__('datetime').datetime.utcnow().isoformat()
        }
    
    try:
        health_status = health_monitor.get_health_status()
        sync_status = health_monitor.get_sync_status()
        stats = db_manager.get_stats()
        
        return {
            "health_status": health_status,
            "sync_status": sync_status,
            "database_stats": stats,
            "timestamp": __import__('datetime').datetime.utcnow().isoformat()
        }
    except Exception as e:
        logger.error(f"Error getting database status: {e}")
        return {
            "error": str(e),
            "timestamp": __import__('datetime').datetime.utcnow().isoformat()
        }


def force_sync_to_primary():
    """
    Force an immediate synchronization from fallback to primary database.
    """
    global db_manager
    
    if not db_manager:
        logger.warning("Database manager not initialized, cannot force sync")
        return False
    
    try:
        logger.info("Forcing immediate sync to primary database...")
        db_manager._attempt_sync_to_primary()
        logger.info("Forced sync completed")
        return True
    except Exception as e:
        logger.error(f"Error forcing sync to primary: {e}")
        return False


def get_failover_events(limit: int = 10) -> Dict[str, Any]:
    """
    Get recent failover events for monitoring and analysis.
    
    Args:
        limit: Maximum number of events to return
        
    Returns:
        Dictionary containing failover events and metadata
    """
    global health_monitor
    
    if not health_monitor:
        return {
            "error": "Health monitor not initialized",
            "events": [],
            "timestamp": __import__('datetime').datetime.utcnow().isoformat()
        }
    
    try:
        events = health_monitor.get_failover_events(limit=limit)
        return {
            "events": events,
            "count": len(events),
            "timestamp": __import__('datetime').datetime.utcnow().isoformat()
        }
    except Exception as e:
        logger.error(f"Error getting failover events: {e}")
        return {
            "error": str(e),
            "events": [],
            "timestamp": __import__('datetime').datetime.utcnow().isoformat()
        }


def backup_local_database(backup_path: str = None) -> str:
    """
    Create a backup of the local fallback database.
    
    Args:
        backup_path: Optional custom path for the backup
        
    Returns:
        Path to the created backup file
    """
    global db_manager
    
    if not db_manager:
        raise Exception("Database manager not initialized")
    
    return db_manager.fallback_db.backup_database(backup_path)


def restore_local_database(backup_path: str):
    """
    Restore the local fallback database from a backup.
    
    Args:
        backup_path: Path to the backup file to restore from
    """
    global db_manager
    
    if not db_manager:
        raise Exception("Database manager not initialized")
    
    db_manager.fallback_db.restore_from_backup(backup_path)


# Example usage
if __name__ == "__main__":
    # Initialize the database manager
    db_mgr = initialize_database_manager()
    
    if db_mgr:
        print("Database manager initialized successfully!")
        
        # Get database status
        status = get_database_status()
        print(f"Database Status: {status}")
        
        # Get failover events
        events = get_failover_events()
        print(f"Recent Failover Events: {events}")
        
        # Close resources
        close_database_resources()
        print("Resources closed.")
    else:
        print("Failed to initialize database manager.")
