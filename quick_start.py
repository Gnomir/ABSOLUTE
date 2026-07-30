#!/usr/bin/env python3
"""
REALITYFORGE Ω-7 MAXIMA - QUICK START SCRIPT
Production deployment in 60 seconds
"""

import sys


def print_banner():
    print("=" * 70)
    print("  REALITYFORGE Ω-7 MAXIMA - A.B.S.O.L.U.T.E.")
    print("  Production Deployment Script")
    print("=" * 70)
    print()

def check_dependencies():
    """Check if all dependencies are installed"""
    print("📦 Checking dependencies...")
    
    try:
        import fastapi  # noqa: F401
        import uvicorn  # noqa: F401
        import pydantic  # noqa: F401
        print("[PASS] All dependencies installed")
        return True
    except ImportError as e:
        print(f"[FAIL] Missing dependency: {e}")
        print("Run: pip install -r requirements.txt")
        return False


def run_tests():
    """Run quick test suite"""
    print("\n🧪 Running quick tests...")
    
    try:
        from core.amplitude_engine import AmplitudeEngine
        
        engine = AmplitudeEngine(qubit_count=100)
        result = engine.run()
        
        if result > 0.99:
            print(f"[PASS] Core engine verified (result: {result:.6f})")
            return True
        else:
            print(f"[FAIL] Core engine failed (result: {result:.6f})")
            return False
    except Exception as e:
        print(f"[FAIL] Test failed: {e}")
        return False


def start_server():
    """Start production server"""
    print("\n🚀 Starting production server...")
    print()
    print("=" * 70)
    print("  Server starting on http://localhost:8001")
    print()
    print("  API Documentation: http://localhost:8001/docs")
    print("  Health Check:      http://localhost:8001/health")
    print("  Test Endpoint:     http://localhost:8001/api/optimize")
    print("=" * 70)
    print()
    
    # Start uvicorn
    try:
        import uvicorn
        uvicorn.run(
            "api.gateway:app",
            host="0.0.0.0",
            port=8001,
            reload=False,
            log_level="info"
        )
    except KeyboardInterrupt:
        print("\n\n⏹️  Server stopped")
    except Exception as e:
        print(f"\n[FAIL] Failed to start server: {e}")
        return False
    
    return True


def main():
    """Main deployment flow"""
    print_banner()
    
    # Step 1: Check dependencies
    if not check_dependencies():
        sys.exit(1)
    
    # Step 2: Run tests
    if not run_tests():
        sys.exit(1)
    
    # Step 3: Start server
    success = start_server()
    
    if success:
        print("\n[PASS] Server running successfully!")
        print("\n📋 Next steps:")
        print("  1. Test API: curl http://localhost:8000/health")
        print("  2. View docs: http://localhost:8000/docs")
        print("  3. Deploy to Railway for production")
        print("\n🇺🇦 First ZSU donation in 5 days!")
    else:
        print("\n[FAIL] Deployment failed")
        sys.exit(1)


if __name__ == "__main__":
    main()
