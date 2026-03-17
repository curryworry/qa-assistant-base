import json
import os
import threading
from copy import deepcopy
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4
from zoneinfo import ZoneInfo


RULE_FIELDS = [
    {"key": "campaign_name", "label": "Campaign Name", "type": "string", "levels": ["campaign"]},
    {"key": "objective", "label": "Objective", "type": "string", "levels": ["campaign"]},
    {"key": "buying_type", "label": "Buying Type", "type": "string", "levels": ["campaign"]},
    {"key": "budget_type", "label": "Budget Type", "type": "string", "levels": ["campaign"]},
    {"key": "budget_amount", "label": "Budget Amount", "type": "number", "levels": ["campaign"]},
    {"key": "bid_strategy", "label": "Bid Strategy", "type": "string", "levels": ["campaign"]},
    {"key": "status", "label": "Status", "type": "string", "levels": ["campaign", "ad_set"]},
    {"key": "country", "label": "Country", "type": "list", "levels": ["campaign", "ad_set", "ad"]},
    {"key": "geo_targeting", "label": "Geo Targeting", "type": "list", "levels": ["ad_set", "ad"]},
    {"key": "interest_targeting", "label": "Interest Targeting", "type": "list", "levels": ["ad_set", "ad"]},
    {"key": "age_targeting", "label": "Age Targeting", "type": "string", "levels": ["ad_set", "ad"]},
    {"key": "gender_targeting", "label": "Gender Targeting", "type": "string", "levels": ["ad_set", "ad"]},
    {"key": "targeted_placements", "label": "Targeted Placements", "type": "list", "levels": ["ad_set", "ad"]},
    {"key": "conversion_location", "label": "Conversion Location", "type": "string", "levels": ["ad_set", "ad"]},
    {"key": "performance_goal", "label": "Performance Goal", "type": "string", "levels": ["ad_set", "ad"]},
    {"key": "ad_name", "label": "Ad Name", "type": "string", "levels": ["ad"]},
    {"key": "headline", "label": "Headline", "type": "string", "levels": ["ad"]},
    {"key": "primary_text", "label": "Primary Text", "type": "string", "levels": ["ad"]},
    {"key": "description", "label": "Description", "type": "string", "levels": ["ad"]},
    {"key": "website_url", "label": "Website URL", "type": "string", "levels": ["ad"]},
    {"key": "display_link", "label": "Display Link", "type": "string", "levels": ["ad"]},
    {"key": "call_to_action", "label": "Call To Action", "type": "string", "levels": ["ad"]},
    {"key": "pixel_id", "label": "Pixel ID", "type": "string", "levels": ["ad"]},
    {"key": "page_name", "label": "Page Name", "type": "string", "levels": ["ad"]},
    {"key": "instagram_handle", "label": "Instagram Handle", "type": "string", "levels": ["ad"]},
    {"key": "enhancements", "label": "Enhancements", "type": "string", "levels": ["ad"]},
    {"key": "browser_addons", "label": "Browser Add-ons", "type": "list", "levels": ["ad"]},
]

OPERATORS = [
    "contains",
    "not_contains",
    "equals",
    "not_equals",
    "in",
    "not_in",
    "is_empty",
    "is_not_empty",
    "gt",
    "gte",
    "lt",
    "lte",
    "between",
]


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _normalize_account_id(value: Any) -> str:
    text = str(value or "").strip()
    if text.lower().startswith("act_"):
        return text[4:]
    return text


def _to_float(value: Any) -> float | None:
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        stripped = value.strip()
        if not stripped:
            return None
        try:
            return float(stripped)
        except ValueError:
            return None
    return None


def _normalize_list(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, list):
        return [str(item) for item in value]
    if isinstance(value, tuple):
        return [str(item) for item in value]
    return [str(value)]


def _extract_countries(geo_value: Any) -> list[str]:
    countries: list[str] = []
    for item in _normalize_list(geo_value):
        parts = [segment.strip() for segment in item.split(",") if segment.strip()]
        if not parts:
            continue
        maybe_country = parts[-1]
        if len(maybe_country) <= 3:
            countries.append(maybe_country.upper())
    return sorted(set(countries))


