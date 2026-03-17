from flask import Flask, jsonify, request
from flask_cors import CORS
from dotenv import load_dotenv
import os
import hmac
import requests
from uuid import UUID
from itsdangerous import URLSafeTimedSerializer, BadSignature, BadTimeSignature, SignatureExpired

load_dotenv()

app = Flask(__name__)
CORS(
    app,
    resources={r"/api/*": {"origins": "*"}},
    allow_headers=["Content-Type", "Authorization", "X-Workspace-Id"],
    methods=["GET", "POST", "DELETE", "OPTIONS"],
)

from meta_client import MetaClient
from google_planner.llm_planner import (
    PlanValidationError as GooglePlanValidationError,
    autofill_fields_from_url,
    generate_campaign_plan,
)
from rule_engine import RuleEngineStore
from rule_engine_supabase import SupabaseRuleEngineStore

# Placeholder for client - will be initialized per request or globally if token is static
# Ideally pass token from frontend or headers, but for MVP we use env var
client = None
try:
    client = MetaClient()
except Exception as e:
    print(f"Warning: MetaClient not initialized (missing env vars?): {e}")

ACCESS_USER = os.getenv("ACCESS_USER") or ""
ACCESS_PASS = os.getenv("ACCESS_PASS") or ""
AUTH_ENABLED = bool(ACCESS_USER or ACCESS_PASS)
ACCESS_TOKEN_SECRET = os.getenv("ACCESS_TOKEN_SECRET") or ACCESS_PASS
TOKEN_MAX_AGE_SECONDS = int(os.getenv("ACCESS_TOKEN_MAX_AGE_SECONDS") or str(60 * 60 * 24 * 7))  # 7 days
token_serializer = (
    URLSafeTimedSerializer(ACCESS_TOKEN_SECRET, salt="qa-assistant-access") if AUTH_ENABLED else None
)

AUTH_ALLOWLIST = {
    "/api/health",
    "/api/auth/status",
    "/api/auth/login",
}

SUPABASE_URL = (os.getenv("SUPABASE_URL") or "").rstrip("/")
SUPABASE_SECRET_KEY = (
    os.getenv("SUPABASE_SECRET_KEY")
    or os.getenv("SUPABASE_SERVICE_ROLE_KEY")
    or ""
)
REPORT_RUN_ALLOWED_ROLES = {"owner", "admin", "analyst"}
RULE_EDIT_ALLOWED_ROLES = {"owner", "admin"}
RULE_VIEW_ALLOWED_ROLES = {"owner", "admin", "analyst", "viewer"}
RULE_STORE_BACKEND = (os.getenv("RULE_STORE_BACKEND") or "supabase").strip().lower()
RULE_ENGINE_CRON_SECRET = (os.getenv("RULE_ENGINE_CRON_SECRET") or "").strip()
RULE_ENGINE_MAX_CAMPAIGNS_PER_ACCOUNT = int(
    os.getenv("RULE_ENGINE_MAX_CAMPAIGNS_PER_ACCOUNT") or "25"
)
RULE_ENGINE_MAX_WORKSPACES_PER_RUN = int(
    os.getenv("RULE_ENGINE_MAX_WORKSPACES_PER_RUN") or "1000"
)


def _build_rule_store():
    if RULE_STORE_BACKEND == "supabase" and SUPABASE_URL and SUPABASE_SECRET_KEY:
        try:
            supabase_store = SupabaseRuleEngineStore(
                supabase_url=SUPABASE_URL,
                supabase_service_key=SUPABASE_SECRET_KEY,
            )
            if supabase_store.is_ready():
                print("Rule store backend: supabase")
                return supabase_store
            print("Rule store backend fallback: json (Supabase rule table unavailable)")
        except Exception as e:
            print(f"Rule store backend fallback: json (Supabase init error: {e})")
    else:
        print("Rule store backend: json")
    return RuleEngineStore()


rule_store = _build_rule_store()


