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

test('extractApiError: network error (no response) falls back to err.message', () => {
  const err = { message: 'Network Error' };
  assert.equal(extractApiError(err, 'fallback'), 'Network Error');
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
