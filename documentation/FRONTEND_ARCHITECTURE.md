
# Frontend Architecture Documentation

This document describes the current React frontend architecture for the Meta Ads QA Assistant.

## Key Files

### `frontend/src/App.jsx` (App Shell + State Orchestration)

Role:
- Root UI container
- Auth/session bootstrap
- Workspace bootstrap and selection
- Report fetch trigger and high-level error handling

Core state domains:
- Auth state: `session`, email OTP flow, login/logout status
- Workspace state: memberships, selected workspace, workspace loading/errors
- Report state: campaign id input, loading status, report payload, API errors
- View state: active dashboard tab (combined/ad sets/ads/reports/settings)

Key behaviors:
- Uses Supabase auth session on app load.
- Supports magic-link + OTP code verification flow.
- Loads user workspaces from backend and auto-creates first workspace when needed.
- Sends both `Authorization` and `X-Workspace-Id` when requesting reports.
- Blocks report execution in UI if workspace role is not allowed.

### `frontend/src/lib/supabase.js` (Supabase Client)

Role:
- Centralized Supabase client initialization
- Feature flag for missing configuration

Environment variables:
- `VITE_SUPABASE_URL`
- `VITE_SUPABASE_PUBLISHABLE_KEY`

When missing, the app renders a configuration notice instead of attempting auth.

### `frontend/src/components/CampaignReport.jsx` (Report Rendering)

Role:
- Pure display component for normalized backend response
- Renders campaign summary, ad set details, ad/creative details, and report warnings

Design approach:
- Backend performs heavy normalization.
- Frontend focuses on structured display and QA readability.

### `frontend/src/components/GooglePlanner.jsx` (Google Campaign Planning UI)

Role:
- Form workflow for Google campaign planning inputs
- Calls backend Google planner APIs:
  - `POST /api/google/autofill`
  - `POST /api/google/plan`
- Renders generated plan summaries, campaign/ad group structure, and warnings

Design approach:
- Reuses existing auth/workspace model from app shell.
- Keeps Google-specific workflow isolated from Meta report views.

## UI and Styling

- Uses Tailwind utility classes and shadcn-style primitives (`Button`, `Card`, `Input`, etc.).
- Navigation and report views are split into dashboard-style sections.
- Includes responsive layout behavior for desktop and smaller screens.
- App navigation now includes a dedicated `Google Planner` view.

## Data Flow

1. User signs in through Supabase email OTP/magic link.
2. Frontend loads workspaces via backend `GET /api/me/workspaces`.
3. If none exist, frontend creates one via `POST /api/me/workspaces`.
4. User enters campaign id and requests a report.
5. Frontend calls `GET /api/report/<campaign_id>` with:
   - `Authorization: Bearer <supabase_access_token>`
   - `X-Workspace-Id: <workspace_uuid>`
6. `CampaignReport` renders returned payload and any warnings.

## Error Handling

- Session/auth errors: user is logged out and prompted to sign in again.
- Workspace bootstrap errors: surfaced via inline warning banner.
- Report fetch errors: surfaced in the main error area with backend-provided message.
- Empty report state: renderer handles `null` data without crashing.