def _is_valid_uuid(value):
    try:
        UUID(str(value))
        return True
    except (ValueError, TypeError):
        return False


def _get_bearer_token():
    auth_header = request.headers.get("Authorization") or ""
    if auth_header.startswith("Bearer "):
        return auth_header[len("Bearer ") :].strip()
    return ""


def _default_google_provider():
    provider = (os.getenv("LLM_PROVIDER") or "gemini").strip().lower()
    if provider not in {"gemini", "openai"}:
        return "gemini"
    return provider


def _default_google_model(provider):
    if provider == "openai":
        return (os.getenv("OPENAI_MODEL") or "gpt-5").strip()
    return (os.getenv("GEMINI_MODEL") or "gemini-3-flash-preview").strip()


def _normalize_string_list(value):
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]
    if isinstance(value, str):
        return [line.strip() for line in value.splitlines() if line.strip()]
    return []


def _is_authenticated():
    if not AUTH_ENABLED:
        return True

    token = _get_bearer_token()
    if not token:
        return False

    try:
        data = token_serializer.loads(token, max_age=TOKEN_MAX_AGE_SECONDS)
        if not data.get("authed"):
            return False

        # Tie sessions to the configured username so stale/legacy tokens cannot bypass login.
        token_user = data.get("user") or ""
        if not ACCESS_USER:
            return False
        return hmac.compare_digest(token_user, ACCESS_USER)
    except (BadSignature, BadTimeSignature, SignatureExpired):
        return False


def _verify_supabase_token():
    if not SUPABASE_URL or not SUPABASE_SECRET_KEY:
        return None, "Supabase auth is not configured on backend."

    token = _get_bearer_token()
    if not token:
        return None, "Missing bearer token."

    try:
        response = requests.get(
            f"{SUPABASE_URL}/auth/v1/user",
            headers={
                "apikey": SUPABASE_SECRET_KEY,
                "Authorization": f"Bearer {token}",
            },
            timeout=10,
        )
    except requests.RequestException:
        return None, "Failed to validate Supabase token."

    if response.status_code in (401, 403):
        return None, "Invalid or expired Supabase token."
    if not response.ok:
        return None, "Failed to validate Supabase token."

    try:
        user = response.json()
    except ValueError:
        return None, "Unexpected Supabase auth response."

    user_id = user.get("id")
    if not user_id:
        return None, "Token missing subject."

    return {"sub": user_id, "email": user.get("email")}, None


def _check_workspace_membership(workspace_id, user_id):
    if not SUPABASE_URL or not SUPABASE_SECRET_KEY:
        return None, "Supabase server credentials are not configured on backend."

    if not _is_valid_uuid(workspace_id):
        return None, "Invalid workspace id format."

    response, request_error = _supabase_rest_request(
        method="GET",
        table="workspace_members",
        params={
            "select": "workspace_id,user_id,role",
            "workspace_id": f"eq.{workspace_id}",
            "user_id": f"eq.{user_id}",
            "limit": 1,
        },
    )
    if request_error:
        return None, request_error

    if not response.ok:
        return None, "Workspace membership check failed."

    try:
        rows = response.json()
    except ValueError:
        return None, "Unexpected response from workspace membership check."

    if not rows:
        return None, None

    membership = rows[0]
    return membership, None


def _supabase_rest_request(method, table, params=None, json_payload=None):
    if not SUPABASE_URL or not SUPABASE_SECRET_KEY:
        return None, "Supabase server credentials are not configured on backend."

    try:
        response = requests.request(
            method=method,
            url=f"{SUPABASE_URL}/rest/v1/{table}",
            params=params,
            json=json_payload,
            headers={
                "apikey": SUPABASE_SECRET_KEY,
                "Authorization": f"Bearer {SUPABASE_SECRET_KEY}",
                "Content-Type": "application/json",
                "Prefer": "return=representation",
            },
            timeout=10,
        )
        return response, None
    except requests.RequestException:
        return None, f"Supabase request failed for {table}."


