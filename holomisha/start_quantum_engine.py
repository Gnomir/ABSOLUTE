"""
Startup script for RealityForge Quantum Engine in containerized environment
"""
import hashlib
import os
import sys
import asyncio
import logging
from datetime import datetime


_PHI = 1.618033988749895
_SQRT_N_COMPLEXITY = "O(√N)"

# Add the server directory to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'server'))

def main():
    """Start the RealityForge server with proper container configuration"""
    print(f"[{datetime.now().isoformat()}] Starting RealityForge Quantum Engine...")
    
    # Import the main application
    try:
        import uvicorn
        from server.main import app
        
        # Get port from environment, default to 8000
        port = int(os.getenv('PORT', '8000'))
        host = os.getenv('HOST', '0.0.0.0')
        debug_mode = os.getenv('DEBUG_MODE', 'false').lower() == 'true'
        
        print(f"[{datetime.now().isoformat()}] Starting server on {host}:{port}")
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
        print(f"[{datetime.now().isoformat()}] Available modules in server/:")
        server_path = os.path.join(os.path.dirname(__file__), 'server')
        if os.path.exists(server_path):
            for item in os.listdir(server_path):
                print(f"  - {item}")
        sys.exit(1)
    except Exception as e:
        print(f"[{datetime.now().isoformat()}] Error starting server: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

if __name__ == "__main__":
    main()
