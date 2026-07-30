# Settings API Test Fix - DNS Resolution Error

## Problem Identified

**Error**: `Error: getaddrinfo ENOTFOUND api`

**Root Cause**: The route handlers call `fetch()` to verify authentication with the backend API (`http://api:8000`), but this fetch isn't mocked in the test environment.

## Analysis

### Test Execution Flow:

1. Test calls `GET(request)` or `PUT(request)`
2. Route handler calls `await requireAuth(request)`
3. `requireAuth` calls `await verifyAuth(request)`
4. `verifyAuth` calls `fetch('http://api:8000/api/v1/auth/me')` ← **UNMOCKED!**
5. DNS lookup fails because `api` hostname doesn't exist in test environment
6. Error thrown, auth fails, returns 401

### Why Auth Tests Pass But Settings Tests Fail:

**Auth Tests** (`auth.test.ts`):
- ✅ Mock `fetch` BEFORE calling `verifyAuth()`
- ✅ Direct testing of auth functions

**Settings Tests** (`settings-*.test.ts`):
- ❌ Don't mock `fetch` in beforeEach
- ❌ Only mock `fetch` inside individual test cases
- ❌ Route handlers try to fetch before mock is set up

## Solution

### Option 1: Mock Fetch in beforeEach (Recommended)

Add a default successful mock for fetch in beforeEach of all settings test files:

```typescript
beforeEach(async () => {
  jest.clearAllMocks();
  await clearTestCookies();
  
  // Mock fetch to return successful auth by default
  global.fetch = jest.fn().mockResolvedValue({
    ok: true,
    status: 200,
    json: jest.fn().mockResolvedValue({
      user_id: 'test-user-123',
      email: 'test@example.com',
      role: 'user',  // or 'admin' for admin tests
    }),
  });
});
```

Then individual tests can override this mock with `mockBackendFetch()` when needed.

### Option 2: Set Environment Variable

Set `API_INTERNAL_URL` to prevent Docker hostname lookup:

```typescript
beforeEach(async () => {
  jest.clearAllMocks();
  await clearTestCookies();
  process.env.API_INTERNAL_URL = 'http://localhost:8000';
});
```

But this still requires mocking fetch.

### Option 3: Comprehensive Mock Strategy (Best)

Combine both approaches:

```typescript
import { createMockUser, createMockAdmin } from '@/tests/unit/test-data';

beforeEach(async () => {
  jest.clearAllMocks();
  await clearTestCookies();
  
  // Default: mock successful auth for regular user
  mockAuthFetch(createMockUser());
});

// Helper function
function mockAuthFetch(userData: { user_id: string; email: string; role: string }) {
  global.fetch = jest.fn().mockResolvedValue({
    ok: true,
    status: 200,
    json: jest.fn().mockResolvedValue(userData),
  });
}
```

## Implementation Plan

### Files to Update:

1. **settings-profile.test.ts** - Add fetch mock to beforeEach
2. **settings-preferences.test.ts** - Add fetch mock to beforeEach
3. **admin-settings.test.ts** - Add fetch mock to beforeEach with admin role

### Code Changes:

Each file needs this added to beforeEach:

```typescript
// Default successful auth mock
global.fetch = jest.fn().mockResolvedValue({
  ok: true,
  status: 200,
  json: jest.fn().mockResolvedValue({
    user_id: 'test-user-123',
    email: 'test@example.com',
    role: 'user', // Change to 'admin' for admin tests
  }),
});
```

## Expected Outcome

After applying this fix:
- All route handlers will have fetch mocked
- Auth verification will succeed
- Tests will proceed to test actual route logic
- **All 63 tests should pass**

## Why This Wasn't Caught Earlier

The auth.test.ts tests work because they:
1. Directly call `verifyAuth()`, `requireAuth()`, `requireAdmin()`
2. Set up `mockBackendFetch()` BEFORE calling these functions
3. Test the auth functions in isolation

The settings tests fail because they:
1. Call route handlers (GET, PUT)
2. Route handlers internally call `requireAuth()`
3. `requireAuth()` calls `fetch()` which isn't mocked yet
4. Test never gets to the actual route logic

## Verification

After fix:
```bash
npm test
# Expected: 63/63 tests passing (100%)
```

## Long-term Recommendation

Create a test fixture helper:

```typescript
// tests/unit/fixtures.ts
export function setupAPITest(options: { role?: string } = {}) {
  jest.clearAllMocks();
  clearTestCookies();
  
  const role = options.role || 'user';
  global.fetch = jest.fn().mockResolvedValue({
    ok: true,
    status: 200,
    json: jest.fn().mockResolvedValue({
      user_id: 'test-user-123',
      email: 'test@example.com',
      role,
    }),
  });
}

// Usage in tests:
beforeEach(async () => {
  await setupAPITest({ role: 'admin' });
});
```

This ensures consistent test setup across all API route tests.