def _value_for_field(entity: dict[str, Any], field: str) -> Any:
    if field == "campaign_name":
        return entity.get("name")
    if field == "ad_name":
        return entity.get("name")
    if field == "country":
        return entity.get("_derived_country") or []
    if field == "browser_addons":
        return entity.get("browser_addons") or []
    return entity.get(field)


def _eval_condition(condition: dict[str, Any], entity: dict[str, Any]) -> bool:
    field = (condition.get("field") or "").strip()
    operator = (condition.get("operator") or "").strip()
    value = condition.get("value")
    second_value = condition.get("second_value")

    if not field or operator not in OPERATORS:
        return False

    field_value = _value_for_field(entity, field)
    text_field = str(field_value or "").lower()
    text_value = str(value or "").lower()
    field_list = [str(item).lower() for item in _normalize_list(field_value)]
    value_list = [str(item).lower() for item in _normalize_list(value)]

    if operator == "contains":
        if isinstance(field_value, list):
            return any(text_value in item for item in field_list)
        return text_value in text_field
    if operator == "not_contains":
        if isinstance(field_value, list):
            return all(text_value not in item for item in field_list)
        return text_value not in text_field
    if operator == "equals":
        if isinstance(field_value, list):
            return any(item == text_value for item in field_list)
        return text_field == text_value
    if operator == "not_equals":
        if isinstance(field_value, list):
            return all(item != text_value for item in field_list)
        return text_field != text_value
    if operator == "in":
        if isinstance(field_value, list):
            return any(item in value_list for item in field_list)
        return text_field in value_list
    if operator == "not_in":
        if isinstance(field_value, list):
            return all(item not in value_list for item in field_list)
        return text_field not in value_list
    if operator == "is_empty":
        if isinstance(field_value, list):
            return len(field_value) == 0
        return field_value is None or str(field_value).strip() == ""
    if operator == "is_not_empty":
        if isinstance(field_value, list):
            return len(field_value) > 0
        return field_value is not None and str(field_value).strip() != ""

    left = _to_float(field_value)
    right = _to_float(value)
    if left is None or right is None:
        return False
    if operator == "gt":
        return left > right
    if operator == "gte":
        return left >= right
    if operator == "lt":
        return left < right
    if operator == "lte":
        return left <= right
    if operator == "between":
        upper = _to_float(second_value)
        if upper is None:
            return False
        min_value = min(right, upper)
        max_value = max(right, upper)
        return min_value <= left <= max_value
    return False


def _eval_logic(logic: dict[str, Any], entity: dict[str, Any]) -> bool:
    op = (logic.get("op") or "AND").upper()
    conditions = logic.get("conditions") or []
    groups = logic.get("groups") or []
    checks: list[bool] = []

    for condition in conditions:
        if not isinstance(condition, dict):
            checks.append(False)
            continue
        checks.append(_eval_condition(condition, entity))

    for group in groups:
        if not isinstance(group, dict):
            checks.append(False)
            continue
        checks.append(_eval_logic(group, entity))

    if not checks:
        return False
    if op == "OR":
        return any(checks)
    return all(checks)


def _next_daily_run_iso(now_utc: datetime | None = None) -> str:
    now = now_utc or datetime.now(timezone.utc)
    ny_tz = ZoneInfo("America/New_York")
    local = now.astimezone(ny_tz)
    candidate = local.replace(hour=1, minute=0, second=0, microsecond=0)
    if local >= candidate:
        candidate = candidate + timedelta(days=1)
    return candidate.astimezone(timezone.utc).isoformat()


@dataclass
class WorkspaceState:
    rules: list[dict[str, Any]]
    overrides: list[dict[str, Any]]
    suppressions: list[dict[str, Any]]
    violations: list[dict[str, Any]]
    selected_accounts: list[str]
    rule_history: list[dict[str, Any]]
    override_history: list[dict[str, Any]]
    evaluation_meta: dict[str, Any]


