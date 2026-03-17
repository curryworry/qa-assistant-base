# Meta Ads QA Assistant

A lightweight QA tool for **Meta (Facebook/Instagram) ad campaigns**.

Enter a **Campaign ID** in the web UI and get a structured report of:
- **Campaign-level** settings (objective, buying type, budgets, bid strategy)
- **Ad Set-level** settings (dates, optimization goal, targeting, placements)
- **Ad-level / Creative** details (identity, text, destination URL, pixel ID, “Advantage+” enhancements)

This repo is a **monorepo**:
- `backend/`: Flask API that talks to the Meta Marketing API and normalizes data
- `frontend/`: React (Vite) single-page UI that displays the report

## Requirements

- Python 3.x
- Node.js + npm
- A Meta Marketing API setup with:
  - `ACCESS_TOKEN`
  - `META_APP_ID`
  - `META_APP_SECRET`

See `QA_REQUIREMENTS.md` for the original QA checklist and `META_API_GUIDE.md` for API notes/edge cases.

## Quick start (local)

### 1) Backend

```bash
cd backend
pip install -r requirements.txt
python app.py
```

The backend runs on `http://127.0.0.1:5001` by default.

#### Backend env vars

Provide these env vars (the backend uses `python-dotenv` to load them):
- `ACCESS_TOKEN`
- `META_APP_ID`
- `META_APP_SECRET`
- `SUPABASE_URL` (required for tenant enforcement on `/api/report/*`)
- `SUPABASE_SECRET_KEY` (required for workspace membership checks)
- `RULE_STORE_BACKEND` (optional: `supabase` or `json`, default: `supabase`)
- `RULE_ENGINE_CRON_SECRET` (required for nightly batch evaluation endpoint)
- `RULE_ENGINE_MAX_CAMPAIGNS_PER_ACCOUNT` (optional, default: `25`)
- `RULE_ENGINE_MAX_WORKSPACES_PER_RUN` (optional, default: `1000`)
- `OPENAI_API_KEY` (required only for Google planner when provider is `openai`)
- `OPENAI_MODEL` (optional, default: `gpt-5`)
- `GEMINI_API_KEY` (required only for Google planner when provider is `gemini`)
- `GEMINI_MODEL` (optional, default: `gemini-3-flash-preview`)
- `LLM_PROVIDER` (optional default provider for Google planner: `gemini` or `openai`)
- `ACCESS_USER` (optional): username for basic app access
- `ACCESS_PASS` (optional): password for basic app access

If either `ACCESS_USER` or `ACCESS_PASS` is set, login is enabled and both values must be configured.

You can set them in your shell, or in a local dotenv file (see `backend/.env`).

#### Rule Engine storage backend

Rule engine state is designed to run from Supabase for multi-user deployments.

1. Run SQL schema setup in Supabase:
   - `documentation/SUPABASE_RULE_ENGINE_SCHEMA.sql`
2. (Optional) migrate existing local JSON state:
   - `python3 backend/scripts/migrate_rule_engine_state_to_supabase.py`
3. Ensure `RULE_STORE_BACKEND=supabase` (default).

If Supabase rule table is unavailable, backend falls back to local JSON store to avoid runtime breakage.

#### Render cron for nightly rule evaluation

Recommended Cron command (direct runner, avoids HTTP timeout limits):

```bash
python3 scripts/run_nightly_rule_engine.py
```

Alternative HTTP call (works for small runs):

```bash
curl -X POST "$BACKEND_URL/api/meta/rules/evaluate/nightly" \
  -H "X-Rule-Engine-Secret: $RULE_ENGINE_CRON_SECRET"
```

### 2) Frontend

```bash
cd frontend
npm install
npm run dev
```

The frontend reads `VITE_API_URL` (see `frontend/.env.development`). If unset, it defaults to `http://127.0.0.1:5001`.

It also requires Supabase auth env vars:
- `VITE_SUPABASE_URL`
- `VITE_SUPABASE_PUBLISHABLE_KEY`

## API

The backend is intentionally small and exposes these endpoints:

- `GET /api/health`
  - Returns: `{ "status": "healthy", "message": "Backend is running" }`
- `GET /`
  - Returns root service health JSON.
- `GET /api/auth/status`
  - Returns: `{ "enabled": true|false }`
- `POST /api/auth/login`
  - Optional app-level login (only relevant when `ACCESS_USER` + `ACCESS_PASS` are configured)
  - Body:
    ```json
    { "username": "...", "password": "..." }
    ```
  - Returns:
    ```json
    { "token": "...", "expires_in_seconds": 604800 }
    ```
- `GET /api/me/workspaces`
  - Requires:
    - `Authorization: Bearer <supabase_access_token>`
  - Returns current user's workspace memberships and a default workspace:
    ```json
    {
      "workspaces": [
        {
          "id": "…",
          "name": "…",
          "created_at": "…",
          "role": "owner|admin|analyst|viewer",
          "membership_created_at": "…"
        }
      ],
      "default_workspace_id": "…"
    }
    ```
- `POST /api/me/workspaces`
  - Requires:
    - `Authorization: Bearer <supabase_access_token>`
  - Body:
    ```json
    { "name": "My Workspace" }
    ```
  - Returns created workspace:
    ```json
    {
      "workspace": {
        "id": "…",
        "name": "…",
        "created_at": "…",
        "role": "owner"
      }
    }
    ```
