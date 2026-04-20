from flask import Flask, jsonify, request
from flask_cors import CORS
from dotenv import load_dotenv
import hmac
import os
from pathlib import Path
from itsdangerous import URLSafeTimedSerializer, BadSignature, BadTimeSignature, SignatureExpired

from meta_client import MetaClient

BACKEND_DIR = Path(__file__).resolve().parent
REPO_ROOT = BACKEND_DIR.parent

# Deterministic env loading: prefer backend/.env, then optional repo-root .env.
load_dotenv(BACKEND_DIR / ".env", override=False)
load_dotenv(REPO_ROOT / ".env", override=False)

app = Flask(__name__)
CORS(
    app,
    resources={r"/api/*": {"origins": "*"}},
    allow_headers=["Content-Type", "Authorization"],
    methods=["GET", "POST", "OPTIONS"],
)

_meta_client = None
_meta_client_init_error = ""

ACCESS_USER = (os.getenv("ACCESS_USER") or "").strip()
ACCESS_PASS = (os.getenv("ACCESS_PASS") or "").strip()
AUTH_ENABLED = bool(ACCESS_USER and ACCESS_PASS)
ACCESS_TOKEN_SECRET = os.getenv("ACCESS_TOKEN_SECRET") or ACCESS_PASS
TOKEN_MAX_AGE_SECONDS = int(os.getenv("ACCESS_TOKEN_MAX_AGE_SECONDS") or str(60 * 60 * 24 * 7))
token_serializer = (
    URLSafeTimedSerializer(ACCESS_TOKEN_SECRET, salt="qa-assistant-access") if AUTH_ENABLED else None
)

AUTH_ALLOWLIST = {
    "/api/health",
    "/api/auth/status",
    "/api/auth/login",
}

REQUIRED_META_ENV_VARS = (
    "ACCESS_TOKEN",
    "META_APP_ID",
    "META_APP_SECRET",
)


def _get_bearer_token():
    auth_header = request.headers.get("Authorization") or ""
    if auth_header.startswith("Bearer "):
        return auth_header[len("Bearer ") :].strip()
    return ""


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

        token_user = data.get("user") or ""
        return hmac.compare_digest(token_user, ACCESS_USER)
    except (BadSignature, BadTimeSignature, SignatureExpired):
        return False


def _missing_required_meta_env_vars():
    return [name for name in REQUIRED_META_ENV_VARS if not (os.getenv(name) or "").strip()]


def _get_meta_client():
    global _meta_client, _meta_client_init_error
    if _meta_client:
        return _meta_client

    missing_vars = _missing_required_meta_env_vars()
    if missing_vars:
        _meta_client_init_error = f"Missing required env vars: {', '.join(missing_vars)}"
        return None

    try:
        _meta_client = MetaClient()
        _meta_client_init_error = ""
        return _meta_client
    except Exception as exc:
        _meta_client_init_error = str(exc)
        return None


def _meta_client_error_response():
    missing_vars = _missing_required_meta_env_vars()
    if missing_vars:
        return jsonify(
            {
                "error": (
                    "Meta client initialization failed. Missing required backend env vars: "
                    + ", ".join(missing_vars)
                )
            }
        ), 500

    detail = _meta_client_init_error or "Unknown initialization error."
    return jsonify(
        {
            "error": (
                "Meta client initialization failed. Verify ACCESS_TOKEN, META_APP_ID, and "
                f"META_APP_SECRET are valid. Details: {detail}"
            )
        }
    ), 500


@app.before_request
def require_auth():
    if request.method == "OPTIONS":
        return None

    if not request.path.startswith("/api/"):
        return None

    if request.path in AUTH_ALLOWLIST:
        return None

    if _is_authenticated():
        return None

    return jsonify({"error": "Unauthorized"}), 401


@app.route("/api/health", methods=["GET"])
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
        return jsonify({"error": "Auth is not configured. Set ACCESS_USER and ACCESS_PASS."}), 500

    payload = request.get_json(silent=True) or {}
    username = (payload.get("username") or "").strip()
    password = payload.get("password") or ""

    username_matches = hmac.compare_digest(username, ACCESS_USER)
    password_matches = hmac.compare_digest(password, ACCESS_PASS)
    if not username_matches or not password_matches:
        return jsonify({"error": "Invalid username or password"}), 401

    token = token_serializer.dumps({"authed": True, "user": username})
    return jsonify({"token": token, "expires_in_seconds": TOKEN_MAX_AGE_SECONDS})


@app.route("/api/report/<campaign_id>", methods=["GET"])
def get_campaign_report(campaign_id):
    client = _get_meta_client()
    if not client:
        return _meta_client_error_response()

    campaign_data = client.get_campaign_details(campaign_id)
    if "error" in campaign_data:
        return jsonify(campaign_data), 400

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
    return jsonify(report)


if __name__ == "__main__":
    app.run(debug=True, port=5001)
