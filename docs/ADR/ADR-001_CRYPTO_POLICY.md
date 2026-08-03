# ADR-001: Cryptography Policy — Ban on Homegrown Cipher Implementations

**Status:** Accepted  
**Date:** 2026-07-01  
**Author:** ORACLE co-architecture (Mironov M.V.)  
**Supersedes:** None  
**Classification:** INTERNAL

---

## Context

The TD-MIL independent audit (2026-07-01) identified a critical vulnerability in `military/security/encryption.py`:

- The stdlib fallback cipher claimed "AES-CTR via hashlib" in documentation but implemented a **XOR stream cipher with a 32-byte repeating key**.
- This cipher was trivially breakable: plaintexts > 32 bytes exposed key repetition at period 32.
- The `from_password()` function discarded the salt, making cross-session decryption impossible.

These defects represent a class of risk: **homegrown cryptographic implementations that appear secure in documentation but contain fundamental vulnerabilities in code**.

## Decision

**All cryptographic operations in A.B.S.O.L.U.T.E. MUST use industry-standard, audited libraries.**

### Approved Libraries (whitelist)

| Use Case | Approved Library | Python Package |
|----------|-----------------|----------------|
| Symmetric encryption (at rest) | Fernet | `cryptography` |
| Symmetric encryption (transport) | AES-256-GCM | `cryptography.hazmat` |
| Key derivation | PBKDF2 / Argon2 | `hashlib` / `argon2-cffi` |
| HMAC | HMAC-SHA256 | `hmac` (stdlib) |
| Hashing | SHA-256 / SHA-3 | `hashlib` (stdlib) |
| Digital signatures | Ed25519 | `cryptography` |
| Random generation | CSPRNG | `secrets` / `os.urandom` |

### Forbidden Practices (blacklist)

1. **NO custom XOR-based cipher implementations** — even with HMAC authentication.
2. **NO custom stream cipher constructions** using `hashlib` or `random`.
3. **NO manual key scheduling** — use PBKDF2, Argon2, or HKDF.
4. **NO homegrown block cipher modes** — use GCM, CTR, or CBC via `cryptography`.
5. **NO documentation claiming AES/DES/3DES** unless using the actual algorithm via an approved library.

### Stdlib Fallback Policy

For air-gap/embedded environments where `cryptography` cannot be installed:

- **Allowed:** `hashlib` for key derivation (PBKDF2) and HMAC.
- **Allowed:** `os.urandom` / `secrets` for random generation.
- **Forbidden:** Using `hashlib` to construct encryption keystreams.
- **Required:** Log a prominent warning: `"CRYPTO FALLBACK: stdlib-only mode — install 'cryptography' for production-grade encryption"`.

### Migration Path

The stdlib fallback in `encryption.py` has been remediated to use SHAKE-256 (an extendable-output function) for keystream expansion. This is an interim solution. Future deployments MUST:

1. Install `cryptography` library (available on all target platforms).
2. Remove the stdlib fallback code path entirely.
3. Fail loudly if `cryptography` is not available.

## Enforcement

- **CI/CD:** Bandit SAST scans `military/security/`, `core/`, `api/` on every PR.
- **Code Review:** Any PR introducing `XOR`, `^=`, or custom cipher logic in security modules requires explicit approval from the Technical Director.
- **Documentation Audit:** Docstrings claiming specific algorithms (AES, DES, etc.) must be verified against the actual implementation.

## Consequences

- **Positive:** Eliminates the risk of homegrown crypto vulnerabilities.
- **Positive:** Simplifies security auditing — only need to verify library usage, not algorithm correctness.
- **Negative:** Adds `cryptography` as a required dependency for production deployments.
- **Negative:** Air-gap environments need explicit package installation steps.

## References

- [NIST SP 800-175B](https://csrc.nist.gov/publications/detail/sp/800-175b/rev-1/final) — Guideline for Using Cryptographic Standards
- [OWASP Cryptographic Storage](https://owasp.org/www-project-web-security-testing-guide/latest/4-Web_Application_Security_Testing/09-Testing_for_Weak_Cryptography/)
- TD-MIL Independent Audit Report (2026-07-01) — Findings C1, C2
