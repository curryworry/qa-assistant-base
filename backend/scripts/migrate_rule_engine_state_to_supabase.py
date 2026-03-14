import json
import os
from pathlib import Path

import requests
from dotenv import load_dotenv


def _headers(service_key: str) -> dict[str, str]:
    return {
        "apikey": service_key,
        "Authorization": f"Bearer {service_key}",
        "Content-Type": "application/json",
        "Prefer": "resolution=merge-duplicates,return=representation",
    }


def main():
    repo_root = Path(__file__).resolve().parents[2]
    load_dotenv(repo_root / "backend" / ".env")

    supabase_url = (os.getenv("SUPABASE_URL") or "").rstrip("/")
    supabase_key = (
        os.getenv("SUPABASE_SECRET_KEY")
        or os.getenv("SUPABASE_SERVICE_ROLE_KEY")
        or ""
    )
    source_file = repo_root / "backend" / "data" / "rule_engine_store.json"

    if not supabase_url or not supabase_key:
        raise SystemExit("SUPABASE_URL and SUPABASE_SECRET_KEY (or SUPABASE_SERVICE_ROLE_KEY) are required.")
    if not source_file.exists():
        raise SystemExit(f"Source file not found: {source_file}")

    payload = json.loads(source_file.read_text(encoding="utf-8"))
    workspaces = payload.get("workspaces") if isinstance(payload, dict) else None
    if not isinstance(workspaces, dict):
        raise SystemExit("Invalid source file format: expected top-level {\"workspaces\": {...}}")

    migrated = 0
    for workspace_id, state in workspaces.items():
        response = requests.post(
            f"{supabase_url}/rest/v1/rule_engine_workspaces",
            params={"on_conflict": "workspace_id"},
            json={
                "workspace_id": workspace_id,
                "state": state,
            },
            headers=_headers(supabase_key),
            timeout=15,
        )
        if not response.ok:
            raise SystemExit(
                f"Failed migrating workspace {workspace_id}: {response.status_code} {response.text}"
            )
        migrated += 1

    print(f"Migrated {migrated} workspace state rows to Supabase.")


if __name__ == "__main__":
    main()
