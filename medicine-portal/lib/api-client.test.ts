// Regression coverage for extractApiError() -- the function that stands
// between every page's setState(errorString) and a live React crash.
// FastAPI's 422 validation responses put an ARRAY in `detail`, not a
// string; every page used to hand that straight to JSX and crash with
// "Objects are not valid as a React child" the moment a real validation
// error (not a manually-raised HTTPException) came back. This is the only
// place that shape-normalization logic lives -- a regression here breaks
// error handling across the entire app silently (React throws, not a
// clean test failure a developer would notice locally).
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { extractApiError } from './api-client';

test('extractApiError: manually-raised HTTPException (string detail)', () => {
  const err = { response: { data: { detail: 'License key required' } } };
  assert.equal(extractApiError(err, 'fallback'), 'License key required');
});

test('extractApiError: Pydantic 422 validation array -- the historical crash case', () => {
  const err = {
    response: {
      data: {
        detail: [
          { type: 'missing', loc: ['body', 'smiles'], msg: 'Field required', input: {} },
          { type: 'value_error', loc: ['body', 'qubit_ceiling'], msg: 'Input should be >= 2', input: 1 },
        ],
      },
    },
  };
  assert.equal(
    extractApiError(err, 'fallback'),
    'Field required; Input should be >= 2',
  );
});

test('extractApiError: single-object detail (non-list) still extracts msg, not [object Object]', () => {
  const err = { response: { data: { detail: { msg: 'Single validation issue', type: 'value_error' } } } };
  assert.equal(extractApiError(err, 'fallback'), 'Single validation issue');
});

test('extractApiError: empty validation array falls through to fallback', () => {
  const err = { response: { data: { detail: [] } } };
  assert.equal(extractApiError(err, 'fallback'), 'fallback');
});

test('extractApiError: network error (no response) is translated, not raw axios English', () => {
  // K-435 (30.09.2026): this used to return the raw 'Network Error' string
  // verbatim -- live-reproduced on /library showing "timeout of 10000ms
  // exceeded" to a Ukrainian-speaking user on a real 84588-compound screen.
  const err = { message: 'Network Error' };
  assert.equal(
    extractApiError(err, 'fallback'),
    'Немає з’єднання з сервером — перевірте мережу та спробуйте ще раз.',
  );
});

test('extractApiError: client-side axios timeout (no response) is translated with timeout-specific wording', () => {
  const err = { message: 'timeout of 10000ms exceeded', code: 'ECONNABORTED' };
  assert.equal(
    extractApiError(err, 'fallback'),
    'Перевищено час очікування відповіді сервера — спробуйте ще раз.',
  );
});

test('extractApiError: completely unrecognized shape falls back to the fallback string', () => {
  assert.equal(extractApiError(null, 'fallback'), 'fallback');
  assert.equal(extractApiError(undefined, 'fallback'), 'fallback');
  assert.equal(extractApiError({}, 'fallback'), 'fallback');
  assert.equal(extractApiError('a bare string error', 'fallback'), 'fallback');
});

test('extractApiError: validation array entries without a msg field stringify instead of crashing', () => {
  const err = { response: { data: { detail: ['plain string entry', 42] } } };
  assert.equal(extractApiError(err, 'fallback'), 'plain string entry; 42');
});

// Regression coverage for the _isRedirecting guard -- prevents concurrent
// 401/403 responses (multiple in-flight requests failing at once, common
// on pages that fire several apiClient calls in parallel) from each
// independently redirecting to /login, which stacks navigations and can
// loop. `_isRedirecting` is module-private (not exported) by design, so
// this is a structural check on the source, not a behavioral one -- the
// same lightweight rigor as the one-off script this replaces
// (`test_redirect_loop_fix.py`, dated 2026-05-04, written for web-
// platform/lib/api-client.ts before medicine-portal existed; superseded
// here since medicine-portal is now the app that actually needs the
// guard, and had zero test coverage for it, 2026-08-29). A real
// behavioral test would need to mock axios interceptors + window.location
// for two concurrent 401s -- out of scope for this pass; flag if a
// regression here ever needs deeper coverage.
test('api-client.ts: concurrent-redirect guard (_isRedirecting) is present on both the refresh-failure and no-refresh-token 401 paths', () => {
  const here = fileURLToPath(import.meta.url);
  const source = readFileSync(here.replace(/\.test\.ts$/, '.ts'), 'utf-8');

  const guardDeclarations = source.match(/let _isRedirecting\s*=\s*false;/g) ?? [];
  assert.equal(guardDeclarations.length, 1, 'expected exactly one _isRedirecting declaration');

  const guardChecks = source.match(/if \(!_isRedirecting\)/g) ?? [];
  assert.ok(
    guardChecks.length >= 2,
    `expected the guard to gate at least 2 redirect paths (401 refresh-failure + 403/no-token), found ${guardChecks.length}`,
  );
});