class RuleEngineStore:
    def __init__(self, path: str | None = None):
        default_path = Path(__file__).resolve().parent / "data" / "rule_engine_store.json"
        self.path = Path(path) if path else default_path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._data = self._load()

    def _load(self) -> dict[str, Any]:
        if not self.path.exists():
            return {"workspaces": {}}
        try:
            with self.path.open("r", encoding="utf-8") as handle:
                parsed = json.load(handle)
            if isinstance(parsed, dict) and "workspaces" in parsed:
                return parsed
        except Exception:
            pass
        return {"workspaces": {}}

    def _persist(self) -> None:
        temp_path = self.path.with_suffix(".tmp")
        with temp_path.open("w", encoding="utf-8") as handle:
            json.dump(self._data, handle, ensure_ascii=True, indent=2)
        os.replace(temp_path, self.path)

    def _workspace_state(self, workspace_id: str) -> WorkspaceState:
        raw = self._data.setdefault("workspaces", {}).setdefault(
            workspace_id,
            {
                "rules": [],
                "overrides": [],
                "suppressions": [],
                "violations": [],
                "selected_accounts": [],
                "rule_history": [],
                "override_history": [],
                "evaluation_meta": {"last_run_at": None, "next_run_at": _next_daily_run_iso()},
            },
        )
        return WorkspaceState(
            rules=raw.setdefault("rules", []),
            overrides=raw.setdefault("overrides", []),
            suppressions=raw.setdefault("suppressions", []),
            violations=raw.setdefault("violations", []),
            selected_accounts=raw.setdefault("selected_accounts", []),
            rule_history=raw.setdefault("rule_history", []),
            override_history=raw.setdefault("override_history", []),
            evaluation_meta=raw.setdefault(
                "evaluation_meta", {"last_run_at": None, "next_run_at": _next_daily_run_iso()}
            ),
        )

    def get_selected_accounts(self, workspace_id: str) -> list[str]:
        with self._lock:
            state = self._workspace_state(workspace_id)
            return list(state.selected_accounts)

    def list_workspace_ids(self) -> list[str]:
        with self._lock:
            return sorted(list((self._data.get("workspaces") or {}).keys()))

    def set_selected_accounts(self, workspace_id: str, account_ids: list[str]) -> list[str]:
        with self._lock:
            state = self._workspace_state(workspace_id)
            normalized = sorted(
                {
                    _normalize_account_id(account_id)
                    for account_id in account_ids
                    if _normalize_account_id(account_id)
                }
            )
            state.selected_accounts = normalized
            self._data["workspaces"][workspace_id]["selected_accounts"] = normalized
            if normalized:
                state.violations = [
                    violation
                    for violation in state.violations
                    if _normalize_account_id(violation.get("account_id")) in normalized
                ]
                self._data["workspaces"][workspace_id]["violations"] = state.violations
            self._persist()
            return list(normalized)

    def get_rule_fields(self) -> dict[str, Any]:
        return {"fields": RULE_FIELDS, "operators": OPERATORS}

    def list_rules(self, workspace_id: str) -> list[dict[str, Any]]:
        with self._lock:
            state = self._workspace_state(workspace_id)
            return deepcopy(state.rules)

    def create_rule(self, workspace_id: str, rule: dict[str, Any], actor_id: str) -> dict[str, Any]:
        with self._lock:
            state = self._workspace_state(workspace_id)
            now = _utc_now_iso()
            normalized = {
                "id": f"rule_{uuid4().hex[:12]}",
                "name": (rule.get("name") or "Untitled Rule").strip(),
                "description": (rule.get("description") or "").strip(),
                "enabled": bool(rule.get("enabled", True)),
                "severity": (rule.get("severity") or "warning").strip().lower(),
                "scope": rule.get("scope") or {"level": "platform", "platform": "meta"},
                "target_level": (rule.get("target_level") or "campaign").strip(),
                "logic": rule.get("logic") or {"op": "AND", "conditions": []},
                "created_at": now,
                "updated_at": now,
                "created_by": actor_id,
                "updated_by": actor_id,
                "version": 1,
            }
            state.rules.append(normalized)
            state.rule_history.append(
                {
                    "id": f"rhist_{uuid4().hex[:12]}",
                    "rule_id": normalized["id"],
                    "version": 1,
                    "action": "created",
                    "actor_id": actor_id,
                    "timestamp": now,
                    "snapshot": deepcopy(normalized),
                }
            )
            self._persist()
            return deepcopy(normalized)

    def update_rule(
        self,
        workspace_id: str,
        rule_id: str,
        patch: dict[str, Any],
        actor_id: str,
    ) -> tuple[dict[str, Any] | None, str | None]:
        with self._lock:
            state = self._workspace_state(workspace_id)
            for rule in state.rules:
                if rule.get("id") != rule_id:
                    continue
                if "name" in patch:
                    rule["name"] = str(patch.get("name") or "").strip() or rule["name"]
                if "description" in patch:
                    rule["description"] = str(patch.get("description") or "").strip()
                if "enabled" in patch:
                    rule["enabled"] = bool(patch.get("enabled"))
                if "severity" in patch:
                    rule["severity"] = str(patch.get("severity") or "warning").strip().lower()
                if "scope" in patch and isinstance(patch.get("scope"), dict):
                    rule["scope"] = patch.get("scope")
                if "target_level" in patch:
                    rule["target_level"] = str(patch.get("target_level") or rule["target_level"]).strip()
                if "logic" in patch and isinstance(patch.get("logic"), dict):
                    rule["logic"] = patch.get("logic")
                rule["version"] = int(rule.get("version") or 1) + 1
                rule["updated_at"] = _utc_now_iso()
                rule["updated_by"] = actor_id
                state.rule_history.append(
                    {
                        "id": f"rhist_{uuid4().hex[:12]}",
                        "rule_id": rule_id,
                        "version": rule["version"],
                        "action": "updated",
                        "actor_id": actor_id,
                        "timestamp": rule["updated_at"],
                        "snapshot": deepcopy(rule),
                    }
                )
                self._persist()
                return deepcopy(rule), None
            return None, "Rule not found."

    def delete_rule(self, workspace_id: str, rule_id: str, actor_id: str) -> tuple[bool, str | None]:
        with self._lock:
            state = self._workspace_state(workspace_id)
            found = any(rule.get("id") == rule_id for rule in state.rules)
            if not found:
                return False, "Rule not found."

            state.rules = [rule for rule in state.rules if rule.get("id") != rule_id]
            state.overrides = [override for override in state.overrides if override.get("rule_id") != rule_id]
            state.suppressions = [
                suppression for suppression in state.suppressions if suppression.get("rule_id") != rule_id
            ]
            state.violations = [violation for violation in state.violations if violation.get("rule_id") != rule_id]
            state.rule_history = [history for history in state.rule_history if history.get("rule_id") != rule_id]
            state.override_history = [
                history for history in state.override_history if history.get("rule_id") != rule_id
            ]
            state.evaluation_meta["last_run_at"] = _utc_now_iso()
            state.evaluation_meta["next_run_at"] = _next_daily_run_iso()

            self._data["workspaces"][workspace_id]["rules"] = state.rules
            self._data["workspaces"][workspace_id]["overrides"] = state.overrides
            self._data["workspaces"][workspace_id]["suppressions"] = state.suppressions
            self._data["workspaces"][workspace_id]["violations"] = state.violations
            self._data["workspaces"][workspace_id]["rule_history"] = state.rule_history
            self._data["workspaces"][workspace_id]["override_history"] = state.override_history
            self._data["workspaces"][workspace_id]["evaluation_meta"] = state.evaluation_meta
            _ = actor_id
            self._persist()
            return True, None

    def upsert_override(
        self,
        workspace_id: str,
        payload: dict[str, Any],
        actor_id: str,
    ) -> dict[str, Any]:
        with self._lock:
            state = self._workspace_state(workspace_id)
            now = _utc_now_iso()
            existing = None
            for override in state.overrides:
                if (
                    override.get("rule_id") == payload.get("rule_id")
                    and override.get("entity_level") == payload.get("entity_level")
                    and override.get("entity_id") == payload.get("entity_id")
                ):
                    existing = override
                    break

            if existing:
                existing["mode"] = payload.get("mode") or existing.get("mode") or "replace"
                existing["append_operator"] = payload.get("append_operator") or existing.get("append_operator") or "AND"
                existing["logic"] = payload.get("logic") or existing.get("logic")
                existing["enabled"] = True
                existing["updated_at"] = now
                existing["updated_by"] = actor_id
                result = existing
            else:
                result = {
                    "id": f"ovr_{uuid4().hex[:12]}",
                    "rule_id": payload.get("rule_id"),
                    "entity_level": payload.get("entity_level"),
                    "entity_id": payload.get("entity_id"),
                    "mode": payload.get("mode") or "replace",
                    "append_operator": payload.get("append_operator") or "AND",
                    "logic": payload.get("logic") or {"op": "AND", "conditions": []},
                    "enabled": True,
                    "created_at": now,
                    "created_by": actor_id,
                    "updated_at": now,
                    "updated_by": actor_id,
                }
                state.overrides.append(result)

            state.override_history.append(
                {
                    "id": f"ovrh_{uuid4().hex[:12]}",
                    "override_id": result.get("id"),
                    "rule_id": result.get("rule_id"),
                    "actor_id": actor_id,
                    "timestamp": now,
                    "snapshot": deepcopy(result),
                }
            )
            self._persist()
            return deepcopy(result)

    def apply_violation_action(
        self,
        workspace_id: str,
        payload: dict[str, Any],
        actor_id: str,
    ) -> tuple[dict[str, Any] | None, str | None]:
        with self._lock:
            state = self._workspace_state(workspace_id)
            action = (payload.get("action") or "").strip().lower()
            if action not in {"dismiss", "snooze", "reset"}:
                return None, "Unsupported action."
            now = _utc_now_iso()
            rule_id = payload.get("rule_id")
            entity_level = payload.get("entity_level")
            entity_id = payload.get("entity_id")

            if action == "reset":
                before = len(state.suppressions)
                state.suppressions = [
                    item
                    for item in state.suppressions
                    if not (
                        item.get("rule_id") == rule_id
                        and item.get("entity_level") == entity_level
                        and item.get("entity_id") == entity_id
                    )
                ]
                if before != len(state.suppressions):
                    self._data["workspaces"][workspace_id]["suppressions"] = state.suppressions
                    self._persist()
                return {"action": "reset", "updated": before != len(state.suppressions)}, None

            expires_at = None
            if action == "snooze":
                days = int(payload.get("snooze_days") or 7)
                expires_at = (datetime.now(timezone.utc) + timedelta(days=max(days, 1))).isoformat()

            existing = None
            for item in state.suppressions:
                if (
                    item.get("rule_id") == rule_id
                    and item.get("entity_level") == entity_level
                    and item.get("entity_id") == entity_id
                ):
                    existing = item
                    break
            if existing:
                existing["action"] = action
                existing["expires_at"] = expires_at
                existing["updated_at"] = now
                existing["updated_by"] = actor_id
                result = existing
            else:
                result = {
                    "id": f"sup_{uuid4().hex[:12]}",
                    "rule_id": rule_id,
                    "entity_level": entity_level,
                    "entity_id": entity_id,
                    "action": action,
                    "expires_at": expires_at,
                    "created_at": now,
                    "created_by": actor_id,
                    "updated_at": now,
                    "updated_by": actor_id,
                }
                state.suppressions.append(result)
            self._persist()
            return deepcopy(result), None

    def _rule_matches_scope(self, rule: dict[str, Any], account_id: str | None) -> bool:
        scope = rule.get("scope") or {}
        if (scope.get("platform") or "meta").lower() != "meta":
            return False
        scope_level = (scope.get("level") or "platform").lower()
        if scope_level == "global":
            return True
        if scope_level == "platform":
            return True
        if scope_level == "account":
            scoped_account_id = _normalize_account_id(scope.get("account_id"))
            if not scoped_account_id:
                return True
            return str(scoped_account_id) == _normalize_account_id(account_id)
        return True

    def _entities_by_level(self, report: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
        campaign = deepcopy(report.get("campaign") or {})
        ad_sets = [deepcopy(item) for item in (report.get("ad_sets") or []) if isinstance(item, dict)]
        ads = [deepcopy(item) for item in (report.get("ads") or []) if isinstance(item, dict)]
        adset_by_id = {item.get("id"): item for item in ad_sets if item.get("id")}

        for ad_set in ad_sets:
            ad_set["_derived_country"] = _extract_countries(ad_set.get("geo_targeting"))
        campaign["_derived_country"] = sorted(
            {
                country
                for ad_set in ad_sets
                for country in _normalize_list(ad_set.get("_derived_country"))
            }
        )
        for ad in ads:
            ad_set = adset_by_id.get(ad.get("ad_set_id")) or {}
            ad["_derived_country"] = _extract_countries(ad_set.get("geo_targeting"))
            ad["geo_targeting"] = ad_set.get("geo_targeting")
            ad["interest_targeting"] = ad_set.get("interest_targeting")
            ad["age_targeting"] = ad_set.get("age_targeting")
            ad["gender_targeting"] = ad_set.get("gender_targeting")
            ad["targeted_placements"] = ad_set.get("targeted_placements")
            ad["conversion_location"] = ad_set.get("conversion_location")
            ad["performance_goal"] = ad_set.get("performance_goal")
            ad["status"] = ad_set.get("status")
        return {"campaign": [campaign], "ad_set": ad_sets, "ad": ads}

    def _find_override(self, state: WorkspaceState, rule_id: str, level: str, entity_id: str) -> dict[str, Any] | None:
        for override in state.overrides:
            if not override.get("enabled", True):
                continue
            if (
                override.get("rule_id") == rule_id
                and override.get("entity_level") == level
                and str(override.get("entity_id")) == str(entity_id)
            ):
                return override
        return None

    def _is_suppressed(self, state: WorkspaceState, rule_id: str, level: str, entity_id: str) -> bool:
        now = datetime.now(timezone.utc)
        for suppression in state.suppressions:
            if (
                suppression.get("rule_id") == rule_id
                and suppression.get("entity_level") == level
                and str(suppression.get("entity_id")) == str(entity_id)
            ):
                expires_at = suppression.get("expires_at")
                if not expires_at:
                    return True
                try:
                    expiry = datetime.fromisoformat(expires_at)
                    if expiry.tzinfo is None:
                        expiry = expiry.replace(tzinfo=timezone.utc)
                    if expiry > now:
                        return True
                except ValueError:
                    continue
        return False

    def evaluate_report(
        self,
        workspace_id: str,
        report: dict[str, Any],
        actor_id: str,
        source: str = "ingest_sync",
    ) -> dict[str, Any]:
        with self._lock:
            state = self._workspace_state(workspace_id)
            campaign_status = str((report.get("campaign") or {}).get("status") or "").upper()
            campaign_id = str((report.get("campaign") or {}).get("id") or "")
            account_id = _normalize_account_id((report.get("campaign") or {}).get("account_id"))
            existing_other_campaign_violations = [
                violation
                for violation in state.violations
                if str(violation.get("campaign_id") or "") != campaign_id
            ]
            selected_accounts = {_normalize_account_id(account_id) for account_id in state.selected_accounts}
            if not selected_accounts:
                state.violations = existing_other_campaign_violations
                state.evaluation_meta["last_run_at"] = _utc_now_iso()
                state.evaluation_meta["next_run_at"] = _next_daily_run_iso()
                self._data["workspaces"][workspace_id]["violations"] = state.violations
                self._data["workspaces"][workspace_id]["evaluation_meta"] = state.evaluation_meta
                self._persist()
                return {
                    "violations": [],
                    "campaigns": [],
                    "meta": {
                        **deepcopy(state.evaluation_meta),
                        "requires_account_selection": True,
                    },
                }
            if selected_accounts and account_id and account_id not in selected_accounts:
                state.violations = existing_other_campaign_violations
                state.evaluation_meta["last_run_at"] = _utc_now_iso()
                state.evaluation_meta["next_run_at"] = _next_daily_run_iso()
                self._data["workspaces"][workspace_id]["violations"] = state.violations
                self._data["workspaces"][workspace_id]["evaluation_meta"] = state.evaluation_meta
                self._persist()
                return {
                    "violations": [],
                    "campaigns": [],
                    "meta": deepcopy(state.evaluation_meta),
                }
            if campaign_status and "ACTIVE" not in campaign_status:
                state.violations = existing_other_campaign_violations
                state.evaluation_meta["last_run_at"] = _utc_now_iso()
                state.evaluation_meta["next_run_at"] = _next_daily_run_iso()
                self._data["workspaces"][workspace_id]["violations"] = state.violations
                self._data["workspaces"][workspace_id]["evaluation_meta"] = state.evaluation_meta
                self._persist()
                return {
                    "violations": [],
                    "campaigns": [],
                    "meta": deepcopy(state.evaluation_meta),
                }
            entities = self._entities_by_level(report)
            all_violations: list[dict[str, Any]] = []
            for rule in state.rules:
                if not rule.get("enabled", True):
                    continue
                if not self._rule_matches_scope(rule, account_id):
                    continue
                level = rule.get("target_level") or "campaign"
                for entity in entities.get(level, []):
                    entity_id = entity.get("id")
                    if not entity_id:
                        continue
                    rule_logic = deepcopy(rule.get("logic") or {"op": "AND", "conditions": []})
                    override = self._find_override(state, rule.get("id"), level, str(entity_id))
                    if override:
                        override_logic = override.get("logic") or {"op": "AND", "conditions": []}
                        mode = (override.get("mode") or "replace").lower()
                        if mode == "replace":
                            rule_logic = override_logic
                        else:
                            append_op = (override.get("append_operator") or "AND").upper()
                            rule_logic = {
                                "op": append_op,
                                "groups": [rule_logic, override_logic],
                                "conditions": [],
                            }

                    passed = _eval_logic(rule_logic, entity)
                    if passed:
                        continue
                    if self._is_suppressed(state, rule.get("id"), level, str(entity_id)):
                        continue
                    all_violations.append(
                        {
                            "id": f"vio_{uuid4().hex[:12]}",
                            "rule_id": rule.get("id"),
                            "rule_name": rule.get("name"),
                            "severity": rule.get("severity") or "warning",
                            "entity_level": level,
                            "entity_id": str(entity_id),
                            "entity_name": entity.get("name") or str(entity_id),
                            "campaign_id": str((report.get("campaign") or {}).get("id") or ""),
                            "campaign_name": (report.get("campaign") or {}).get("name") or "Campaign",
                            "account_id": account_id,
                            "evaluated_at": _utc_now_iso(),
                            "source": source,
                        }
                    )

            state.violations = existing_other_campaign_violations + all_violations
            state.evaluation_meta["last_run_at"] = _utc_now_iso()
            state.evaluation_meta["next_run_at"] = _next_daily_run_iso()
            self._data["workspaces"][workspace_id]["violations"] = state.violations
            self._data["workspaces"][workspace_id]["evaluation_meta"] = state.evaluation_meta
            self._persist()

            grouped: dict[str, dict[str, Any]] = {}
            for violation in all_violations:
                campaign_id = violation.get("campaign_id") or "unknown"
                row = grouped.setdefault(
                    campaign_id,
                    {
                        "campaign_id": campaign_id,
                        "campaign_name": violation.get("campaign_name") or "Campaign",
                        "warning_count": 0,
                        "threat_count": 0,
                        "violations": [],
                    },
                )
                severity = (violation.get("severity") or "warning").lower()
                if severity == "threat":
                    row["threat_count"] += 1
                else:
                    row["warning_count"] += 1
                row["violations"].append(violation)

            return {
                "violations": deepcopy(all_violations),
                "campaigns": list(grouped.values()),
                "meta": deepcopy(state.evaluation_meta),
            }

    def get_violation_snapshot(self, workspace_id: str) -> dict[str, Any]:
        with self._lock:
            state = self._workspace_state(workspace_id)
            grouped: dict[str, dict[str, Any]] = {}
            for violation in state.violations:
                campaign_id = violation.get("campaign_id") or "unknown"
                row = grouped.setdefault(
                    campaign_id,
                    {
                        "campaign_id": campaign_id,
                        "campaign_name": violation.get("campaign_name") or "Campaign",
                        "warning_count": 0,
                        "threat_count": 0,
                        "violations": [],
                    },
                )
                severity = (violation.get("severity") or "warning").lower()
                if severity == "threat":
                    row["threat_count"] += 1
                else:
                    row["warning_count"] += 1
                row["violations"].append(deepcopy(violation))
            return {
                "campaigns": list(grouped.values()),
                "violations": deepcopy(state.violations),
                "meta": {
                    **deepcopy(state.evaluation_meta),
                    "requires_account_selection": len(state.selected_accounts) == 0,
                },
                "selected_account_ids": list(state.selected_accounts),
            }
