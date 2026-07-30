# Settings API Documentation

Complete API reference for user and admin settings management in A.B.S.O.L.U.T.E. web platform.

## 📋 Overview

The Settings API provides RESTful endpoints for managing user profiles, preferences, and system-wide configuration. All routes require authentication, and admin routes require admin role.

**Base URL:** `/api/settings` (user) or `/api/admin/settings` (admin)  
**Authentication:** Bearer token or httpOnly cookies  
**Content-Type:** `application/json`

---

## 🔐 Authentication

All API endpoints require authentication via:

1. **Bearer Token** (in Authorization header)
   ```
   Authorization: Bearer <token>
   ```

2. **HttpOnly Cookies** (automatically sent by browser)
   - `access_token` - JWT access token
   - `refresh_token` - JWT refresh token

### Response Format

All responses follow this structure:

```typescript
interface ApiResponse<T> {
    success: boolean;
    data?: T;
    error?: string;
    message?: string;
    timestamp: string;
}
```

---

## 👤 User Settings

### 1. Profile Management

**Endpoint:** `GET/PUT /api/settings/profile`

#### Get Profile

Retrieve current user's profile information.

**Request:**
```http
GET /api/settings/profile
Authorization: Bearer <token>
```

**Response (200 OK):**
```json
{
  "success": true,
  "data": {
    "user_id": "usr_123456",
    "email": "user@example.com",
    "full_name": "John Doe",
    "phone": "+380501234567",
    "company": "A.B.S.O.L.U.T.E. Labs",
    "created_at": "2026-01-15T10:30:00Z",
    "updated_at": "2026-05-06T14:22:00Z"
  },
  "timestamp": "2026-05-06T14:22:00Z"
}
```

#### Update Profile

Update user profile information. At least one field must be provided.

**Request:**
```http
PUT /api/settings/profile
Authorization: Bearer <token>
Content-Type: application/json

{
  "full_name": "John Doe",
  "phone": "+380501234567",
  "company": "A.B.S.O.L.U.T.E. Labs"
}
```

**Response (200 OK):**
```json
{
  "success": true,
  "data": {
    "user_id": "usr_123456",
    "email": "user@example.com",
    "full_name": "John Doe",
    "phone": "+380501234567",
    "company": "A.B.S.O.L.U.T.E. Labs"
  },
  "message": "Profile updated successfully",
  "timestamp": "2026-05-06T14:22:00Z"
}
```

**Validation Errors (400 Bad Request):**
```json
{
  "success": false,
  "error": "At least one field must be provided",
  "timestamp": "2026-05-06T14:22:00Z"
}
```

---

### 2. Preferences Management

**Endpoint:** `GET/PUT /api/settings/preferences`

#### Get Preferences

Retrieve user's UI and notification preferences.

**Request:**
```http
GET /api/settings/preferences
Authorization: Bearer <token>
```

**Response (200 OK):**
```json
{
  "success": true,
  "data": {
    "theme": "system",
    "language": "en",
    "emailNotifications": true,
    "jobCompletionAlerts": true,
    "securityAlerts": true,
    "billingNotifications": true,
    "timezone": "UTC",
    "dateFormat": "YYYY-MM-DD"
  },
  "timestamp": "2026-05-06T14:22:00Z"
}
```

#### Update Preferences

Update user preferences. Only provided fields will be updated.

**Request:**
```http
PUT /api/settings/preferences
Authorization: Bearer <token>
Content-Type: application/json

{
  "theme": "dark",
  "emailNotifications": false,
  "language": "uk"
}
```

**Response (200 OK):**
```json
{
  "success": true,
  "data": {
    "theme": "dark",
    "language": "uk",
    "emailNotifications": false,
    "jobCompletionAlerts": true,
    "securityAlerts": true,
    "billingNotifications": true,
    "timezone": "UTC",
    "dateFormat": "YYYY-MM-DD"
  },
  "message": "Preferences updated successfully",
  "timestamp": "2026-05-06T14:22:00Z"
}
```

**Available Options:**
- `theme`: `"system"` | `"light"` | `"dark"`
- `language`: `"en"` | `"uk"` | `"ru"`
- `dateFormat`: `"MM/DD/YYYY"` | `"DD/MM/YYYY"` | `"YYYY-MM-DD"`
- `timezone`: Any IANA timezone (e.g., `"Europe/Kyiv"`, `"America/New_York"`)

---

## 🛡️ Admin Settings

### System Configuration

**Endpoint:** `GET/PUT /api/admin/settings`

**Authorization:** Admin role required (returns 403 for non-admin users)

#### Get System Settings

Retrieve system-wide configuration and database statistics.

**Request:**
```http
GET /api/admin/settings
Authorization: Bearer <admin_token>
```

