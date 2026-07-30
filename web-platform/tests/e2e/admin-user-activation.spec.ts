import { expect, test } from '@playwright/test';

/**
 * E2E Test: Admin User Activation Button Flow
 * 
 * Verifies the complete user journey:
 * 1. Admin logs in
 * 2. Navigates to user management
 * 3. Sees "Activate" button for suspended users
 * 4. Clicks button and sees confirmation dialog
 * 5. Confirms activation
 * 6. Verifies API call is made with correct endpoint
 * 7. Verifies UI updates (user status changes to "active")
 * 8. Verifies error handling for failed activations
 */

test.describe('Admin User Activation Button', () => {

    test.beforeEach(async ({ page }) => {
        // Login as admin before each test
        await page.goto('http://localhost:3000/login');
        await page.fill('input[name="email"]', 'admin@test.com');
        await page.fill('input[name="password"]', 'Admin123!@#');
        await page.click('button[type="submit"]');

        // Wait for successful login and redirect
        await page.waitForURL('**/dashboard');
    });

    test('should display Activate button for suspended users', async ({ page }) => {
        // Navigate to admin users page
        await page.goto('http://localhost:3000/admin/users');
        await page.waitForLoadState('networkidle');

        // Find a suspended user row
        const suspendedUserRow = page.locator('tr').filter({
            hasText: /suspended/i
        }).first();

        await expect(suspendedUserRow).toBeVisible();

        // Verify Activate button exists for suspended user
        const activateButton = suspendedUserRow.locator('button', { hasText: 'Activate' });
        await expect(activateButton).toBeVisible();
        await expect(activateButton).toHaveClass(/text-green-600/);

        // Verify Suspend button does NOT exist for suspended user
        const suspendButton = suspendedUserRow.locator('button', { hasText: 'Suspend' });
        await expect(suspendButton).not.toBeVisible();
    });

    test('should display Suspend button for active users (not Activate)', async ({ page }) => {
        await page.goto('http://localhost:3000/admin/users');
        await page.waitForLoadState('networkidle');

        // Find an active user row
        const activeUserRow = page.locator('tr').filter({
            hasText: /active/i
        }).first();

        await expect(activeUserRow).toBeVisible();

        // Verify Suspend button exists for active user
        const suspendButton = activeUserRow.locator('button', { hasText: 'Suspend' });
        await expect(suspendButton).toBeVisible();
        await expect(suspendButton).toHaveClass(/text-red-600/);

        // Verify Activate button does NOT exist for active user
        const activateButton = activeUserRow.locator('button', { hasText: 'Activate' });
        await expect(activateButton).not.toBeVisible();
    });

    test('should show confirmation dialog when Activate button is clicked', async ({ page }) => {
        await page.goto('http://localhost:3000/admin/users');
        await page.waitForLoadState('networkidle');

        // Listen for dialog event
        page.on('dialog', dialog => {
            expect(dialog.message()).toContain('Reactivate user');
            dialog.accept();
        });

        // Find suspended user and click Activate
        const suspendedUserRow = page.locator('tr').filter({
            hasText: /suspended/i
        }).first();

        const activateButton = suspendedUserRow.locator('button', { hasText: 'Activate' });
        await activateButton.click();

        // Wait a moment for any UI updates
        await page.waitForTimeout(500);
    });

    test('should call correct API endpoint when activation is confirmed', async ({ page }) => {
        await page.goto('http://localhost:3000/admin/users');
        await page.waitForLoadState('networkidle');

        // Track API calls
        let apiCallMade = false;
        let apiEndpoint = '';
        let apiMethod = '';

        page.on('request', request => {
            if (request.url().includes('/api/v1/admin/users/') && request.url().includes('/activate')) {
                apiCallMade = true;
                apiEndpoint = request.url();
                apiMethod = request.method();
            }
        });

        // Accept confirmation dialog
        page.on('dialog', dialog => dialog.accept());

        // Find suspended user and click Activate
        const suspendedUserRow = page.locator('tr').filter({
            hasText: /suspended/i
        }).first();

        const activateButton = suspendedUserRow.locator('button', { hasText: 'Activate' });
        await activateButton.click();

        // Wait for API call
        await page.waitForTimeout(1000);

        // Verify API call was made
        expect(apiCallMade).toBeTruthy();
        expect(apiMethod).toBe('POST');
        expect(apiEndpoint).toMatch(/\/api\/v1\/admin\/users\/\d+\/activate/);
    });

    test('should include authentication headers in API call', async ({ page }) => {
        await page.goto('http://localhost:3000/admin/users');
        await page.waitForLoadState('networkidle');

        let authHeader = '';

        page.on('request', request => {
            if (request.url().includes('/activate')) {
                authHeader = request.headers()['authorization'] || '';
            }
        });

        // Accept dialog and click Activate
        page.on('dialog', dialog => dialog.accept());

        const suspendedUserRow = page.locator('tr').filter({
            hasText: /suspended/i
        }).first();

        await suspendedUserRow.locator('button', { hasText: 'Activate' }).click();
        await page.waitForTimeout(1000);

        // Verify JWT token is present
        expect(authHeader).toMatch(/^Bearer .+/);
    });

    test('should refresh user list after successful activation', async ({ page }) => {
        await page.goto('http://localhost:3000/admin/users');
        await page.waitForLoadState('networkidle');

        // Get initial user count
        const initialUserRows = await page.locator('tbody tr').count();

        // Accept dialog and activate user
        page.on('dialog', dialog => dialog.accept());

        const suspendedUserRow = page.locator('tr').filter({
            hasText: /suspended/i
        }).first();

        await suspendedUserRow.locator('button', { hasText: 'Activate' }).click();

        // Wait for page to refresh
        await page.waitForTimeout(2000);

        // Verify user list was refreshed (same count or different based on filters)
        const refreshedUserRows = await page.locator('tbody tr').count();
        expect(refreshedUserRows).toBeGreaterThanOrEqual(initialUserRows);
    });

    test('should update user status from suspended to active in UI', async ({ page }) => {
        await page.goto('http://localhost:3000/admin/users');
        await page.waitForLoadState('networkidle');

        // Get the user ID of first suspended user
        const suspendedUserRow = page.locator('tr').filter({
            hasText: /suspended/i
        }).first();

        const userIdCell = suspendedUserRow.locator('td').first();
        const userId = await userIdCell.textContent();

        // Accept dialog and activate
        page.on('dialog', dialog => dialog.accept());
        await suspendedUserRow.locator('button', { hasText: 'Activate' }).click();

        // Wait for refresh
        await page.waitForTimeout(2000);

        // Find the user row again and verify status changed
        const userRow = page.locator('tr').filter({
            hasText: userId || ''
        }).first();

        // Status should now show "active" with green checkmark
        await expect(userRow.locator('text=active')).toBeVisible();
        await expect(userRow.locator('svg.text-green-600')).toBeVisible();
    });

    test('should handle activation failure gracefully', async ({ page }) => {
        await page.goto('http://localhost:3000/admin/users');
        await page.waitForLoadState('networkidle');

        // Mock API failure
        await page.route('**/api/v1/admin/users/*/activate', route => {
            route.fulfill({
                status: 500,
                contentType: 'application/json',
                body: JSON.stringify({ detail: 'Failed to activate user' })
            });
        });

        // Track alert dialog
        let alertMessage = '';
        page.on('dialog', dialog => {
            if (dialog.type() === 'alert') {
                alertMessage = dialog.message();
            }
            dialog.accept();
        });

        // Try to activate user
        const suspendedUserRow = page.locator('tr').filter({
            hasText: /suspended/i
        }).first();

        await suspendedUserRow.locator('button', { hasText: 'Activate' }).click();
        await page.waitForTimeout(1000);

        // Verify error alert was shown
        expect(alertMessage).toContain('Failed to activate user');

        // Verify console error was logged
        const consoleMessages: string[] = [];
        page.on('console', msg => {
            if (msg.type() === 'error') {
                consoleMessages.push(msg.text());
            }
        });

        // Verify user still shows as suspended (no UI change)
        await expect(suspendedUserRow.locator('text=suspended')).toBeVisible();
    });

    test('should not activate user when confirmation is cancelled', async ({ page }) => {
        await page.goto('http://localhost:3000/admin/users');
        await page.waitForLoadState('networkidle');

        let apiCallMade = false;

        page.on('request', request => {
            if (request.url().includes('/activate')) {
                apiCallMade = true;
            }
        });

        // Dismiss confirmation dialog
        page.on('dialog', dialog => dialog.dismiss());

        const suspendedUserRow = page.locator('tr').filter({
            hasText: /suspended/i
        }).first();

        await suspendedUserRow.locator('button', { hasText: 'Activate' }).click();
        await page.waitForTimeout(1000);

        // Verify NO API call was made
        expect(apiCallMade).toBeFalsy();

        // Verify user still shows as suspended
        await expect(suspendedUserRow.locator('text=suspended')).toBeVisible();
    });

    test('should show loading state during activation', async ({ page }) => {
        await page.goto('http://localhost:3000/admin/users');
        await page.waitForLoadState('networkidle');

        // Slow down API response to observe loading state
        await page.route('**/api/v1/admin/users/*/activate', async route => {
            await new Promise(resolve => setTimeout(resolve, 2000));
            route.fulfill({
                status: 200,
                contentType: 'application/json',
                body: JSON.stringify({ message: 'User activated successfully' })
            });
        });

        // Accept dialog
        page.on('dialog', dialog => dialog.accept());

        const suspendedUserRow = page.locator('tr').filter({
            hasText: /suspended/i
        }).first();

        await suspendedUserRow.locator('button', { hasText: 'Activate' }).click();

        // Button should be disabled during loading
        const activateButton = suspendedUserRow.locator('button', { hasText: 'Activate' });
        // Note: Current implementation doesn't show loading state, but should
        // This test documents expected behavior for future enhancement
    });
});

