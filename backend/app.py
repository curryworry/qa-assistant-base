from flask import Flask, jsonify, request
from flask_cors import CORS
from dotenv import load_dotenv
import os
import hmac
from itsdangerous import URLSafeTimedSerializer, BadSignature, BadTimeSignature, SignatureExpired

load_dotenv()

app = Flask(__name__)
CORS(
    app,
    resources={r"/api/*": {"origins": "*"}},
    allow_headers=["Content-Type", "Authorization"],
    methods=["GET", "POST", "OPTIONS"],
)

from meta_client import MetaClient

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

        # Tie sessions to the configured username so stale/legacy tokens cannot bypass login.
        token_user = data.get("user") or ""
        if not ACCESS_USER:
            return False
        return hmac.compare_digest(token_user, ACCESS_USER)
    except (BadSignature, BadTimeSignature, SignatureExpired):
        return False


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


@app.route('/api/report/<campaign_id>', methods=['GET'])
def get_campaign_report(campaign_id):
    if not client:
        return jsonify({"error": "Meta Client not initialized. Check server logs/env vars."}), 500
        
    print(f"Fetching report for {campaign_id}...")
    
    # Fetch all data in parallel could be better, but sequential is fine for MVP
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
    
    # Structure the response
    report = {
        "campaign": campaign_data,
        "ad_sets": ad_sets,
        "ads": ads,
        "warnings": warnings,
    }
    
    return jsonify(report)

if __name__ == '__main__':
    app.run(debug=True, port=5001)
