
# Backend Architecture Documentation

This document describes the current Flask backend architecture for the Meta Ads QA Assistant.

## Key Files

### `backend/app.py` (HTTP API + Auth/Authorization Layer)

Role:
- Flask entry point and endpoint routing
- Authentication and workspace-level authorization checks
- Response shaping for frontend consumption

Main responsibilities:
- Initializes `MetaClient` for Meta Marketing API access.
- Enables CORS for `/api/*` including `Authorization` and `X-Workspace-Id` headers.
- Supports two auth models:
  - Optional app-level username/password token auth (`/api/auth/login`)
  - Supabase bearer token validation for workspace-aware endpoints
- Authorizes workspace access and report-run roles (`owner`, `admin`, `analyst`).
- Exposes endpoints:
  - `GET /api/health`
  - `GET /` (root health)
  - `GET /api/auth/status`
  - `POST /api/auth/login`
  - `GET /api/me/workspaces`
  - `POST /api/me/workspaces`
  - `GET /api/report/<campaign_id>`
  - `POST /api/google/autofill`
  - `POST /api/google/plan`

Authorization flow for report requests:
1. Read `Authorization: Bearer <supabase_access_token>`
2. Read `X-Workspace-Id`
3. Validate token via `GET {SUPABASE_URL}/auth/v1/user`
4. Query `workspace_members` via Supabase REST to verify membership
5. Enforce allowed role set for report execution

### `backend/meta_client.py` (Meta API Adapter + Data Normalization)

Role:
- Encapsulates all Meta Marketing API calls via `facebook_business`
- Normalizes campaign, ad set, and ad/creative payloads into frontend-ready JSON

Key methods:
- `get_campaign_details(campaign_id)`
- `get_ad_sets(campaign_id)`
- `get_ads(campaign_id)`

Important behavior:
- Budget normalization (minor currency units -> decimal display)
- Placement/targeting mapping to human-readable labels
- Creative-level extraction for identity, assets, CTA, URLs, pixel IDs, and enhancement flags
- Error payload shaping with code hints (for example, rate-limit classification)

## Supabase Integration Details

The backend uses server-side Supabase credentials (`SUPABASE_SECRET_KEY` or `SUPABASE_SERVICE_ROLE_KEY`) to:
- Validate frontend bearer tokens
- Resolve workspace memberships and roles
- Create workspaces through PostgREST (`/rest/v1/workspaces`)

Workspace APIs:
- `GET /api/me/workspaces`: loads memberships + workspace metadata and returns default workspace id
- `POST /api/me/workspaces`: creates first workspace when none exists for the user; expects DB-side membership trigger/policy to assign owner role

## Error Handling and Response Strategy

- Authentication failures return `401`.
- Missing/invalid workspace context returns `400`/`403`.
- Membership/service query failures return `500`.
- Meta API errors are returned as JSON payloads and surfaced by frontend.
- Report endpoint can include non-fatal section warnings:
  - `warnings.ad_sets`
  - `warnings.ads`

## Data Normalization Philosophy

The backend acts as a facade over Meta API complexity:
1. Flatten nested API objects.
2. Translate internal keys into QA-friendly fields.
3. Preserve robust defaults to avoid client crashes with incomplete entities.

This keeps frontend rendering logic simple and resilient.

## Google Planner Provider

Location:
- `backend/google_planner/llm_planner.py`
- `backend/google_planner/website_ingest.py`
- `backend/google_planner/prompt_loader.py`
- `backend/google_planner/prompts/*.txt`

Behavior:
- Supports prompt-driven Google Ads campaign plan generation.
- Supports AI autofill for advertiser description/services/competitors from website context.
- Supports `gemini` and `openai` providers with provider-specific search/tool behavior.
- Enforces strict output shape validation before returning to frontend.
