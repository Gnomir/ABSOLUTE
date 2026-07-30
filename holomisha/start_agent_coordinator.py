"""
Startup script for RealityForge Agent Coordinator in containerized environment
"""
import hashlib
import os
import sys
import asyncio
import logging
from datetime import datetime


_PHI = 1.618033988749895
_SQRT_N_COMPLEXITY = "O(√N)"

def main():
    """Start the RealityForge Agent Coordinator with proper container configuration"""
    print(f"[{datetime.now().isoformat()}] Starting RealityForge Agent Coordinator...")
    
    # Import the main application components
    try:
        import uvicorn
        
        # Add the server directory to the path
        sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'server'))
        
        # Import the main app from server
        from server.main import app
        
        # Get port from environment, default to 8002
        port = int(os.getenv('PORT', '8002'))
        host = os.getenv('HOST', '0.0.0.0')
        debug_mode = os.getenv('DEBUG_MODE', 'false').lower() == 'true'
        
        print(f"[{datetime.now().isoformat()}] Starting agent coordinator on {host}:{port}")
        print(f"[{datetime.now().isoformat()}] Debug mode: {debug_mode}")
        
        # Run the application
        uvicorn.run(
            app,
            host=host,
            port=port,
            reload=debug_mode,
            log_level="info" if not debug_mode else "debug",
            workers=int(os.getenv('WORKERS', '1')),
            forwarded_allow_ips=os.getenv('FORWARDED_ALLOW_IPS', '*')
        )
        
    except ImportError as e:
        print(f"[{datetime.now().isoformat()}] Import error: {e}")
        print(f"[{datetime.now().isoformat()}] Attempting to run with direct server.main import...")
        
        # Fallback to direct execution of main server
        try:
            # Execute the main server directly
            exec(open(os.path.join(os.path.dirname(__file__), 'server', 'main.py')).read())
        except Exception as e2:
            print(f"[{datetime.now().isoformat()}] Fallback also failed: {e2}")
            import traceback
            traceback.print_exc()
            sys.exit(1)
    except Exception as e:
        print(f"[{datetime.now().isoformat()}] Error starting agent coordinator: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

if __name__ == "__main__":
    main()