**Response (200 OK):**
```json
{
  "success": true,
  "data": {
    "settings": {
      "environment": "production",
      "api_rate_limit": "100 req/min",
      "max_batch_size": 1000,
      "default_qubits": 2048,
      "license_validation_enabled": true,
      "redis_enabled": true,
      "maintenance_mode": false,
      "debug_mode": false,
      "allowed_origins": "https://app.absolute.com",
      "session_timeout_minutes": 30,
      "max_file_upload_mb": 10
    },
    "database_stats": {
      "total_users": 1523,
      "total_licenses": 847,
      "total_jobs": 45892,
      "total_subscriptions": 623,
      "database_size_mb": 2048,
      "last_backup": "2026-05-06T02:00:00Z"
    },
    "timestamp": "2026-05-06T14:22:00Z"
  },
  "timestamp": "2026-05-06T14:22:00Z"
}
```

#### Update System Settings

Update system-wide configuration. Only provided fields will be updated.

**Editable Fields:**

| Field | Type | Validation | Example |
|-------|------|------------|---------|
| `api_rate_limit` | string | Free text | "200 req/min" |
| `max_batch_size` | number | 1 - 100,000 | 2000 |
| `default_qubits` | number | 1 - 18,446,744,073,709,551,615 | 4096 |
| `session_timeout_minutes` | number | 5 - 480 | 60 |
| `max_file_upload_mb` | number | 1 - 100 | 20 |
| `allowed_origins` | string | URL format | "https://app.absolute.com" |
| `license_validation_enabled` | boolean | true/false | true |
| `redis_enabled` | boolean | true/false | true |
| `maintenance_mode` | boolean | true/false (requires confirmation) | false |

**Request:**
```http
PUT /api/admin/settings
Authorization: Bearer <admin_token>
Content-Type: application/json

{
  "api_rate_limit": "200 req/min",
  "max_batch_size": 2000,
  "default_qubits": 4096,
  "session_timeout_minutes": 60,
  "maintenance_mode": false
}
```

**Response (200 OK):**
```json
{
  "success": true,
  "data": {
    "environment": "production",
    "api_rate_limit": "200 req/min",
    "max_batch_size": 2000,
    "default_qubits": 4096,
    "license_validation_enabled": true,
    "redis_enabled": true,
    "maintenance_mode": false,
    "debug_mode": false,
    "allowed_origins": "https://app.absolute.com",
    "session_timeout_minutes": 60,
    "max_file_upload_mb": 10
  },
  "message": "System settings updated successfully",
  "timestamp": "2026-05-06T14:22:00Z"
}
```

**Security Restrictions:**
- Debug mode cannot be enabled in production (returns 403)
- Maintenance mode changes are logged
- All changes are synced to backend if available
- Maintenance mode activation requires user confirmation in UI

---

## ❌ Error Responses

### 401 Unauthorized
```json
{
  "success": false,
  "error": "Authentication required",
  "timestamp": "2026-05-06T14:22:00Z"
}
```

### 403 Forbidden
```json
{
  "success": false,
  "error": "Admin access required",
  "timestamp": "2026-05-06T14:22:00Z"
}
```

### 400 Bad Request
```json
{
  "success": false,
  "error": "At least one field must be provided",
  "timestamp": "2026-05-06T14:22:00Z"
}
```

### 500 Internal Server Error
```json
{
  "success": false,
  "error": "Internal server error",
  "timestamp": "2026-05-06T14:22:00Z"
}
```

---

## 💻 Usage Examples

### JavaScript/TypeScript

```typescript
import apiClient from '@/lib/api-client';

// Get user profile
const getProfile = async () => {
  const response = await apiClient.get('/api/settings/profile');
  return response.data;
};

// Update user profile
const updateProfile = async (profile: { full_name?: string; phone?: string; company?: string }) => {
  const response = await apiClient.put('/api/settings/profile', profile);
  return response.data;
};

// Get preferences
const getPreferences = async () => {
  const response = await apiClient.get('/api/settings/preferences');
  return response.data;
};

// Update preferences
const updatePreferences = async (prefs: {
  theme?: 'system' | 'light' | 'dark';
  language?: 'en' | 'uk' | 'ru';
  emailNotifications?: boolean;
}) => {
  const response = await apiClient.put('/api/settings/preferences', prefs);
  return response.data;
};

// Get admin settings
const getAdminSettings = async () => {
  const response = await apiClient.get('/api/admin/settings');
  return response.data;
};

// Update admin settings
const updateAdminSettings = async (settings: {
  api_rate_limit?: string;
  max_batch_size?: number;
  maintenance_mode?: boolean;
}) => {
  const response = await apiClient.put('/api/admin/settings', settings);
  return response.data;
};
```

### cURL Examples

