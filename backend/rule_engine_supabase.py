import threading
from copy import deepcopy
from typing import Any

import requests

from rule_engine import RuleEngineStore, _next_daily_run_iso, _utc_now_iso


def _default_workspace_state() -> dict[str, Any]:
    return {
        "rules": [],
        "overrides": [],
        "suppressions": [],
        "violations": [],
        "selected_accounts": [],
        "rule_history": [],
        "override_history": [],
        "evaluation_meta": {"last_run_at": None, "next_run_at": _next_daily_run_iso()},
    }


class SupabaseRuleEngineStore(RuleEngineStore):
    """
    Supabase-backed RuleEngineStore using one JSONB state row per workspace.
    Table shape:
      - workspace_id uuid primary key
      - state jsonb not null
      - updated_at timestamptz not null
    """

    def __init__(self, supabase_url: str, supabase_service_key: str, table_name: str = "rule_engine_workspaces"):
        self.supabase_url = (supabase_url or "").rstrip("/")
        self.supabase_service_key = supabase_service_key or ""
        self.table_name = table_name
        self._lock = threading.RLock()
        self._data: dict[str, Any] = {"workspaces": {}}
        self._active_workspace_id: str | None = None

    def is_ready(self) -> bool:
        if not self.supabase_url or not self.supabase_service_key:
            return False
        response = requests.get(
            f"{self.supabase_url}/rest/v1/{self.table_name}",
            params={"select": "workspace_id", "limit": 1},
            headers=self._headers(),
            timeout=10,
        )
        return response.ok

    def _headers(self, prefer: str | None = None) -> dict[str, str]:
        headers = {
            "apikey": self.supabase_service_key,
            "Authorization": f"Bearer {self.supabase_service_key}",
            "Content-Type": "application/json",
        }
        if prefer:
            headers["Prefer"] = prefer
        return headers

    def _normalize_state(self, raw_state: Any) -> dict[str, Any]:
        state = _default_workspace_state()
        if isinstance(raw_state, dict):
            state.update(raw_state)
            eval_meta = state.get("evaluation_meta")
            if not isinstance(eval_meta, dict):
                state["evaluation_meta"] = {"last_run_at": None, "next_run_at": _next_daily_run_iso()}
            else:
                state["evaluation_meta"] = {
                    "last_run_at": eval_meta.get("last_run_at"),
                    "next_run_at": eval_meta.get("next_run_at") or _next_daily_run_iso(),
                }
        return state

    def _fetch_workspace_state(self, workspace_id: str) -> dict[str, Any]:
        response = requests.get(
            f"{self.supabase_url}/rest/v1/{self.table_name}",
            params={
                "select": "workspace_id,state,updated_at",
                "workspace_id": f"eq.{workspace_id}",
                "limit": 1,
            },
            headers=self._headers(),
            timeout=10,
        )
        if not response.ok:
            raise RuntimeError(f"Failed to load rule store workspace state ({response.status_code}).")
        rows = response.json()
        if not rows:
            return _default_workspace_state()
        return self._normalize_state((rows[0] or {}).get("state"))

    def _save_workspace_state(self, workspace_id: str, state: dict[str, Any]) -> None:
        payload = {
            "workspace_id": workspace_id,
            "state": state,
            "updated_at": _utc_now_iso(),
        }
        response = requests.post(
            f"{self.supabase_url}/rest/v1/{self.table_name}",
            params={"on_conflict": "workspace_id"},
            json=payload,
            headers=self._headers(prefer="resolution=merge-duplicates,return=representation"),
            timeout=10,
        )
        if not response.ok:
            raise RuntimeError(f"Failed to persist rule store workspace state ({response.status_code}).")

    def _prepare_workspace(self, workspace_id: str) -> None:
        with self._lock:
            state = self._fetch_workspace_state(workspace_id)
            self._data = {"workspaces": {workspace_id: state}}
            self._active_workspace_id = workspace_id

    def _persist(self) -> None:
        with self._lock:
            workspace_id = self._active_workspace_id
            if not workspace_id:
                return
            state = deepcopy((self._data.get("workspaces") or {}).get(workspace_id) or _default_workspace_state())
            self._save_workspace_state(workspace_id, state)

    def list_rules(self, workspace_id: str) -> list[dict[str, Any]]:
        self._prepare_workspace(workspace_id)
        return super().list_rules(workspace_id)

    def create_rule(self, workspace_id: str, rule: dict[str, Any], actor_id: str) -> dict[str, Any]:
        self._prepare_workspace(workspace_id)
        return super().create_rule(workspace_id, rule, actor_id)

    def update_rule(
        self,
        workspace_id: str,
        rule_id: str,
        patch: dict[str, Any],
        actor_id: str,
    ) -> tuple[dict[str, Any] | None, str | None]:
        self._prepare_workspace(workspace_id)
        return super().update_rule(workspace_id, rule_id, patch, actor_id)

    def delete_rule(self, workspace_id: str, rule_id: str, actor_id: str) -> tuple[bool, str | None]:
        self._prepare_workspace(workspace_id)
        return super().delete_rule(workspace_id, rule_id, actor_id)

    def upsert_override(self, workspace_id: str, payload: dict[str, Any], actor_id: str) -> dict[str, Any]:
        self._prepare_workspace(workspace_id)
        return super().upsert_override(workspace_id, payload, actor_id)

    def apply_violation_action(
        self,
        workspace_id: str,
        payload: dict[str, Any],
        actor_id: str,
    ) -> tuple[dict[str, Any] | None, str | None]:
        self._prepare_workspace(workspace_id)
        return super().apply_violation_action(workspace_id, payload, actor_id)

    def evaluate_report(
        self,
        workspace_id: str,
        report: dict[str, Any],
        actor_id: str,
        source: str = "ingest_sync",
    ) -> dict[str, Any]:
        self._prepare_workspace(workspace_id)
        return super().evaluate_report(workspace_id, report, actor_id, source)

    def get_violation_snapshot(self, workspace_id: str) -> dict[str, Any]:
        self._prepare_workspace(workspace_id)
        return super().get_violation_snapshot(workspace_id)

    def get_selected_accounts(self, workspace_id: str) -> list[str]:
        self._prepare_workspace(workspace_id)
        return super().get_selected_accounts(workspace_id)

    def set_selected_accounts(self, workspace_id: str, account_ids: list[str]) -> list[str]:
        self._prepare_workspace(workspace_id)
        return super().set_selected_accounts(workspace_id, account_ids)

    def list_workspace_ids(self) -> list[str]:
        response = requests.get(
            f"{self.supabase_url}/rest/v1/{self.table_name}",
            params={"select": "workspace_id", "order": "workspace_id.asc", "limit": 10000},
            headers=self._headers(),
            timeout=15,
        )
        if not response.ok:
            raise RuntimeError(
                f"Failed to list workspaces from Supabase rule store ({response.status_code})."
            )
        rows = response.json()
        return [str((row or {}).get("workspace_id")) for row in rows if (row or {}).get("workspace_id")]