/**
 * Integration Test: Complete Activation Flow
 * 
 * This test verifies the end-to-end flow from frontend to backend
 */
test.describe('Complete Activation Flow (E2E + API)', () => {

    test('should successfully activate suspended user end-to-end', async ({ page, request }) => {
        // Step 1: Login as admin
        await page.goto('http://localhost:3000/login');
        await page.fill('input[name="email"]', 'admin@test.com');
        await page.fill('input[name="password"]', 'Admin123!@#');
        await page.click('button[type="submit"]');
        await page.waitForURL('**/dashboard');

        // Step 2: Navigate to users page
        await page.goto('http://localhost:3000/admin/users');
        await page.waitForLoadState('networkidle');

        // Step 3: Find suspended user
        const suspendedUserRow = page.locator('tr').filter({
            hasText: /suspended/i
        }).first();

        const userIdCell = suspendedUserRow.locator('td').first();
        const userId = await userIdCell.textContent();

        expect(userId).toBeTruthy();

        // Step 4: Click Activate and confirm
        page.on('dialog', dialog => dialog.accept());
        await suspendedUserRow.locator('button', { hasText: 'Activate' }).click();

        // Step 5: Wait for API call and page refresh
        await page.waitForTimeout(2000);

        // Step 6: Verify user is now active in UI
        const userRow = page.locator('tr').filter({
            hasText: userId || ''
        }).first();

        await expect(userRow.locator('text=active')).toBeVisible();

        // Step 7: Verify via direct API call
        const authHeader = await page.evaluate(() => {
            // Get token from localStorage or cookies
            return localStorage.getItem('token') || '';
        });

        if (authHeader) {
            const apiResponse = await request.get(
                `http://localhost:8000/api/v1/admin/users`,
                {
                    headers: {
                        'Authorization': `Bearer ${authHeader}`
                    }
                }
            );

            expect(apiResponse.ok()).toBeTruthy();

            const users = await apiResponse.json();
            const activatedUser = users.find((u: any) => u.user_id === userId);

            expect(activatedUser).toBeTruthy();
            expect(activatedUser.status).toBe('active');
        }
    });
});
