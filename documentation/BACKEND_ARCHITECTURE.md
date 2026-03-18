# Backend Architecture

For complete backend function-by-function and endpoint I/O documentation, see:
- `documentation/MASTER_DOCUMENTATION.md`

## Backend Layers

1. API Layer (`backend/app.py`)
- Flask routes, auth checks, workspace authorization, response orchestration.

2. Integration Layer (`backend/meta_client.py`)
- Meta Marketing API calls and normalization.

3. Rule Engine Layer (`backend/rule_engine.py`, `backend/rule_engine_supabase.py`)
- Rule persistence, evaluation, violations, suppressions, overrides, nightly execution.

4. Google Planner Layer (`backend/google_planner/*`)
- Website ingest, prompt rendering, LLM provider execution, validation/repair.

## Request Flow (Meta report)

1. Frontend sends bearer + `X-Workspace-Id`.
2. Backend validates Supabase token.
3. Backend validates workspace membership and role.
4. Backend fetches campaign/ad sets/ads via Meta adapter.
5. Backend evaluates rules against normalized report.
6. Backend returns report + evaluation metadata.

## Request Flow (Google planner)

1. Frontend sends planner payload with workspace headers.
2. Backend validates membership/role.
3. Backend ingests website context.
4. Backend calls provider (`gemini` or `openai`).
5. Backend validates/corrects output shape.
6. Backend returns plan/autofill payload.
