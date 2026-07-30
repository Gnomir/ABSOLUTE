# RealityForge Admin Panel API Reference

## Table of Contents
1. [Overview](#overview)
2. [Authentication](#authentication)
3. [API Endpoints](#api-endpoints)
4. [Request/Response Formats](#requestresponse-formats)
5. [Error Handling](#error-handling)
6. [Security Considerations](#security-considerations)
7. [Rate Limiting](#rate-limiting)
8. [Integration Examples](#integration-examples)

## Overview

The RealityForge Admin Panel exposes a comprehensive REST API that enables programmatic access to all system management capabilities. The API is built on FastAPI and provides endpoints for configuration management, user management, agent coordination, and system monitoring.

### Base URL
```
http://localhost:8000/api
```

### API Version
Current API version: 2.0.0

### Supported HTTP Methods
- GET: Retrieve resources
- POST: Create resources or perform actions
- PUT: Update resources
- DELETE: Remove resources (where applicable)

### Content Type
All requests and responses use `application/json` content type.

## Authentication

### Session-Based Authentication
The API uses session-based authentication with secure cookies:
- Login via `/login` endpoint to establish session
- Session tokens are stored as HttpOnly cookies
- Sessions expire after 24 hours of inactivity
- All authenticated endpoints require valid session

### Header Requirements
For authenticated requests:
```
Content-Type: application/json
Cookie: session_token=<token>
```

## API Endpoints

### Configuration Management

#### GET /unified-configuration
Retrieve the current unified configuration for server, website, and security settings.

**Description**: Returns the complete configuration including server settings, website settings, and security parameters with Linear Mathematics verification status.

**Authentication**: Required

**Response**:
```json
{
  "unifiedConfig": {
    "server": {
      // Server configuration settings
    },
    "website": {
      // Website configuration settings
    },
    "security": {
      "temperLevel": 7,
      "pqcStatus": "FIPS_203_ACTIVE",
      "linearComplexity": "O(sqrt(N))"
    }
  }
}
```

#### PUT /unified-configuration
Update the unified configuration with Linear Mathematics verification.

**Description**: Updates configuration settings after validating through Linear Mathematics verification process.

**Authentication**: Required

**Request Body**:
```json
{
  "server": {
    "siteName": "New Site Name",
    "maxConcurrentAgents": 15
  },
  "website": {
    "enableAnalytics": true
  },
  "security": {
    "jwtExpirationHours": 48
  }
}
```

**Response**:
```json
{
  "status": "success",
  "proof": "PROOF.md generated"
}
```

### CRM Management Endpoints

#### GET /crm/agents
Retrieve status of all Digital Specnaz agents.

**Description**: Returns the status of all 12 specialized agents with their current operational state.

**Authentication**: Required

**Response**:
```json
{
  "agents": [
    {
      "id": "scout_agent",
      "status": "active",
      "specialty": "reconnaissance"
    }
  ]
}
```

#### POST /crm/agents/{agent_id}/mission
Assign a mission to a specific agent.

**Description**: Initiates a mission for the specified agent with provided mission data.

**Authentication**: Required

**Path Parameters**:
- `agent_id`: ID of the target agent

**Request Body**:
```json
{
  "mission_type": "surveillance",
  "target": "specific_target",
  "priority": "high"
}
```

**Response**:
```json
{
  "status": "mission_initiated",
  "agent_id": "scout_agent",
  "mission_id": "mission_123"
}
```

#### GET /crm/system-monitor
Retrieve system performance metrics.

**Description**: Returns real-time system metrics including latency, verification certainty, and system status.

**Authentication**: Required

**Response**:
```json
{
  "latency_ns": 125000,
  "verification_certainty": 1.0,
  "active_breaches": 0,
  "timestamp": "2024-12-20T10:30:00Z"
}
```

#### GET /crm/users
Retrieve list of system users.

**Description**: Returns all users in the system with their roles and status.

**Authentication**: Required

**Response**:
```json
{
  "users": [
    {
      "id": 1,
      "username": "admin",
      "role": "administrator",
      "status": "active"
    }
  ],
  "total": 3
}
```

#### POST /crm/users
Create a new user in the system.

**Description**: Creates a new user account with specified properties.

**Authentication**: Required

**Request Body**:
```json
{
  "username": "newuser",
  "email": "newuser@example.com",
  "role": "user"
}
```

**Response**:
```json
{
  "status": "success",
  "user": {
    "id": 999,
    "username": "newuser",
    "email": "newuser@example.com",
    "role": "user",
    "status": "active",
    "created_at": "2024-12-20T10:30:00Z"
  }
}
```

#### GET /crm/repositories
Retrieve list of system repositories.

**Description**: Returns all repositories managed by the system.

**Authentication**: Required

**Response**:
```json
{
  "repositories": [
    {
      "id": 1,
      "name": "RealityForge-Core",
      "type": "linear_math_engine",
      "status": "active",
      "last_commit": "2024-12-20T10:30:00Z",
      "branch": "main"
    }
  ],
  "total": 2
}
```

#### GET /crm/agents/detailed
Retrieve detailed status of all Digital Specnaz agents.

**Description**: Returns comprehensive information about all 12 specialized agents.

**Authentication**: Required

**Response**:
```json
{
  "agents": [
    {
      "id": 1,
      "name": "ScoutAgent",
      "status": "active",
      "specialty": "Scout",
      "last_activity": "2024-12-20T10:30:00Z",
      "tasks_completed": 15,
      "efficiency": 0.95,
      "linear_math_certainty": 1.0
    }
  ],
  "total_agents": 12,
  "active_agents": 10
}
```

#### POST /crm/agents/{agent_id}/activate
Activate a specific agent.

**Description**: Changes the status of the specified agent to active.

**Authentication**: Required

**Path Parameters**:
- `agent_id`: Numeric ID of the target agent

**Response**:
```json
{
  "status": "activated",
  "agent_id": 5,
  "timestamp": "2024-12-20T10:30:00Z"
}
```

#### POST /crm/agents/{agent_id}/deactivate
Deactivate a specific agent.

**Description**: Changes the status of the specified agent to standby.

**Authentication**: Required

**Path Parameters**:
- `agent_id`: Numeric ID of the target agent

**Response**:
```json
{
  "status": "deactivated",
  "agent_id": 5,
  "timestamp": "2024-12-20T10:30:00Z"
}
```

#### GET /crm/linear-math/operations
Retrieve Linear Mathematics operations statistics.

**Description**: Returns metrics about Linear Mathematics computations and verifications.

**Authentication**: Required

**Response**:
```json
{
  "operations": {
    "total_processed": 125430,
    "today_processed": 1420,
    "verification_success_rate": 1.0,
    "average_complexity": "O(√N)",
    "mathematical_certainty": 1.0,
    "operations_per_second": 1159,
    "active_calculations": 12
  }
}
```

#### GET /crm/system-performance
Retrieve comprehensive system performance metrics.

**Description**: Returns detailed performance metrics for all system components.

**Authentication**: Required

**Response**:
```json
{
  "performance": {
    "cpu_usage": 23.5,
    "memory_usage": 67.2,
    "disk_io": 42.1,
    "network_latency": 12.3,
    "active_connections": 42,
    "requests_per_minute": 234,
    "error_rate": 0.0,
    "uptime_hours": 168,
    "linear_math_efficiency": 98.7
  }
}
```

#### POST /crm/system-control/shutdown
Initiate system shutdown procedure.

**Description**: Begins the system shutdown process after confirmation.

**Authentication**: Required

**Request Body**:
```json
{
  "confirm": true
}
```

**Response**:
```json
{
  "status": "shutdown_initiated",
  "message": "System shutdown procedure initiated",
  "expected_completion": 1703082630,
  "linear_math_shutdown": true,
  "agents_stopped": true
}
```

#### POST /crm/system-control/restart
Initiate system restart procedure.

**Description**: Begins the system restart process after confirmation.

**Authentication**: Required

**Request Body**:
```json
{
  "confirm": true
}
```

**Response**:
```json
{
  "status": "restart_initiated",
  "message": "System restart procedure initiated",
  "expected_completion": 1703082675,
  "linear_math_restarted": true,
  "agents_reinitialized": true
}
```

#### GET /crm/security/audit
Retrieve security audit results.

**Description**: Returns comprehensive security assessment of the system.

**Authentication**: Required

**Response**:
```json
{
  "security_audit": {
    "audit_date": "2024-12-20T10:30:00Z",
    "temper_level": 7,
    "pqc_compliance": true,
    "foundations_verified": {
      "zero_state_integrity": true,
      "memory_safety_proof": true,
      "logical_invariance": true,
      "infinite_loop_immunity": true
    },
    "vulnerabilities_found": 0,
    "security_score": 100,
    "last_verification": "2024-12-20T10:30:00Z",
    "linear_math_security": true
  }
}
```

#### GET /crm/analytics/dashboard
Retrieve analytics dashboard data.

**Description**: Returns comprehensive analytics data for the dashboard view.

**Authentication**: Required

**Response**:
```json
{
  "dashboard": {
    "total_users": 1240,
    "active_today": 892,
    "total_agents": 12,
    "active_agents": 10,
    "linear_math_operations": 125430,
    "system_uptime": 99.98,
    "verification_certainty": 1.0,
    "security_level": 7,
    "last_updated": "2024-12-20T10:30:00Z"
  }
}
```

### Client Website Integration Endpoints

#### GET /website/client-stats
Retrieve client website statistics.

**Description**: Returns comprehensive statistics about the client website.

**Authentication**: Required

**Response**:
```json
{
  "success": true,
  "data": {
    "total_users": 245,
    "active_repositories": 156,
    "connected_github_accounts": 89,
    "active_agents": 42,
    "security_alerts": 3,
    "daily_visitors": 1248,
    "uptime": "99.9%"
  },
  "timestamp": "2024-12-20T10:30:00Z"
}
```

#### POST /website/manage-users
Manage client website users.

**Description**: Performs user management operations on the client website.

**Authentication**: Required

**Request Body**:
```json
{
  "action": "create",
  "username": "client_user",
  "email": "user@example.com"
}
```

**Valid Actions**:
- `create`: Create a new user
- `delete`: Delete a user
- `update`: Update user information

**Response**:
```json
{
  "success": true,
  "message": "User client_user created successfully",
  "user_id": 123456789
}
```

#### POST /website/manage-repositories
Manage client website repositories.

**Description**: Performs repository management operations on the client website.

**Authentication**: Required

**Request Body**:
```json
{
  "action": "sync",
  "count": 5
}
```

**Valid Actions**:
- `sync`: Synchronize repositories
- `analyze`: Analyze repository for security/performance

**Response**:
```json
{
  "success": true,
  "message": "Synced 5 repositories successfully",
  "updated_repos": ["repo1", "repo2", "repo3"]
}
```

#### POST /website/manage-agents
Manage client website agents.

**Description**: Performs agent management operations for the client website.

**Authentication**: Required

**Request Body**:
```json
{
  "action": "start",
  "agent_id": "agent_123"
}
```

**Valid Actions**:
- `start`: Start an agent
- `stop`: Stop an agent
- `restart`: Restart an agent
- `configure`: Configure an agent

**Response**:
```json
{
  "success": true,
  "message": "Agent agent_123 started successfully"
}
```

#### GET /website/refresh
Refresh the client website.

**Description**: Triggers a refresh of the client website content.

**Authentication**: Required

**Response**:
```json
{
  "success": true,
  "message": "Website refreshed successfully",
  "timestamp": "2024-12-20T10:30:00Z"
}
```

#### GET /website/clear-cache
Clear the client website cache.

**Description**: Clears the cached content for the client website.

**Authentication**: Required

**Response**:
```json
{
  "success": true,
  "message": "Cache cleared successfully",
  "timestamp": "2024-12-20T10:30:00Z"
}
```

#### GET /website/deploy
Initiate website deployment.

**Description**: Starts the deployment process for website updates.

**Authentication**: Required

**Response**:
```json
{
  "success": true,
  "message": "Deployment initiated successfully",
  "timestamp": "2024-12-20T10:30:00Z"
}
```

## Request/Response Formats

### Standard Request Format
All requests should include:
- `Content-Type: application/json` header
- Valid session cookie for authentication
- Properly formatted JSON body for POST/PUT requests

### Standard Response Format
Successful responses follow this pattern:
```json
{
  "status": "success",
  "data": { /* response data */ },
  "timestamp": "ISO 8601 formatted timestamp"
}
```

Or for simple operations:
```json
{
  "success": true,
  "message": "Operation completed successfully"
}
```

### Timestamp Format
All timestamps use ISO 8601 format: `YYYY-MM-DDTHH:MM:SSZ`

## Error Handling

### Standard Error Format
Error responses follow this pattern:
```json
{
  "detail": "Error message describing the issue"
}
```

### HTTP Status Codes

#### Success Codes
- `200 OK`: Request successful
- `201 Created`: Resource successfully created
- `204 No Content`: Request successful, no content to return

#### Client Error Codes
- `400 Bad Request`: Invalid request format or parameters
- `401 Unauthorized`: Authentication required or failed
- `403 Forbidden`: Insufficient permissions
- `404 Not Found`: Requested resource not found
- `422 Unprocessable Entity`: Validation error

#### Server Error Codes
- `500 Internal Server Error`: Unexpected server error

### Common Error Scenarios

#### Authentication Errors (401)
Returned when:
- Session has expired
- Invalid session token
- Missing authentication headers

#### Validation Errors (422)
Returned when:
- Required fields are missing
- Field values don't meet validation criteria
- Malformed request body

#### Permission Errors (403)
Returned when:
- User lacks required permissions
- Attempting unauthorized operations

## Security Considerations

### Authentication Security
- All endpoints require session-based authentication
- Session tokens stored as HttpOnly cookies
- Sessions automatically expire after 24 hours
- Secure transmission via HTTPS required

### Data Validation
- All input is validated server-side
- SQL injection protection through parameterized queries
- XSS prevention through proper output encoding
- Rate limiting to prevent abuse

### Authorization
- Role-based access control implemented
- Permission checks for all sensitive operations
- Audit logging for security-relevant actions

### Transport Security
- TLS 1.2+ required for all connections
- HSTS headers configured
- Secure cookie attributes set
- CORS configured restrictively

## Rate Limiting

### Limits
- 100 requests per minute per IP address
- 10 requests per second burst allowance
- Excessive requests result in 429 Too Many Requests response

### Retry Logic
When receiving a 429 response:
1. Wait for the `Retry-After` header duration
2. Implement exponential backoff for subsequent retries
3. Consider queuing requests during high-traffic periods

## Integration Examples

### JavaScript/Fetch Example
```javascript
// Authenticate first
const loginResponse = await fetch('/login', {
  method: 'POST',
  headers: {
    'Content-Type': 'application/json'
  },
  body: JSON.stringify({
    username: 'admin',
    password: 'password'
  })
});

// Make authenticated API call
const configResponse = await fetch('/api/unified-configuration', {
  method: 'GET',
  credentials: 'include'  // Include cookies
});

const configData = await configResponse.json();
console.log(configData);
```

### Python/Requests Example
```python
import requests

# Create a session to maintain cookies
session = requests.Session()

# Login to establish session
login_data = {
    'username': 'admin',
    'password': 'password'
}
session.post('http://localhost:8000/login', json=login_data)

# Make authenticated API call
response = session.get('http://localhost:8000/api/crm/system-monitor')
system_data = response.json()
print(system_data)
```

### cURL Example
```bash
# Login first and save cookies
curl -c cookies.txt -X POST http://localhost:8000/login \
  -H "Content-Type: application/json" \
  -d '{"username":"admin","password":"password"}'

# Make authenticated API call using cookies
curl -b cookies.txt http://localhost:8000/api/crm/agents
```

---

This API reference provides comprehensive documentation for all endpoints available in the RealityForge Admin Panel. For additional information, consult the technical documentation or contact the development team.
