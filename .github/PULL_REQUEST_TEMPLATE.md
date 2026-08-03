## Summary

<!-- 1-2 sentence description of what this PR does -->

## Type

- [ ] Bug fix (correctness, security, performance)
- [ ] Feature (new module, endpoint, SDK method)
- [ ] Refactor (no behavior change)
- [ ] Documentation (docs, docstrings, ADR)
- [ ] Test (new tests, test fixes)
- [ ] CI/CD (workflow, SAST, deployment)

## Changes

<!-- List the files changed and what was modified -->

## Testing

<!-- How was this tested? Include commands run and results -->

```powershell
# Example:
$env:PYTHONIOENCODING = "utf-8"
& $py -m pytest tests/ -v --tb=short
```

## Checklist

### Code Quality
- [ ] No unused imports or variables (Ruff passes: `ruff check .`)
- [ ] No security anti-patterns (Bandit passes on changed files)
- [ ] All new functions have type hints and docstrings
- [ ] In-memory stores have `# TODO Phase B: migrate to PostgreSQL via Alembic` (Iron Rule 7)

### Documentation Accuracy (TD-MIL audit prevention)
- [ ] **All docstrings match actual implementation** — no claims about features that don't exist
- [ ] **Mathematical formulas in docstrings match code** — verify variable names, operators, bounds
- [ ] **Algorithm descriptions match code** — if docstring says "AES-CTR", code uses AES-CTR (not XOR)
- [ ] **Integration claims are accurate** — if docstring says "integrates with X", code actually calls X
- [ ] **Parameter descriptions match signatures** — no phantom parameters, no missing parameters

### Security (if touching military/security/)
- [ ] No homegrown crypto (see ADR-001: Crypto Policy)
- [ ] Salt/nonce preserved for key derivation (not discarded)
- [ ] HMAC verification uses `hmac.compare_digest()` (timing-safe)
- [ ] ZeroTrust integration tested (not just documented)

### Tests
- [ ] New code has corresponding tests (Iron Rule 3: Registered = Tested)
- [ ] All invariants have dedicated test cases
- [ ] Edge cases covered (empty input, boundary values, error paths)
- [ ] Full test suite passes with zero regressions

### SDK Parity (if adding new Python SDK method)
- [ ] Synced to all 19 language SDKs (Iron Rule 2)
- [ ] OpenAPI spec updated

## Evidence Grade

<!-- Per the binding engineering analysis protocol -->
- [ ] Conclusions graded by evidence strength (A/B/C/D/E)
- [ ] Contradictions between code/tests/docs surfaced
- [ ] False-positive risks explicitly stated