- `GET /api/report/<campaign_id>`
  - Requires:
    - `Authorization: Bearer <supabase_access_token>`
    - `X-Workspace-Id: <workspace_uuid>`
    - Workspace role: `owner`, `admin`, or `analyst`
  - Returns a normalized QA report:
    ```json
    {
      "campaign": {
        "id": "…",
        "name": "…",
        "objective": "…",
        "buying_type": "…",
        "budget_type": "Daily|Lifetime|Unknown",
        "budget_amount": "…",
        "bid_strategy": "…"
      },
      "ad_sets": [
        {
          "id": "…",
          "name": "…",
          "conversion_location": "…",
          "performance_goal": "…",
          "start_date": "…",
          "end_date": "…",
          "ad_schedule": "…",
          "geo_targeting": "…",
          "interest_targeting": [],
          "age_targeting": "…",
          "gender_targeting": "…",
          "targeted_placements": []
        }
      ],
      "ads": [
        {
          "id": "…",
          "name": "…",
          "ad_set_id": "…",
          "pixel_id": "…",
          "headline": "…",
          "primary_text": "…",
          "description": "…",
          "website_url": "…",
          "display_link": "…",
          "call_to_action": "…",
          "image_url": "…",
          "page_name": "…",
          "instagram_handle": "…",
          "enhancements": "…"
        }
      ]
    }
    ```
  - Also returns:
    - `rule_violations`: current violation list for evaluated entities
    - `rule_evaluation_meta`: evaluation timestamps (`last_run_at`, `next_run_at`)

- Rule Engine (Meta)
  - `GET /api/meta/rules/fields`
    - Returns available fields/operators for rule builder.
  - `GET /api/meta/rules`
    - Returns rules for the current workspace.
  - `POST /api/meta/rules`
    - Creates a rule (`owner/admin`).
  - `POST /api/meta/rules/<rule_id>`
    - Updates a rule (`owner/admin`).
  - `DELETE /api/meta/rules/<rule_id>`
    - Hard-deletes a rule and related overrides/suppressions/violations (`owner/admin`).
  - `POST /api/meta/rules/<rule_id>/toggle`
    - Enables/disables a rule (`owner/admin`).
  - `POST /api/meta/rules/evaluate`
    - Forced evaluation now (requires `campaign_id`, `owner/admin`).
  - `POST /api/meta/rules/evaluate/nightly`
    - Cron endpoint for nightly multi-workspace evaluation.
    - Requires `X-Rule-Engine-Secret: <RULE_ENGINE_CRON_SECRET>` header (or bearer token with same secret).
  - `GET /api/meta/violations`
    - Returns current violation snapshot for Dashboard.
  - `POST /api/meta/violations/action`
    - Applies `dismiss`, `snooze`, `reset`, or `override` actions (`owner/admin`).
  - `GET /api/meta/accounts`
    - Lists accessible Meta ad accounts plus currently selected account ids.
  - `POST /api/meta/accounts/selection`
    - Saves selected account ids that should be included in rule evaluation (`owner/admin`).
    - Requires at least one selected account.
- `POST /api/google/autofill`
  - Requires:
    - `Authorization: Bearer <supabase_access_token>`
    - `X-Workspace-Id: <workspace_uuid>`
    - Workspace role: `owner`, `admin`, or `analyst`
  - Body:
    ```json
    {
      "provider": "gemini|openai",
      "model": "optional-model-name",
      "website_url": "https://example.com",
      "advertiser_description": "",
      "services_or_products": [],
      "competitors": []
    }
    ```
  - Returns:
    ```json
    {
      "provider": "gemini",
      "model": "gemini-3-flash-preview",
      "autofill": {
        "advertiser_description": "...",
        "services_or_products": [],
        "competitors": []
      },
      "website_context": []
    }
    ```
- `POST /api/google/plan`
  - Requires:
    - `Authorization: Bearer <supabase_access_token>`
    - `X-Workspace-Id: <workspace_uuid>`
    - Workspace role: `owner`, `admin`, or `analyst`
  - Body:
    ```json
    {
      "provider": "gemini|openai",
      "model": "optional-model-name",
      "use_web_search": true,
      "advertiser_name": "Acme",
      "website_url": "https://example.com",
      "advertiser_description": "",
      "geo": "New Zealand",
      "language": "English",
      "currency": "NZD",
      "conversion_goal": "Leads",
      "budget_range": "",
      "services_or_products": [],
      "competitors": []
    }
    ```
  - Returns:
    ```json
    {
      "provider": "gemini",
      "model": "gemini-3-flash-preview",
      "warnings": [],
      "plan": {},
      "website_context": []
    }
    ```

## Deployment

See `DEPLOYMENT.md` for the recommended free deployment setup:
- **Render** for the Flask backend (start command: `gunicorn app:app`)
- **Vercel** for the Vite frontend

## Debug scripts

There are a few local scripts at repo root (`debug_ad.py`, `debug_ad_deep.py`, `debug_standard.py`) used to probe Meta creative/enhancement fields during development.

## Notes / troubleshooting

- If the backend responds with `Meta Client not initialized`, confirm your Meta env vars are set and visible to the process.
- If `/api/report/*` or `/api/me/*` returns Supabase configuration errors, confirm `SUPABASE_URL` + `SUPABASE_SECRET_KEY` are configured on backend.
- If Google planner fails with missing API key errors, configure `GEMINI_API_KEY` or `OPENAI_API_KEY` based on selected provider.
- Render free tier may spin down after inactivity; the first request can be slow.

## Security

Treat access tokens and app secrets as sensitive:
- Do not commit real credentials.
- Prefer `.env` files that are gitignored and/or environment variables in your hosting provider.