def _authorize_workspace_request(required_roles=None):
    workspace_id = (request.headers.get("X-Workspace-Id") or "").strip()
    if not workspace_id:
        return None, None, None, (jsonify({"error": "Missing X-Workspace-Id header"}), 400)

    token_payload, token_error = _verify_supabase_token()
    if token_error:
        return None, None, None, (jsonify({"error": token_error}), 401)

    user_id = token_payload.get("sub")
    membership, membership_error = _check_workspace_membership(workspace_id, user_id)
    if membership_error:
        return None, None, None, (jsonify({"error": membership_error}), 500)
    if not membership:
        return None, None, None, (jsonify({"error": "Forbidden: workspace access denied"}), 403)

    membership_role = membership.get("role")
    if required_roles and membership_role not in required_roles:
        return (
            None,
            None,
            None,
            (
                jsonify(
                    {
                        "error": "Forbidden: insufficient workspace role",
                        "required_roles": sorted(required_roles),
                        "current_role": membership_role,
                    }
                ),
                403,
            ),
        )

    return workspace_id, user_id, membership, None


def _authorize_cron_request():
    if not RULE_ENGINE_CRON_SECRET:
        return jsonify({"error": "RULE_ENGINE_CRON_SECRET is not configured on backend."}), 500
    secret_header = (request.headers.get("X-Rule-Engine-Secret") or "").strip()
    if not secret_header:
        auth_header = request.headers.get("Authorization") or ""
        if auth_header.startswith("Bearer "):
            secret_header = auth_header[len("Bearer ") :].strip()
    if not secret_header or not hmac.compare_digest(secret_header, RULE_ENGINE_CRON_SECRET):
        return jsonify({"error": "Unauthorized: invalid cron secret."}), 401
    return None


def _get_user_workspaces(user_id):
    memberships_response, memberships_error = _supabase_rest_request(
        method="GET",
        table="workspace_members",
        params={
            "select": "workspace_id,role,created_at",
            "user_id": f"eq.{user_id}",
            "order": "created_at.asc",
        },
    )
    if memberships_error:
        return None, memberships_error
    if not memberships_response.ok:
        return None, "Failed to load workspace memberships."

    try:
        memberships = memberships_response.json()
    except ValueError:
        return None, "Unexpected memberships response from Supabase."

    if not memberships:
        return [], None

    workspace_ids = [row.get("workspace_id") for row in memberships if row.get("workspace_id")]
    if not workspace_ids:
        return [], None

    in_filter = ",".join(workspace_ids)
    workspaces_response, workspaces_error = _supabase_rest_request(
        method="GET",
        table="workspaces",
        params={
            "select": "id,name,created_at",
            "id": f"in.({in_filter})",
        },
    )
    if workspaces_error:
        return None, workspaces_error
    if not workspaces_response.ok:
        return None, "Failed to load workspaces."

    try:
        workspaces_rows = workspaces_response.json()
    except ValueError:
        return None, "Unexpected workspaces response from Supabase."

    workspaces_by_id = {row.get("id"): row for row in workspaces_rows}
    merged = []
    for membership in memberships:
        workspace_id = membership.get("workspace_id")
        workspace = workspaces_by_id.get(workspace_id)
        if not workspace:
            continue
        merged.append(
            {
                "id": workspace.get("id"),
                "name": workspace.get("name"),
                "created_at": workspace.get("created_at"),
                "role": membership.get("role"),
                "membership_created_at": membership.get("created_at"),
            }
        )
    return merged, None


@app.before_request
def require_auth():
    if not AUTH_ENABLED:
        return None

    if request.method == "OPTIONS":
        return None

    if not request.path.startswith("/api/"):
        return None

    if request.path in AUTH_ALLOWLIST:
        return None

    # Supabase-protected endpoints are validated inside their handlers.
    if (
        request.path.startswith("/api/report/")
        or request.path.startswith("/api/me/")
        or request.path.startswith("/api/google/")
        or request.path.startswith("/api/meta/")
    ) and SUPABASE_URL:
        return None

    if _is_authenticated():
        return None

    return jsonify({"error": "Unauthorized"}), 401


