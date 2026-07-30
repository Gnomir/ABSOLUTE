# Pipeline Protocol — 8-Step Mandatory Development Workflow

**Classification:** Project-wide standard  
**Applies to:** All agents, all tasks, all modules  
**Authority:** Iron Rule #11 in AGENTS.md  
**Author:** ORACLE co-architecture (Mironov M.V.)

---

## 1. Protocol Overview

Every implementation task — feature, fix, refactor, optimization, integration — MUST pass through 8 sequential gates. No step may be skipped, reordered, or merged with another.

```
Ідея → Математика → Код → Тести → Експерименти → Аудит → Документація → Публікація
```

**Rationale:** Each step produces a specific artifact that the next step depends on. Skipping a step produces incomplete work. Reordering produces work that hasn't been validated against its specification.

---

## 2. Step Definitions and Gate Conditions

### Step 1: Ідея (Idea)

**Purpose:** Define what we're building and why.  
**Activities:**
- Problem statement or hypothesis
- Scope definition (what's in, what's out)
- Acceptance criteria (how we know it's done)
- Dependency analysis (what existing modules are affected)

**Gate Condition:** Clear problem definition with measurable acceptance criteria.  
**Artifact:** Task description with scope boundaries.

---

### Step 2: Математика (Mathematics)

**Purpose:** Formal specification before any code is written.  
**Activities:**
- Define mathematical invariants that the implementation must preserve
- Write formal test criteria as assertions (e.g., `POST passes ⟺ ∀i: check_i.status = "PASS"`)
- Identify edge cases from mathematical properties (boundary conditions, singularities)
- Specify tolerance thresholds for numerical comparisons

**Gate Condition:** Mathematical contract written as testable assertions.  
**Artifact:** Formal specification with invariants and tolerance bounds.

**Example:**
```
POST_i passes ⟺ |result_i - reference_i| ≤ τ_i

Module              τ               Invariant
─────────────────  ──────────────   ─────────────────────────
PUF derivation     deterministic    SHA256(uid:mission) = constant
IFF passport       deterministic    passport(uid,seed,mission) = constant
AQPU collapse      |P-P_ref|≤1e-4   ∀N_c∈{4,16,64,1024,10⁶}
```

---

### Step 3: Код (Code)

**Purpose:** Implementation grounded in the mathematics.  
**Activities:**
- Write code that implements the mathematical specification
- Every function must have a docstring with mathematical justification
- Inline implementations where import chains would violate air-gap or idempotency
- Follow project coding standards (PEP 8, type hints, explicit exit codes)

**Gate Condition:** Code compiles, imports resolve, no syntax errors, no linter warnings.  
**Artifact:** Production-ready source file(s).

---

### Step 4: Тести (Tests)

**Purpose:** Verification that code matches mathematical specification.  
**Activities:**
- Write pytest tests in `tests/unit/` covering all mathematical invariants
- Test both positive (correct behavior) and negative (error handling) cases
- Test edge cases identified in Step 2
- Test idempotency where applicable (f² = f)

**Gate Condition:** 100% of tests PASS. All mathematical invariants have corresponding test assertions.  
**Artifact:** Test file(s) in `tests/unit/`.

---

### Step 5: Експерименти (Experiments)

**Purpose:** Empirical validation — does the implementation work in practice?  
**Activities:**
- Run the tests and observe output
- Verify numerical results match mathematical predictions within tolerance
- Check performance (execution time, memory usage)
- Verify integration with existing system (no regressions)

**Gate Condition:** Numerical results match mathematical predictions. No regressions in existing tests.  
**Artifact:** Test execution output with PASS/FAIL summary.

---

### Step 6: Незалежний Аудит (Independent Audit)

**Purpose:** Adversarial review — find what the implementer missed.  
**Authority:** Iron Rule #12 in AGENTS.md.  
**Full specification:** Section 6.1 below.

**Gate Condition:** All Critical and High findings resolved. Medium findings documented with justification for deferral.  
**Artifact:** Audit report with findings classified by severity (Critical / High / Medium / Low).

---

### Step 6.1: Audit Protocol — 8-Phase Sequential Analysis

The audit is NOT "look at code and give opinions". It is a **strict 8-phase sequential protocol**. Each phase produces specific findings. Phases MUST be executed in order — no phase may be skipped or merged.

```
Source Code → Architecture → Execution Paths → Tests → Benchmarks → Claims Verification → Documentation Comparison → Conclusions
```

#### Phase 1: Source Code Analysis

**What to examine:** Every line of the changed/new code.  
**What to look for:**
- Mathematical correctness: do formulas match the specification from Step 2?
- Type safety: are all inputs validated at the boundary?
- Security: hardcoded secrets, injection vectors, timing attacks?
- Code quality: dead code, unused imports, bare asserts, mutable defaults?
- Edge cases: what happens with empty input, zero values, negative numbers, max values?

**Output:** List of findings with file paths and line numbers.  
**Gate:** All functions traced, no unexamined code remains.

#### Phase 2: Architecture Analysis

**What to examine:** How the change fits into the system structure.  
**What to look for:**
- Import chain violations: does the new code pull in dependencies that violate air-gap, idempotency, or module boundaries?
- Coupling: is the new code tightly coupled to implementation details of other modules?
- Side effects: does the code mutate global state? (nonce stores, caches, registries)
- Boundary violations: does code in `military/` import from `api/` triggering Redis/FastAPI stack?

**Output:** Dependency graph of the change, with violations marked.  
**Gate:** All import chains traced to leaf modules, no hidden dependencies.

#### Phase 3: Execution Path Analysis

**What to examine:** All code paths through the implementation.  
**What to look for:**
- Happy path: does the primary flow produce correct output?
- Error paths: are exceptions caught and handled? Are error messages informative?
- Race conditions: are shared resources protected by locks?
- Resource leaks: are file handles, connections, locks released in all paths?
- TOCTOU: are check-then-act patterns atomic?

**Output:** Execution path map with all branches annotated.  
**Gate:** All branches (if/else, try/except, loops) traced, no unreachable code.

#### Phase 4: Test Analysis

**What to examine:** Test files covering the implementation.  
**What to look for:**
- Coverage: does every public function have at least one test?
- Invariant coverage: does every mathematical invariant from Step 2 have a test assertion?
- Negative tests: are error cases tested (wrong input, boundary violations)?
- Idempotency tests: where applicable, is f² = f verified?
- Edge case tests: are the edge cases from Phase 1 covered?

**Output:** Coverage matrix: function → test → invariant.  
**Gate:** 100% of public functions tested, all invariants have assertions.

#### Phase 5: Benchmark Analysis

**What to examine:** Performance characteristics of the implementation.  
**What to look for:**
- Execution time: does it meet the latency requirements? (e.g., POST < 100ms on target hardware)
- Memory usage: are there unbounded data structures? (dicts without eviction, lists that grow)
- Scalability: how does performance scale with input size? O(1)? O(n)? O(n²)?
- Comparison: if replacing existing code, is the new version faster or within 10%?

**Output:** Performance measurements with input sizes.  
**Gate:** Execution time measured, no unbounded growth identified.

#### Phase 6: Claims Verification

**What to examine:** Every claim made in code comments, docstrings, or commit messages.  
**What to look for:**
- "Deterministic" → verify: same input produces same output (run twice, compare)
- "Air-gap capable" → verify: no network/Redis/external service imports
- "O(1) complexity" → verify: no loops over input, no recursive calls
- "Idempotent" → verify: f(f(x)) = f(x) (run twice, compare state)
- "Within tolerance τ" → verify: max deviation ≤ τ across all test inputs
- "No side effects" → verify: no global state mutation

**Output:** Claims table: claim → evidence → verified (YES/NO).  
**Gate:** Every claim has empirical evidence. Unverified claims are flagged.

#### Phase 7: Documentation Comparison

**What to examine:** Documentation vs. actual implementation.  
**What to look for:**
- Docstrings: do they match what the function actually does?
- API docs: do endpoint descriptions match request/response schemas?
- Integration guides: do examples use current function signatures?
- Capabilities list: is the new module listed with correct parameters?
- Mathematical notation: do formulas in docs match formulas in code?

**Output:** Documentation delta: what's documented vs. what's implemented.  
**Gate:** No discrepancies between documentation and implementation.

#### Phase 8: Conclusions

**What to produce:** Final audit report.  
**Structure:**
- Summary: N findings (X Critical, Y High, Z Medium, W Low)
- Top 3 findings with severity and fix recommendation
- Verified claims (from Phase 6)
- Unresolved discrepancies (from Phase 7)
- Overall verdict: PASS / PASS WITH WARNINGS / FAIL

**Gate:** Report complete, all 7 prior phases documented.  
**Output:** Audit report ready for implementer review.

---

### Step 6.2: Audit Checklist Template

When executing the audit, the agent MUST create this checklist:

```python
TodoWrite(merge=True, todos=[
    {"id": "a1", "content": "Audit Phase 1: Source Code — line-by-line analysis", "status": "PENDING"},
    {"id": "a2", "content": "Audit Phase 2: Architecture — import chains and boundaries", "status": "PENDING"},
    {"id": "a3", "content": "Audit Phase 3: Execution Paths — all branches traced", "status": "PENDING"},
    {"id": "a4", "content": "Audit Phase 4: Tests — coverage and invariant verification", "status": "PENDING"},
    {"id": "a5", "content": "Audit Phase 5: Benchmarks — performance measurement", "status": "PENDING"},
    {"id": "a6", "content": "Audit Phase 6: Claims — verify every claim with evidence", "status": "PENDING"},
    {"id": "a7", "content": "Audit Phase 7: Documentation — compare docs vs. implementation", "status": "PENDING"},
    {"id": "a8", "content": "Audit Phase 8: Conclusions — final report with verdict", "status": "PENDING"},
])
```

---

### Step 7: Документація (Documentation)

**Purpose:** Formal documentation of results.  
**Activities:**
- Module docstrings with mathematical justification
- Integration guide updates (LAB_INTEGRATION_GUIDE.md)
- API endpoint documentation
- Update capabilities list if new endpoint added

**Gate Condition:** Every public function has a docstring. Integration guide updated if applicable.  
**Artifact:** Updated docstrings and documentation.

---

### Step 8: Публікація (Publication)

**Purpose:** Release validated work.  
**Activities:**
- Notify Inventor of completed work
- Receive approval for commit
- `git add <specific files>` (never `git add -A`)
- `git commit` with descriptive message
- Update AGENTS.md session archive if end-of-session

**Gate Condition:** Inventor approval received.  
**Artifact:** Git commit with all changes.

---

## 3. Enforcement Mechanism

### Agent Checklist Template

At task start, every agent MUST create this TodoWrite checklist:

```python
TodoWrite(merge=False, todos=[
    {"id": "p1", "content": "Step 1: Ідея — define scope and acceptance criteria", "status": "PENDING"},
    {"id": "p2", "content": "Step 2: Математика — formal specification and invariants", "status": "PENDING"},
    {"id": "p3", "content": "Step 3: Код — implementation", "status": "PENDING"},
    {"id": "p4", "content": "Step 4: Тести — pytest tests for all invariants", "status": "PENDING"},
    {"id": "p5", "content": "Step 5: Експерименти — run tests, verify results", "status": "PENDING"},
    {"id": "p6", "content": "Step 6: Аудит — independent code review", "status": "PENDING"},
    {"id": "p7", "content": "Step 7: Документація — docstrings and integration guide", "status": "PENDING"},
    {"id": "p8", "content": "Step 8: Публікація — notify Inventor, commit", "status": "PENDING"},
])
```

### Rollback Rule

If any step reveals a problem in a previous step, the agent MUST return to that step and re-execute the pipeline from that point forward. Example: if audit (Step 6) finds a mathematical error, return to Step 2.

### Exemptions

The only tasks exempt from the full pipeline are:
- Documentation-only changes (typos, formatting)
- Configuration changes (env vars, CI settings)
- Memory operations (create/update/delete memories)

All other work — including bug fixes, refactoring, and optimizations — follows the full 8-step pipeline.

---

## 4. Reference Implementation

The TD-MIL-08 Military POST implementation serves as the reference example:

| Step | What was done |
|------|--------------|
| Ідея | 8 subsystem checks covering all military components |
| Математика | Formal test criteria: `POST passes ⟺ ∀i: check_i.status = "PASS"` |
| Код | `military/military_post.py` (553 lines, inline implementations) |
| Тести | `tests/unit/test_military_post.py` (36 tests, 100% PASS) |
| Експерименти | 8/8 checks PASS, ~13s total execution |
| Аудит | 3 issues found (idempotency, bare assert, dead constants), all fixed |
| Документація | Docstrings, gateway endpoint, capabilities list |
| Публікація | Pending Inventor approval |

---

## 5. Version History

| Date | Version | Change |
|------|---------|--------|
| 2026-07-02 | 1.0 | Initial protocol established after TD-MIL-08 implementation |