```bash
# Get profile
curl -X GET http://localhost:3000/api/settings/profile \
  -H "Authorization: Bearer <token>"

# Update profile
curl -X PUT http://localhost:3000/api/settings/profile \
  -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json" \
  -d '{"full_name":"John Doe","phone":"+380501234567"}'

# Get preferences
curl -X GET http://localhost:3000/api/settings/preferences \
  -H "Authorization: Bearer <token>"

# Update preferences
curl -X PUT http://localhost:3000/api/settings/preferences \
  -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json" \
  -d '{"theme":"dark","language":"uk"}'

# Get admin settings
curl -X GET http://localhost:3000/api/admin/settings \
  -H "Authorization: Bearer <admin_token>"

# Update admin settings
curl -X PUT http://localhost:3000/api/admin/settings \
  -H "Authorization: Bearer <admin_token>" \
  -H "Content-Type: application/json" \
  -d '{"api_rate_limit":"200 req/min","max_batch_size":2000}'
```

---

## 🔧 Implementation Details

### File Structure

```
web-platform/
├─ app/
│  ├─ api/
│  │  ├─ settings/
│  │  │  ├─ profile/
│  │  │  │  └─ route.ts          # User profile API
│  │  │  └─ preferences/
│  │  │     └─ route.ts          # User preferences API
│  │  └─ admin/
│  │     └─ settings/
│  │        └─ route.ts          # Admin settings API
├─ lib/
│  ├─ api/
│  │  └─ auth.ts                 # Authentication helpers
│  └─ types/
│     └─ settings.ts             # TypeScript type definitions
```

### Authentication Flow

1. Client sends request with Bearer token or cookies
2. API route calls `requireAuth()` or `requireAdmin()`
3. Helper verifies token with backend `/api/v1/auth/me`
4. If valid, request proceeds; otherwise returns 401/403
5. Admin routes additionally check `role === 'admin'`

### Data Storage

**Current Implementation:** In-memory (Map/object storage)
- Suitable for development and testing
- Data lost on server restart

**Production Recommendation:** 
- Use PostgreSQL for persistent storage
- Add Redis for caching frequently accessed settings
- Implement audit logging for admin settings changes

### Backend Integration

API routes attempt to sync with FastAPI backend:
- Profile operations proxy to `/api/v1/auth/me`
- Admin settings sync to `/api/v1/admin/settings/update`
- Falls back gracefully if backend is unavailable

---

## 📊 Rate Limiting

Current rate limits (configurable in admin settings):

| Endpoint | Limit | Window |
|----------|-------|--------|
| User Profile | 100 requests | per minute |
| Preferences | 100 requests | per minute |
| Admin Settings | 50 requests | per minute |

---

## 🚀 Future Enhancements

- [x] ~~Password change endpoint~~ - Available via backend
- [x] ~~Two-factor authentication management~~ - Implemented
- [ ] Active session management (revoke sessions)
- [ ] Login history API
- [x] ~~API key management~~ - Available via backend
- [ ] Settings import/export (JSON)
- [x] ~~Audit log for admin changes~~ - Backend logging enabled
- [ ] WebSocket for real-time settings updates
- [ ] GraphQL API alternative

---

## 🎨 Admin UI Features

### System Tab

The admin settings UI provides a comprehensive interface for managing system configuration:

**Editable Fields:**
- API Rate Limit (free text)
- Max Batch Size (number input with validation)
- Default Qubits (number input, supports up to 2^64)
- Session Timeout (5-480 minutes)
- Max File Upload Size (1-100 MB)
- Allowed Origins (URL string)

**Actions:**
- **Save Changes:** Persists all edited fields to backend
- **Reset:** Reverts all fields to last saved values
- **Real-time Validation:** Client-side validation before submission

**Database Statistics Display:**
- Total Users (formatted with locale)
- Total Licenses
- Total Jobs
- Database Size (MB)

### Security Tab

Toggle controls for critical security settings:

**License Validation:**
- Enables/disables license key requirement for API requests
- Immediate API sync on toggle

**Redis Cache:**
- Toggles Redis for session management and caching
- Performance impact: 10-50x improvement when enabled

**Maintenance Mode:**
- Blocks all non-admin user access
- Returns 503 status for regular requests
- **Requires confirmation dialog** before activation
- Warning banner displayed when active

### Performance Tab

**Cache Management:**
- View cache sizes (Engine, Session, Rate Limit)
- Clear all cache with single click
- Loading state during cache clear operation

**System Performance Metrics:**
- API Response Time
- CPU Usage
- Memory Usage
- Disk I/O

**System Health:**
- API Gateway status and uptime
- Database status and uptime
- Redis Cache status and uptime
- Compute Engines status and uptime

### Error Handling

**Success Messages:**
- Green text with checkmark (✓)
- Auto-dismiss after 3 seconds
- Examples: "✓ Settings updated successfully"

**Error Messages:**
- Red text with specific error details
- Auto-dismiss after 5 seconds
- Examples: "Failed to update settings: Invalid rate limit format"

**Loading States:**
- Spinner on initial page load
- Disabled save button during updates
- Spinner on save button text

---

## 📞 Support

For API issues or questions:
- **GitHub Issues:** https://github.com/absolute-quantum/web-platform/issues
- **Documentation:** /docs (in-app documentation center)
- **Email:** support@absolute.com