@app.route('/api/health', methods=['GET'])
def health_check():
    return jsonify({"status": "healthy", "message": "Backend is running"})


@app.route("/", methods=["GET"])
def root_health():
    return jsonify({"status": "ok", "service": "qa-assistant-backend"})

@app.route("/api/auth/status", methods=["GET"])
def auth_status():
    return jsonify({"enabled": AUTH_ENABLED})


@app.route("/api/auth/login", methods=["POST"])
def auth_login():
    if not AUTH_ENABLED:
        return jsonify({"enabled": False, "token": None})

    if not ACCESS_USER or not ACCESS_PASS:
        return jsonify({"error": "Auth is misconfigured. Set ACCESS_USER and ACCESS_PASS."}), 500

    payload = request.get_json(silent=True) or {}
    username = payload.get("username") or ""
    password = payload.get("password") or ""

    username_matches = hmac.compare_digest(username, ACCESS_USER)
    password_matches = hmac.compare_digest(password, ACCESS_PASS)
    if not username_matches or not password_matches:
        return jsonify({"error": "Invalid username or password"}), 401

    token = token_serializer.dumps({"authed": True, "user": username})
    return jsonify({"token": token, "expires_in_seconds": TOKEN_MAX_AGE_SECONDS})


@app.route("/api/me/workspaces", methods=["GET"])
def get_my_workspaces():
    token_payload, token_error = _verify_supabase_token()
    if token_error:
        return jsonify({"error": token_error}), 401

    user_id = token_payload.get("sub")
    workspaces, workspace_error = _get_user_workspaces(user_id)
    if workspace_error:
        return jsonify({"error": workspace_error}), 500

    default_workspace_id = workspaces[0]["id"] if workspaces else None
    return jsonify({"workspaces": workspaces, "default_workspace_id": default_workspace_id})


@app.route("/api/me/workspaces", methods=["POST"])
def create_my_workspace():
    token_payload, token_error = _verify_supabase_token()
    if token_error:
        return jsonify({"error": token_error}), 401

    user_id = token_payload.get("sub")
    existing_workspaces, existing_error = _get_user_workspaces(user_id)
    if existing_error:
        return jsonify({"error": existing_error}), 500
    if existing_workspaces:
        return jsonify({"workspace": existing_workspaces[0], "created": False}), 200

    payload = request.get_json(silent=True) or {}
    name = (payload.get("name") or "").strip()
    if not name:
        name = "My Workspace"
    if len(name) > 100:
        return jsonify({"error": "Workspace name must be 100 characters or fewer."}), 400

    response, create_error = _supabase_rest_request(
        method="POST",
        table="workspaces",
        params={"select": "id,name,created_at", "limit": 1},
        json_payload={"name": name, "created_by": user_id},
    )
    if create_error:
        return jsonify({"error": create_error}), 500
    if not response.ok:
        return jsonify({"error": "Failed to create workspace."}), 500

    try:
        rows = response.json()
    except ValueError:
        return jsonify({"error": "Unexpected create workspace response."}), 500

    created_workspace = rows[0] if rows else None
    if not created_workspace:
        return jsonify({"error": "Workspace created but response was empty."}), 500

    # Membership is created by DB trigger; return role as owner for immediate UI consistency.
    return jsonify(
        {
            "workspace": {
                "id": created_workspace.get("id"),
                "name": created_workspace.get("name"),
                "created_at": created_workspace.get("created_at"),
                "role": "owner",
            },
            "created": True,
        }
    ), 201


