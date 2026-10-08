#!/usr/bin/env python3
"""
A.B.S.O.L.U.T.E. Secret Key Rotation Script

Generates production-grade cryptographic secrets and updates .env file.

SAFETY RULES:
  - By default, NEVER overwrites keys that already have values.
  - Use --force to rotate keys on an existing deployment.
  - --force in production logs all active sessions out immediately.

Usage:
    python scripts/rotate_secrets.py              # initial setup only
    python scripts/rotate_secrets.py --force      # rotate existing keys (logs everyone out)
    python scripts/rotate_secrets.py --dry-run    # preview without writing

Author: Chief Architect (for Inventor Mironov Mykhailo Viktorovych)
Security: CRITICAL
"""

import argparse
import os
import secrets
import string
from pathlib import Path
from datetime import datetime


# Keys that MUST NOT be overwritten unless --force is given.
# Overwriting these in production invalidates all active sessions.
_SESSION_CRITICAL_KEYS = {
    "JWT_SECRET_KEY",
    "CSRF_SECRET_KEY",
    "LICENSE_SECRET_KEY",
    "NEXTAUTH_SECRET",
    "INTER_SERVICE_SECRET",  # INT-03: rotating this logs out all in-flight holomisha calls
    "CREDENTIAL_ENCRYPTION_KEY",  # rotating this makes every stored BYOK key undecryptable
}

# Keys where changing them requires re-provisioning infra (DB, Redis).
_INFRA_CRITICAL_KEYS = {
    "DATABASE_URL",
    "REDIS_URL",
    "DB_PASSWORD",
    "REDIS_PASSWORD",
}


def _generate_secrets() -> dict:
    jwt_secret      = secrets.token_hex(64)
    license_secret  = secrets.token_hex(64)
    csrf_secret     = secrets.token_hex(64)
    nextauth_secret = secrets.token_urlsafe(64)

    # K-461 (04.10.2026, audit/findings/K.md): the old charset ('!@#$%^&*')
    # included '@', '#' and '%' -- all reserved/ambiguous inside a URI
    # authority component (DATABASE_URL / REDIS_URL embed this password
    # directly as user:PASSWORD@host). A generated password containing '@'
    # produces a URL with two '@' characters (e.g.
    # postgresql://user:pa@ss@host/db) that most parsers resolve by
    # splitting on the LAST '@' -- it happens to still work today, but it's
    # invalid per RFC 3986 and fragile across client libraries; '#' would
    # truncate the URL at the fragment delimiter, and '%' signals a
    # percent-escape that isn't valid unless followed by two hex digits.
    #
    # K-462 (04.10.2026) found a SECOND, independent hazard in the first
    # fix's own replacement charset: '$' is safe inside a URI authority but
    # dangerous inside the .env FILE this value is written to --
    # `docker compose config` performs shell-style ${VAR}/$VAR
    # interpolation on every value it reads from .env, so a generated
    # password containing e.g. "...$Il" gets silently treated as a
    # reference to an undefined variable named "Il" (confirmed live:
    # `docker compose --env-file .env.production -f docker-compose.prod.yml
    # config` printed `"Il" variable is not set` for exactly this reason).
    # Dropped '$' too -- restricted to punctuation safe in BOTH a URI
    # authority AND a raw .env value.
    _URL_SAFE_PUNCT = '!*_-'
    db_password = ''.join(
        secrets.choice(string.ascii_letters + string.digits + _URL_SAFE_PUNCT)
        for _ in range(24)
    )
    redis_password = ''.join(
        secrets.choice(string.ascii_letters + string.digits + _URL_SAFE_PUNCT)
        for _ in range(32)
    )

    inter_service_secret = secrets.token_hex(64)  # INT-03

    # AES-256 requires EXACTLY 32 bytes -- unlike the other secrets above,
    # which are only length-checked (>=32 chars), credential_vault.py
    # hex-decodes this and rejects anything that isn't exactly 32 bytes.
    # token_hex(32) -> 64 hex chars -> 32 bytes. Do not change to
    # token_hex(64) like the others.
    credential_encryption_key = secrets.token_hex(32)

    # K-461 (04.10.2026, audit/findings/K.md): this function never produced
    # GRAFANA_PASSWORD at all, despite scripts/check_production_ready.py
    # listing it as one of its 7 REQUIRED env vars and update_env_file()'s
    # own OPTIONAL section already expecting to write it -- running this
    # script start-to-finish left GRAFANA_PASSWORD permanently unset.
    grafana_password = ''.join(
        secrets.choice(string.ascii_letters + string.digits + _URL_SAFE_PUNCT)
        for _ in range(24)
    )

    return {
        'JWT_SECRET_KEY':          jwt_secret,
        'LICENSE_SECRET_KEY':      license_secret,
        'CSRF_SECRET_KEY':         csrf_secret,
        'NEXTAUTH_SECRET':         nextauth_secret,
        'INTER_SERVICE_SECRET':    inter_service_secret,  # INT-03
        'CREDENTIAL_ENCRYPTION_KEY': credential_encryption_key,
        'DB_PASSWORD':             db_password,
        'REDIS_PASSWORD':          redis_password,
        'GRAFANA_PASSWORD':        grafana_password,
        'DATABASE_URL': (
            f"postgresql://absolute_user:{db_password}@127.0.0.1:5432/absolute_production"
        ),
        'REDIS_URL': f"redis://:{redis_password}@localhost:6379/0",
    }


