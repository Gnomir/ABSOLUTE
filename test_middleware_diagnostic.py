"""
Middleware Response Flow Diagnostic Test

This test traces the exact middleware execution order and response body flow
to identify where the 'redis' key is being stripped from /health responses.
"""
import sys
sys.path.insert(0, 'd:/A.B.S.O.L.U.T.E')

from fastapi.testclient import TestClient
from api.gateway import app
import json

# Create a middleware wrapper that logs response bodies
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from fastapi import Request, Response
import logging

logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger("middleware_diagnostic")

class ResponseDiagnosticMiddleware(BaseHTTPMiddleware):
    """Middleware that logs response body content for debugging"""
    
    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        if request.url.path == "/health":
            logger.info(f"[DIAGNOSTIC] BEFORE call_next: {request.method} {request.url.path}")
            
            response = await call_next(request)
            
            # Read response body
            body = b""
            async for chunk in response.body_iterator:
                body += chunk
            
            body_str = body.decode('utf-8')
            logger.info(f"[DIAGNOSTIC] Response status: {response.status_code}")
            logger.info(f"[DIAGNOSTIC] Response body length: {len(body_str)}")
            logger.info(f"[DIAGNOSTIC] Response body: {body_str[:300]}")
            logger.info(f"[DIAGNOSTIC] Has 'redis' key: {'redis' in body_str}")
            
            # Re-create response with same body
            from starlette.responses import Response as StarletteResponse
            new_response = Response(
                content=body,
                status_code=response.status_code,
                headers=dict(response.headers),
                media_type=response.media_type
            )
            
            return new_response
        else:
            return await call_next(request)

# Insert diagnostic middleware at the END (will execute FIRST on response)
# This is the outermost middleware layer
app.add_middleware(ResponseDiagnosticMiddleware)

print("=" * 80)
print("MIDDLEWARE RESPONSE FLOW DIAGNOSTIC TEST")
print("=" * 80)

client = TestClient(app)

print("\n--- Making /health request via TestClient ---\n")
response = client.get("/health")

print(f"\nStatus Code: {response.status_code}")
print(f"Response Headers: {dict(response.headers)}")
print(f"\nResponse Body:")
print(json.dumps(response.json(), indent=2))

if 'redis' in response.json():
    print("\n✅ SUCCESS: 'redis' key IS present in TestClient response!")
else:
    print("\n❌ FAILURE: 'redis' key is MISSING from TestClient response!")

print("\n" + "=" * 80)
print("DIAGNOSTIC COMPLETE")
print("=" * 80)