@app.route('/api/report/<campaign_id>', methods=['GET'])
def get_campaign_report(campaign_id):
    workspace_id, user_id, membership, auth_error = _authorize_workspace_request(
        required_roles=REPORT_RUN_ALLOWED_ROLES
    )
    if auth_error:
        return auth_error

    if not client:
        return jsonify({"error": "Meta Client not initialized. Check server logs/env vars."}), 500
        
    print(
        f"Fetching report for {campaign_id} "
        f"(workspace: {workspace_id}, user: {user_id}, role: {membership.get('role')})..."
    )
    
    report, report_error = _build_meta_report(campaign_id)
    if report_error:
        return report_error

    evaluation = rule_store.evaluate_report(
        workspace_id=workspace_id,
        report=report,
        actor_id=user_id,
        source="ingest_sync",
    )
    report["rule_violations"] = evaluation.get("violations", [])
    report["rule_evaluation_meta"] = evaluation.get("meta", {})

    return jsonify(report)


def _build_meta_report(campaign_id):
    campaign_data = client.get_campaign_details(campaign_id)
    if "error" in campaign_data:
        return None, (jsonify(campaign_data), 400)

    ad_sets = client.get_ad_sets(campaign_id)
    ads = client.get_ads(campaign_id)
    warnings = {}

    if isinstance(ad_sets, dict) and ad_sets.get("error"):
        warnings["ad_sets"] = ad_sets
        ad_sets = []

    if isinstance(ads, dict) and ads.get("error"):
        warnings["ads"] = ads
        ads = []

    report = {
        "campaign": campaign_data,
        "ad_sets": ad_sets,
        "ads": ads,
        "warnings": warnings,
    }
    return report, None


@app.route("/api/meta/rules/fields", methods=["GET"])
def get_meta_rule_fields():
    workspace_id, user_id, membership, auth_error = _authorize_workspace_request(
        required_roles=RULE_VIEW_ALLOWED_ROLES
    )
    if auth_error:
        return auth_error
    _ = (workspace_id, user_id, membership)
    return jsonify(rule_store.get_rule_fields())


@app.route("/api/meta/rules", methods=["GET"])
def list_meta_rules():
    workspace_id, user_id, membership, auth_error = _authorize_workspace_request(
        required_roles=RULE_VIEW_ALLOWED_ROLES
    )
    if auth_error:
        return auth_error
    _ = (user_id, membership)
    return jsonify({"rules": rule_store.list_rules(workspace_id)})


@app.route("/api/meta/rules", methods=["POST"])
def create_meta_rule():
    workspace_id, user_id, membership, auth_error = _authorize_workspace_request(
        required_roles=RULE_EDIT_ALLOWED_ROLES
    )
    if auth_error:
        return auth_error
    _ = membership
    payload = request.get_json(silent=True) or {}
    created = rule_store.create_rule(workspace_id=workspace_id, rule=payload, actor_id=user_id)
    return jsonify({"rule": created}), 201


@app.route("/api/meta/rules/<rule_id>", methods=["POST"])
def update_meta_rule(rule_id):
    workspace_id, user_id, membership, auth_error = _authorize_workspace_request(
        required_roles=RULE_EDIT_ALLOWED_ROLES
    )
    if auth_error:
        return auth_error
    _ = membership
    payload = request.get_json(silent=True) or {}
    updated, update_error = rule_store.update_rule(
        workspace_id=workspace_id, rule_id=rule_id, patch=payload, actor_id=user_id
    )
    if update_error:
        return jsonify({"error": update_error}), 404
    return jsonify({"rule": updated})


@app.route("/api/meta/rules/<rule_id>", methods=["DELETE"])
def delete_meta_rule(rule_id):
    workspace_id, user_id, membership, auth_error = _authorize_workspace_request(
        required_roles=RULE_EDIT_ALLOWED_ROLES
    )
    if auth_error:
        return auth_error
    _ = membership
    deleted, delete_error = rule_store.delete_rule(
        workspace_id=workspace_id,
        rule_id=rule_id,
        actor_id=user_id,
    )
    if delete_error:
        return jsonify({"error": delete_error}), 404
    return jsonify({"deleted": deleted, "rule_id": rule_id})


