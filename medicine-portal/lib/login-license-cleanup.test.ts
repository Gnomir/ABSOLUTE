// K-323 (19.09.2026, live-verified): a stale license_key from a PREVIOUS
// account on this browser silently survived a fresh login unless the user
// went through the explicit logout() button first (auth-context.tsx already
// clears it there). Any path reaching the login form WITHOUT an explicit
// logout first -- JWT expiry redirect, or simply navigating to /login while
// another session's cookie was still live (exactly how this was caught) --
// left the wrong account's X-License-Key attached to every subsequent
// request. K-322's auto-recovery (app/(dashboard)/layout.tsx) never even
// ran, because its own guard is "only fetch when localStorage.license_key
// is empty" -- silently sending the wrong account's key instead.
//
// Structural source-scan test (not a behavioral render test): login/page.tsx
// mixes react-hook-form + apiClient + next/navigation + a toast lib with no
// React Testing Library/jsdom harness in this project (same constraint
// documented in api-client.test.ts's _isRedirecting guard test, which uses
// this identical pattern) -- verifying the 3 cleanup calls exist, in the
// right method, in the right order relative to the login POST and the
// redirect, is the right-sized check here.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';

const here = dirname(fileURLToPath(import.meta.url));
const loginSource = readFileSync(
  join(here, '..', 'app', '(auth)', 'login', 'page.tsx'),
  'utf-8',
);

test('login/page.tsx: onSubmit clears stale license_key + K-322/LicenseBanner session guards', () => {
  assert.match(loginSource, /localStorage\.removeItem\('license_key'\)/);
  assert.match(loginSource, /sessionStorage\.removeItem\('license_key_auto_sync_attempted'\)/);
  assert.match(loginSource, /sessionStorage\.removeItem\('license_banner_dismissed'\)/);
});

test('login/page.tsx: cleanup happens between the login POST succeeding and the dashboard redirect', () => {
  const onSubmitStart = loginSource.indexOf('const onSubmit');
  assert.ok(onSubmitStart >= 0, 'expected an onSubmit handler in login/page.tsx');
  const onSubmitBody = loginSource.slice(onSubmitStart);

  const postIdx = onSubmitBody.indexOf("apiClient.post('/auth/login'");
  const cleanupIdx = onSubmitBody.indexOf("localStorage.removeItem('license_key')");
  // K-449 replaced the hardcoded '/cabinet' target with a validated
  // ?next= path (_safeNextPath) so `aqoe login` can return to its callback.
  const redirectIdx = onSubmitBody.indexOf('router.push(nextPath)');

  assert.ok(postIdx >= 0, 'expected the /auth/login POST call');
  assert.ok(cleanupIdx > postIdx, 'cleanup must run AFTER the login call, not before (nothing to clean up yet)');
  assert.ok(redirectIdx > cleanupIdx, 'cleanup must run BEFORE the dashboard redirect, or K-322 auto-recovery races the stale key');
});

test('login/page.tsx: cleanup is NOT gated behind a 2FA/conditional branch that could skip it', () => {
  // A regression that moved this into an `if` block (e.g. "only when
  // switching accounts") would silently reintroduce K-323 for the common
  // case -- this must run unconditionally on every successful login.
  const onSubmitStart = loginSource.indexOf('const onSubmit');
  const onSubmitBody = loginSource.slice(onSubmitStart, loginSource.indexOf('};', onSubmitStart));
  const cleanupLine = onSubmitBody
    .split('\n')
    .find(l => l.includes("localStorage.removeItem('license_key')"));
  assert.ok(cleanupLine, 'cleanup line not found inside onSubmit body');
  // A line under an `if` would be indented deeper than the try block's own
  // statements (response/setCSRFToken/toast/router.push all sit at one
  // consistent indent level inside the try{}) -- compare against a sibling.
  const siblingLine = onSubmitBody.split('\n').find(l => l.includes('router.push(nextPath)'));
  const indentOf = (l: string) => l.match(/^\s*/)?.[0].length ?? 0;
  assert.equal(indentOf(cleanupLine!), indentOf(siblingLine!));
});
