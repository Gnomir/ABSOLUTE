"""
Deploy AQOE components to a Pipeline Pilot server.

Usage:
    python install_components.py --server https://pp-server:9944 --user admin --password secret

The script uploads all component files to the PP server's component library
via the Pipeline Pilot REST API and registers the AQOE package.
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import sys
import urllib.request
import urllib.error

PP_COMPONENT_DIR = "/api/2.0/components"
COMPONENT_FILES = [
    "aqoe_http.py",
    "AQOE_Health.py",
    "AQOE_Health.xml",
    "AQOE_Screen.py",
    "AQOE_Screen.xml",
    "AQOE_ADMET.py",
    "AQOE_ADMET.xml",
    "AQOE_Compute.py",
    "AQOE_Compute.xml",
    "package.xml",
]


def _auth_header(user: str, password: str) -> str:
    token = base64.b64encode(f"{user}:{password}".encode()).decode()
    return f"Basic {token}"


def _upload_file(server: str, auth: str, filename: str, content: bytes) -> bool:
    url = server.rstrip("/") + PP_COMPONENT_DIR + "/" + filename
    req = urllib.request.Request(
        url,
        data=content,
        headers={
            "Authorization": auth,
            "Content-Type": "application/octet-stream",
        },
        method="PUT",
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            ok = resp.status in (200, 201, 204)
            print(f"  {'OK' if ok else 'WARN'} [{resp.status}]  {filename}")
            return ok
    except urllib.error.HTTPError as e:
        print(f"  ERR [{e.code}]  {filename}: {e.reason}")
        return False
    except Exception as exc:
        print(f"  ERR [0]  {filename}: {exc}")
        return False


def _check_health(server: str, auth: str) -> bool:
    url = server.rstrip("/") + "/api/2.0/health"
    req = urllib.request.Request(url, headers={"Authorization": auth})
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status == 200
    except Exception:
        return False


def main() -> None:
    parser = argparse.ArgumentParser(description="Deploy AQOE components to Pipeline Pilot")
    parser.add_argument("--server",   required=True, help="PP server URL, e.g. https://pp-server:9944")
    parser.add_argument("--user",     required=True, help="PP admin username")
    parser.add_argument("--password", required=True, help="PP admin password")
    parser.add_argument("--dry-run",  action="store_true", help="List files without uploading")
    args = parser.parse_args()

    auth = _auth_header(args.user, args.password)
    base_dir = os.path.dirname(os.path.abspath(__file__))

    print(f"AQOE Pipeline Pilot Installer v1.0.0")
    print(f"Server: {args.server}")
    print()

    if args.dry_run:
        print("DRY RUN — files that would be uploaded:")
        for fname in COMPONENT_FILES:
            fpath = os.path.join(base_dir, fname)
            exists = "OK" if os.path.isfile(fpath) else "MISSING"
            print(f"  [{exists}]  {fname}")
        return

    print("Checking PP server health…")
    if not _check_health(args.server, auth):
        print("ERROR: Cannot reach Pipeline Pilot server. Check URL and credentials.")
        sys.exit(1)
    print("Server OK.\n")

    print("Uploading components:")
    failed = 0
    for fname in COMPONENT_FILES:
        fpath = os.path.join(base_dir, fname)
        if not os.path.isfile(fpath):
            print(f"  SKIP [missing]  {fname}")
            continue
        with open(fpath, "rb") as f:
            content = f.read()
        if not _upload_file(args.server, auth, fname, content):
            failed += 1

    print()
    if failed == 0:
        print(f"All {len(COMPONENT_FILES)} files deployed successfully.")
        print("Restart the Pipeline Pilot server to activate the AQOE components.")
    else:
        print(f"WARNING: {failed} file(s) failed to upload. Check server logs.")
        sys.exit(1)


if __name__ == "__main__":
    main()