@app.route("/api/meta/rules/<rule_id>/toggle", methods=["POST"])
def toggle_meta_rule(rule_id):
    workspace_id, user_id, membership, auth_error = _authorize_workspace_request(
        required_roles=RULE_EDIT_ALLOWED_ROLES
    )
    if auth_error:
        return auth_error
    _ = membership
    payload = request.get_json(silent=True) or {}
    enabled = bool(payload.get("enabled"))
    updated, update_error = rule_store.update_rule(
        workspace_id=workspace_id, rule_id=rule_id, patch={"enabled": enabled}, actor_id=user_id
    )
    if update_error:
        return jsonify({"error": update_error}), 404
    return jsonify({"rule": updated})


@app.route("/api/meta/rules/evaluate", methods=["POST"])
def evaluate_meta_rules_now():
    workspace_id, user_id, membership, auth_error = _authorize_workspace_request(
        required_roles=RULE_EDIT_ALLOWED_ROLES
    )
    if auth_error:
        return auth_error
    _ = membership
    payload = request.get_json(silent=True) or {}
    campaign_id = (payload.get("campaign_id") or "").strip()
    if not campaign_id:
        return jsonify({"error": "campaign_id is required for forced evaluation"}), 400
    if not client:
        return jsonify({"error": "Meta Client not initialized. Check server logs/env vars."}), 500

    report, report_error = _build_meta_report(campaign_id)
    if report_error:
        return report_error

    evaluation = rule_store.evaluate_report(
        workspace_id=workspace_id,
        report=report,
        actor_id=user_id,
        source="manual_forced_run",
    )
    return jsonify({"evaluation": evaluation, "campaign_id": campaign_id})


@app.route("/api/meta/rules/evaluate/nightly", methods=["POST"])
def evaluate_meta_rules_nightly():
    cron_error = _authorize_cron_request()
    if cron_error:
        return cron_error
    summary, run_error = _run_nightly_rule_evaluation()
    if run_error:
        return jsonify({"error": run_error}), 500
    return jsonify(summary)


def _run_nightly_rule_evaluation():
    if not client:
        return None, "Meta Client not initialized. Check server logs/env vars."

    try:
        workspace_ids = rule_store.list_workspace_ids()[: max(RULE_ENGINE_MAX_WORKSPACES_PER_RUN, 1)]
    except Exception as e:
        return None, f"Failed to list workspaces for nightly evaluation: {e}"

    summary = {
        "workspaces_seen": len(workspace_ids),
        "workspaces_processed": 0,
        "accounts_processed": 0,
        "campaigns_seen": 0,
        "campaigns_evaluated": 0,
        "campaigns_failed": 0,
        "violations_detected": 0,
        "workspace_results": [],
        "filters": {
            "campaign_status": "ACTIVE only",
            "spend_last_7_days": "not yet implemented",
        },
    }

    for workspace_id in workspace_ids:
        workspace_result = {
            "workspace_id": workspace_id,
            "accounts": [],
            "campaigns_evaluated": 0,
            "campaigns_failed": 0,
            "violations_detected": 0,
        }
        try:
            selected_accounts = rule_store.get_selected_accounts(workspace_id)
        except Exception as e:
            workspace_result["error"] = f"Failed to load selected accounts: {e}"
            summary["workspace_results"].append(workspace_result)
            continue

        if not selected_accounts:
            workspace_result["skipped"] = "no_selected_accounts"
            summary["workspace_results"].append(workspace_result)
            continue

        summary["workspaces_processed"] += 1
        for account_id in selected_accounts:
            account_result = {
                "account_id": str(account_id),
                "campaigns_seen": 0,
                "campaigns_evaluated": 0,
                "campaigns_failed": 0,
                "violations_detected": 0,
            }
            campaigns_payload = client.get_active_campaigns_for_account(
                account_id=account_id,
                max_campaigns=RULE_ENGINE_MAX_CAMPAIGNS_PER_ACCOUNT,
            )
            if campaigns_payload.get("error"):
                account_result["error"] = campaigns_payload.get("error")
                workspace_result["accounts"].append(account_result)
                continue

            campaigns = campaigns_payload.get("campaigns") or []
            account_result["campaigns_seen"] = len(campaigns)
            summary["accounts_processed"] += 1
            summary["campaigns_seen"] += len(campaigns)

            for campaign in campaigns:
                campaign_id = str(campaign.get("id") or "").strip()
                if not campaign_id:
                    continue
                report, report_error = _build_meta_report(campaign_id)
                if report_error:
                    account_result["campaigns_failed"] += 1
                    workspace_result["campaigns_failed"] += 1
                    summary["campaigns_failed"] += 1
                    continue
                evaluation = rule_store.evaluate_report(
                    workspace_id=workspace_id,
                    report=report,
                    actor_id="system:nightly",
                    source="nightly_batch",
                )
                violations = evaluation.get("violations") or []
                account_result["campaigns_evaluated"] += 1
                workspace_result["campaigns_evaluated"] += 1
                summary["campaigns_evaluated"] += 1
                account_result["violations_detected"] += len(violations)
                workspace_result["violations_detected"] += len(violations)
                summary["violations_detected"] += len(violations)

            workspace_result["accounts"].append(account_result)

        summary["workspace_results"].append(workspace_result)

    return summary, None