def _read_env(path: Path) -> dict:
    if not path.exists():
        return {}
    result = {}
    with open(path, encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith('#') and '=' in line:
                k, v = line.split('=', 1)
                result[k.strip()] = v.strip()
    return result


def update_env_file(
    new_secrets: dict,
    env_path: str,
    force: bool = False,
    dry_run: bool = False,
    allowed_origins: str = '',
) -> list[str]:
    """
    Merge new_secrets into env_path.

    Returns list of keys that were SKIPPED (already had values).
    Without --force, session-critical keys are never overwritten.
    """
    env_file = Path(env_path)
    existing = _read_env(env_file)

    if not env_file.exists():
        # Fresh file (e.g. a new .env.production): seed non-secret
        # APPLICATION-tier defaults (ABSOLUTE_ENV, API_HOST, API_PORT,
        # ENABLE_LICENSE_VALIDATION) from .env.example, which already
        # documents sane production values for them -- _generate_secrets()
        # deliberately never invents these (they're config, not secrets),
        # so without this seed a brand-new file would silently omit them.
        example = Path(env_path).parent / '.env.example'
        for k, v in _read_env(example).items():
            if k not in existing:
                existing[k] = v

    skipped = []
    final = dict(existing)

    for key, value in new_secrets.items():
        if key in existing and existing[key]:
            if not force:
                skipped.append(key)
                continue  # preserve existing value
        final[key] = value

    if allowed_origins:
        # An explicit --allowed-origins always wins -- including over a
        # generic seeded placeholder from .env.example (see the seed step
        # above), which is not a real "existing configured value" in the
        # sense the --force gate above is protecting.
        final['ALLOWED_ORIGINS'] = allowed_origins

    if dry_run:
        print(f"\n[DRY RUN] Would write to {env_file.absolute()}")
        for k in new_secrets:
            status = "SKIP (existing)" if k in skipped else "WRITE"
            print(f"  {status:20s} {k}")
        return skipped

    with open(env_file, 'w', encoding='utf-8') as f:
        now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        f.write(f"# A.B.S.O.L.U.T.E. Production Environment\n")
        f.write(f"# Generated: {now}\n")
        f.write(f"# SECURITY: Never commit this file to git!\n\n")

        sections = {
            "CORE SECRETS":  ["JWT_SECRET_KEY", "LICENSE_SECRET_KEY", "CSRF_SECRET_KEY",
                               "CREDENTIAL_ENCRYPTION_KEY"],
            "DATABASE":      ["DATABASE_URL", "DB_PASSWORD"],
            "REDIS":         ["REDIS_URL", "REDIS_PASSWORD"],
            "APPLICATION":   ["ABSOLUTE_ENV", "API_HOST", "API_PORT",
                               "ENABLE_LICENSE_VALIDATION", "ALLOWED_ORIGINS"],
            "OPTIONAL":      ["TWILIO_ACCOUNT_SID", "TWILIO_AUTH_TOKEN",
                               "SENDGRID_API_KEY", "TELEGRAM_BOT_TOKEN",
                               "POLYGON_RPC_URL", "GRAFANA_PASSWORD"],
        }
        written = set()
        for section, keys in sections.items():
            f.write(f"# === {section} ===\n")
            for k in keys:
                if k in final:
                    f.write(f"{k}={final[k]}\n")
                    written.add(k)
            f.write("\n")

        # Write any remaining keys not in sections
        extras = {k: v for k, v in final.items() if k not in written}
        if extras:
            f.write("# === OTHER ===\n")
            for k, v in extras.items():
                f.write(f"{k}={v}\n")

    print(f"✅ Updated {env_file.absolute()}")
    return skipped


def update_web_env(
    new_secrets: dict,
    env_path: str,
    force: bool = False,
    dry_run: bool = False,
) -> list[str]:
    web_env = Path(env_path)
    web_env.parent.mkdir(parents=True, exist_ok=True)
    existing = _read_env(web_env)

    skipped = []
    final = dict(existing)
    web_keys = {
        'NEXTAUTH_SECRET':     new_secrets['NEXTAUTH_SECRET'],
        'JWT_SECRET_KEY':      new_secrets['JWT_SECRET_KEY'],
        'LICENSE_SECRET_KEY':  new_secrets['LICENSE_SECRET_KEY'],
    }
    for key, value in web_keys.items():
        if key in existing and existing[key] and not force:
            skipped.append(key)
        else:
            final[key] = value

    if dry_run:
        print(f"\n[DRY RUN] Would write to {web_env.absolute()}")
        return skipped

    with open(web_env, 'w', encoding='utf-8') as f:
        now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        f.write(f"# A.B.S.O.L.U.T.E. Web Platform Environment\n")
        f.write(f"# Generated: {now}\n\n")
        f.write("NEXT_PUBLIC_API_URL=http://localhost:8000\n")
        f.write("NEXT_PUBLIC_LICENSE_SERVER_URL=http://localhost:8001\n")
        f.write(f"NEXTAUTH_SECRET={final.get('NEXTAUTH_SECRET', '')}\n")
        # 2026-08-09: web-platform moved off :3000 to :3001 when medicine-portal
        # became the public frontend (see docker-compose.yml's `web` service).
        f.write("NEXTAUTH_URL=http://localhost:3001\n\n")
        f.write(f"JWT_SECRET_KEY={final.get('JWT_SECRET_KEY', '')}\n")
        f.write(f"LICENSE_SECRET_KEY={final.get('LICENSE_SECRET_KEY', '')}\n\n")
        f.write("REDIS_URL=redis://localhost:6379\n\n")
        f.write("TWILIO_ACCOUNT_SID=\nTWILIO_AUTH_TOKEN=\nTWILIO_PHONE_NUMBER=\n\n")
        f.write("SENDGRID_API_KEY=\n")

    print(f"✅ Updated {web_env.absolute()}")
    return skipped


def main():
    parser = argparse.ArgumentParser(
        description="A.B.S.O.L.U.T.E. secret key rotation"
    )
    parser.add_argument(
        '--force',
        action='store_true',
        help=(
            'Overwrite existing keys. '
            'WARNING: rotates JWT_SECRET_KEY → logs ALL users out immediately.'
        ),
    )
    parser.add_argument(
        '--dry-run',
        action='store_true',
        help='Preview changes without writing any files.',
    )
    parser.add_argument(
        '--env-path',
        default='.env',
        help=(
            "Target env file. Defaults to '.env' -- the same file "
            "docker-compose.yml / docker-compose.prod.yml both auto-load "
            "for variable substitution, so this default is safe ONLY when "
            "no dev stack is currently relying on the existing .env. Pass "
            "--env-path .env.production (already in .gitignore) to "
            "generate a separate production template without touching a "
            "live dev .env."
        ),
    )
    parser.add_argument(
        '--allowed-origins',
        default='',
        help=(
            "ALLOWED_ORIGINS value to write (e.g. https://your-domain.com). "
            "Not a secret -- never auto-generated. If omitted and no domain "
            "is known yet, pass an explicit placeholder like "
            "https://REPLACE-WITH-YOUR-DOMAIN so the file is grep-able for "
            "unfinished setup before a real deploy."
        ),
    )
    args = parser.parse_args()

    is_production = os.getenv('ABSOLUTE_ENV', '').lower() == 'production'

    print("=" * 70)
    print("A.B.S.O.L.U.T.E. Secret Key Rotation")
    print("=" * 70)

    if args.force and is_production:
        print()
        print("⚠️  WARNING: --force on PRODUCTION")
        print("   Rotating JWT_SECRET_KEY will IMMEDIATELY invalidate")
        print("   ALL active user sessions and refresh tokens.")
        print("   Users will be logged out mid-computation.")
        print()
        confirm = input("Type 'ROTATE PRODUCTION SECRETS' to confirm: ")
        if confirm != 'ROTATE PRODUCTION SECRETS':
            print("❌ Aborted.")
            return
    elif is_production and not args.force:
        print()
        print("ℹ️  Production mode detected. Running in safe mode.")
        print("   Existing keys will NOT be overwritten.")
        print("   Use --force to rotate keys (will log all users out).")
        print()

    new_secrets = _generate_secrets()

    # Show what will be generated
    print("\nGenerated secrets:")
    print("-" * 70)
    for k, v in new_secrets.items():
        if 'URL' not in k:
            print(f"  {k:30s} {v[:16]}... ({len(v)*4} bits)")
    print("-" * 70)

    skipped_env = update_env_file(
        new_secrets, env_path=args.env_path, force=args.force,
        dry_run=args.dry_run, allowed_origins=args.allowed_origins,
    )
    # K-461 (04.10.2026): this used to always target the hardcoded
    # 'web-platform/.env.local' regardless of --env-path, so a run aimed
    # at .env.production silently overwrote the *local-dev* web secrets
    # with production values instead -- Next.js's own convention
    # (web-platform/.env.production.local, already reserved in .gitignore)
    # is the correct target whenever --env-path points away from the plain
    # dev '.env'.
    web_env_path = (
        'web-platform/.env.local' if args.env_path == '.env'
        else 'web-platform/.env.production.local'
    )
    skipped_web = update_web_env(
        new_secrets, env_path=web_env_path, force=args.force, dry_run=args.dry_run
    )

    all_skipped = set(skipped_env + skipped_web)
    if all_skipped:
        print()
        print(f"ℹ️  Preserved {len(all_skipped)} existing key(s) "
              f"(use --force to overwrite):")
        for k in sorted(all_skipped):
            tag = " ← logs all users out" if k in _SESSION_CRITICAL_KEYS else ""
            print(f"   • {k}{tag}")

    if not args.dry_run:
        print()
        print("=" * 70)
        print("⚠️  SECURITY REMINDERS:")
        print("   1. chmod 600 .env")
        print("   2. Never commit .env to git")
        print("   3. Store encrypted backup offsite")
        print("   4. Rotate every 90 days with --force during maintenance window")
        print("=" * 70)
        print("✅ Done.")


if __name__ == "__main__":
    main()
