"""
A.B.S.O.L.U.T.E. License Server - Database Browser
View and verify local database contents
"""
import sqlite3
import os
import json

DB_PATH = os.path.join(
    os.path.dirname(__file__),
    '..',
    'data',
    'license_server.db'
)


def print_header(title):
    """Print formatted header"""
    print("\n" + "=" * 70)
    print(f"  {title}")
    print("=" * 70)


def print_table(headers, rows):
    """Print formatted table"""
    # Calculate column widths
    widths = [len(h) for h in headers]
    for row in rows:
        for i, val in enumerate(row):
            widths[i] = max(widths[i], len(str(val)))

    # Print headers
    header_line = " | ".join(
        h.ljust(widths[i]) for i, h in enumerate(headers)
    )
    print(header_line)
    print("-" * len(header_line))

    # Print rows
    for row in rows:
        row_line = " | ".join(
            str(val).ljust(widths[i]) for i, val in enumerate(row)
        )
        print(row_line)


def view_licenses():
    """View all licenses"""
    print_header("LICENSES")

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute("""
        SELECT license_key, tier, status, customer_email,
               customer_name, expires_at, fraud_score
        FROM licenses
        ORDER BY created_at DESC
    """)

    rows = cursor.fetchall()
    headers = [
        "License Key", "Tier", "Status", "Email",
        "Name", "Expires", "Fraud Score"
    ]

    print_table(headers, rows)
    print(f"\nTotal: {len(rows)} licenses")

    conn.close()


def view_hardware_fingerprints():
    """View hardware fingerprints"""
    print_header("HARDWARE FINGERPRINTS")

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute("""
        SELECT SUBSTR(hf.fingerprint_hash, 1, 16) || '...' as fp,
               l.license_key,
               hf.cpu_id,
               hf.cpu_cores,
               hf.ram_amount_mb,
               hf.os_version,
               hf.is_trusted
        FROM hardware_fingerprints hf
        JOIN licenses l ON hf.license_id = l.id
    """)

    rows = cursor.fetchall()
    headers = [
        "Fingerprint", "License", "CPU ID",
        "Cores", "RAM (MB)", "OS", "Trusted"
    ]

    print_table(headers, rows)
    print(f"\nTotal: {len(rows)} fingerprints")

    conn.close()


def view_api_keys():
    """View API keys (masked)"""
    print_header("API KEYS (Masked)")

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute("""
        SELECT SUBSTR(key, 1, 10) || '...' as masked_key,
               owner_email,
               role,
               is_active,
               created_at
        FROM api_keys
    """)

    rows = cursor.fetchall()
    headers = [
        "API Key (masked)", "Owner", "Role",
        "Active", "Created"
    ]

    print_table(headers, rows)
    print(f"\nTotal: {len(rows)} API keys")

    conn.close()


def view_sessions():
    """View active sessions"""
    print_header("ACTIVE SESSIONS")

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute("""
        SELECT SUBSTR(s.session_token, 1, 20) || '...' as token,
               l.license_key,
               s.ip_address,
               s.expires_at,
               s.is_active
        FROM sessions s
        JOIN licenses l ON s.license_id = l.id
        WHERE s.is_active = 1
    """)

    rows = cursor.fetchall()
    headers = [
        "Session Token", "License", "IP Address",
        "Expires", "Active"
    ]

    print_table(headers, rows)
    print(f"\nTotal: {len(rows)} active sessions")

    conn.close()


def view_statistics():
    """View database statistics"""
    print_header("DATABASE STATISTICS")

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    # SECURITY: Table names are hardcoded whitelist (NOT user input)
    # This is SAFE - no SQL injection possible
    stats = [
        ("Licenses", "licenses"),
        ("Validation Logs", "validation_logs"),
        ("Hardware Fingerprints", "hardware_fingerprints"),
        ("Threat Events", "threat_events"),
        ("Blockchain Transactions", "blockchain_transactions"),
        ("Sessions", "sessions"),
        ("API Keys", "api_keys"),
    ]

    print(f"{'Table':<30} {'Rows':>10}")
    print("-" * 42)

    for label, table in stats:
        cursor.execute(f"SELECT COUNT(*) FROM {table}")
        count = cursor.fetchone()[0]
        print(f"{label:<30} {count:>10}")

    # Total database size
    db_size = os.path.getsize(DB_PATH)
    size_mb = db_size / (1024 * 1024)

    print("-" * 42)
    print(f"{'Database Size':<30} {size_mb:>9.2f} MB")

    conn.close()


def main():
    """Main browser function"""

    print("=" * 70)
    print("  A.B.S.O.L.U.T.E. LICENSE SERVER - DATABASE BROWSER")
    print("=" * 70)

    if not os.path.exists(DB_PATH):
        print(f"\n❌ Database not found: {DB_PATH}")
        print("   Run: python license_server/setup_local_db.py")
        return

    while True:
        print("\n--- Menu ---")
        print("1. View Licenses")
        print("2. View Hardware Fingerprints")
        print("3. View API Keys")
        print("4. View Sessions")
        print("5. View Statistics")
        print("6. View All")
        print("0. Exit")

        choice = input("\nSelect option (0-6): ").strip()

        if choice == "0":
            print("\n👋 Goodbye!")
            break
        elif choice == "1":
            view_licenses()
        elif choice == "2":
            view_hardware_fingerprints()
        elif choice == "3":
            view_api_keys()
        elif choice == "4":
            view_sessions()
        elif choice == "5":
            view_statistics()
        elif choice == "6":
            view_licenses()
            view_hardware_fingerprints()
            view_api_keys()
            view_sessions()
            view_statistics()
        else:
            print("❌ Invalid option")


if __name__ == "__main__":
    # If run with --all argument, show everything
    import sys
    if "--all" in sys.argv:
        view_licenses()
        view_hardware_fingerprints()
        view_api_keys()
        view_sessions()
        view_statistics()
    else:
        main()