@app.route("/api/meta/violations", methods=["GET"])
def get_meta_violations():
    workspace_id, user_id, membership, auth_error = _authorize_workspace_request(
        required_roles=RULE_VIEW_ALLOWED_ROLES
    )
    if auth_error:
        return auth_error
    _ = (user_id, membership)
    snapshot = rule_store.get_violation_snapshot(workspace_id=workspace_id)
    return jsonify(snapshot)


@app.route("/api/meta/accounts", methods=["GET"])
def get_meta_accounts():
    workspace_id, user_id, membership, auth_error = _authorize_workspace_request(
        required_roles=RULE_VIEW_ALLOWED_ROLES
    )
    if auth_error:
        return auth_error
    _ = (user_id, membership)
    if not client:
        return jsonify({"error": "Meta Client not initialized. Check server logs/env vars."}), 500

    accounts_payload = client.get_accessible_ad_accounts()
    if accounts_payload.get("error"):
        return jsonify(accounts_payload), 400

    selected_accounts = rule_store.get_selected_accounts(workspace_id)
    return jsonify(
        {
            "accounts": accounts_payload.get("accounts", []),
            "selected_account_ids": selected_accounts,
        }
    )


@app.route("/api/meta/accounts/selection", methods=["POST"])
def set_meta_account_selection():
    workspace_id, user_id, membership, auth_error = _authorize_workspace_request(
        required_roles=RULE_EDIT_ALLOWED_ROLES
    )
    if auth_error:
        return auth_error
    _ = (user_id, membership)
    payload = request.get_json(silent=True) or {}
    account_ids = payload.get("account_ids") or []
    if not isinstance(account_ids, list):
        return jsonify({"error": "account_ids must be a list"}), 400
    normalized = sorted({str(account_id).strip() for account_id in account_ids if str(account_id).strip()})
    if not normalized:
        return jsonify({"error": "Select at least one account."}), 400
    selected = rule_store.set_selected_accounts(workspace_id, normalized)
    return jsonify({"selected_account_ids": selected})


@app.route("/api/meta/violations/action", methods=["POST"])
def apply_meta_violation_action():
    workspace_id, user_id, membership, auth_error = _authorize_workspace_request(
        required_roles=RULE_EDIT_ALLOWED_ROLES
    )
    if auth_error:
        return auth_error
    _ = membership
    payload = request.get_json(silent=True) or {}
    action = (payload.get("action") or "").strip().lower()
    if action == "override":
        override = rule_store.upsert_override(workspace_id=workspace_id, payload=payload, actor_id=user_id)
        return jsonify({"override": override})
    result, action_error = rule_store.apply_violation_action(
        workspace_id=workspace_id,
        payload=payload,
        actor_id=user_id,
    )
    if action_error:
        return jsonify({"error": action_error}), 400
    return jsonify({"result": result})


@app.route("/api/google/autofill", methods=["POST"])
def google_autofill():
    workspace_id, user_id, membership, auth_error = _authorize_workspace_request(
        required_roles=REPORT_RUN_ALLOWED_ROLES
    )
    if auth_error:
        return auth_error

    payload = request.get_json(silent=True) or {}
    provider = (payload.get("provider") or _default_google_provider()).strip().lower()
    if provider not in {"gemini", "openai"}:
        return jsonify({"error": "provider must be either 'gemini' or 'openai'"}), 400

    model = (payload.get("model") or _default_google_model(provider)).strip()
    website_url = (payload.get("website_url") or "").strip()
    advertiser_description = payload.get("advertiser_description") or ""
    services_or_products = _normalize_string_list(payload.get("services_or_products"))
    competitors = _normalize_string_list(payload.get("competitors"))

    print(
        f"Google autofill requested "
        f"(workspace: {workspace_id}, user: {user_id}, role: {membership.get('role')}, provider: {provider})"
    )

    try:
        autofilled, website_context = autofill_fields_from_url(
            provider=provider,
            model=model,
            website_url=website_url,
            advertiser_description=advertiser_description,
            services_or_products=services_or_products,
            competitors=competitors,
        )
    except GooglePlanValidationError as e:
        return jsonify({"error": str(e)}), 400
    except Exception as e:
        return jsonify({"error": f"Google autofill failed: {e}"}), 500

    return jsonify(
        {
            "provider": provider,
            "model": model,
            "autofill": autofilled,
            "website_context": website_context,
        }
    )


@app.route("/api/google/plan", methods=["POST"])
def google_plan():
    workspace_id, user_id, membership, auth_error = _authorize_workspace_request(
        required_roles=REPORT_RUN_ALLOWED_ROLES
    )
    if auth_error:
        return auth_error

    payload = request.get_json(silent=True) or {}
    provider = (payload.get("provider") or _default_google_provider()).strip().lower()
    if provider not in {"gemini", "openai"}:
        return jsonify({"error": "provider must be either 'gemini' or 'openai'"}), 400

    model = (payload.get("model") or _default_google_model(provider)).strip()
    use_web_search = bool(payload.get("use_web_search", True))
    request_payload = {
        "advertiser_name": (payload.get("advertiser_name") or "").strip(),
        "website_url": (payload.get("website_url") or "").strip(),
        "advertiser_description": (payload.get("advertiser_description") or "").strip(),
        "geo": (payload.get("geo") or "New Zealand").strip(),
        "language": (payload.get("language") or "English").strip(),
        "currency": (payload.get("currency") or "NZD").strip(),
        "conversion_goal": (payload.get("conversion_goal") or "Leads").strip(),
        "budget_range": (payload.get("budget_range") or "").strip(),
        "services_or_products": _normalize_string_list(payload.get("services_or_products")),
        "competitors": _normalize_string_list(payload.get("competitors")),
    }

    if not request_payload["advertiser_name"]:
        return jsonify({"error": "advertiser_name is required"}), 400
    if not request_payload["website_url"] and not request_payload["advertiser_description"]:
        return jsonify({"error": "Provide at least website_url or advertiser_description"}), 400

    print(
        f"Google campaign plan requested "
        f"(workspace: {workspace_id}, user: {user_id}, role: {membership.get('role')}, provider: {provider})"
    )

    try:
        plan, website_context, warnings = generate_campaign_plan(
            request=request_payload,
            provider=provider,
            model=model,
            use_web_search=use_web_search,
        )
    except GooglePlanValidationError as e:
        return jsonify({"error": str(e)}), 400
    except Exception as e:
        return jsonify({"error": f"Google campaign plan failed: {e}"}), 500

    return jsonify(
        {
            "provider": provider,
            "model": model,
            "warnings": warnings,
            "plan": plan,
            "website_context": website_context,
        }
    )

if __name__ == '__main__':
    app.run(debug=True, port=5001)
