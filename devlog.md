# Dev Log

This file is the running change history for the project.

## Purpose
- Preserve what changed, when it changed, and why.
- Give future agents enough context to make consistent updates.
- Record both committed milestones and current uncommitted work.

## Update Protocol (for future entries)
When adding a new entry:
1. Add date (`YYYY-MM-DD`) and commit hash (or `uncommitted`).
2. Summarize what changed (files or subsystem).
3. Add "Why" context:
   - Use commit body/message when available.
   - If inferred, label as "Inferred".
4. Keep entries chronological (newest at bottom).

## Timeline

### 2026-01-21
- `9e3a9e0` - Initial commit
  - What: Project scaffold and first README.
  - Why: Establish baseline repository for Meta Ads QA assistant.

- `d1e4f62` - Refine QA Report: Format dates, locations, placements, and budget
  - What: Added backend + frontend implementation for campaign/ad set/ad report rendering and normalization (`backend/*`, `frontend/*`, requirements, guides).
  - Why (Inferred): First usable end-to-end QA workflow from campaign ID input to readable report output.

- `d3d6ab8` - Fix Ad Level extraction: Support Dynamic Creatives and safe field keys
  - What: Updated `backend/meta_client.py` ad-level extraction logic.
  - Why: Handle dynamic creative variants and avoid field-key failures from inconsistent API payloads.

### 2026-02-11
- `a70a994` - Refine QA Report: Format dates, locations, placements, and budget
  - What: Additional normalization updates in `backend/meta_client.py` and report display updates in `frontend/src/components/CampaignReport.jsx`.
  - Why (Inferred): Improve readability and QA audit usability after initial implementation feedback.

- `b557f4e` - Docs: Add comprehensive project documentation and update structure
  - What: Added architecture docs under `documentation/`.
  - Why: Create maintainable technical context for future contributors/agents.

### 2026-02-12
- `9d9eae8` - Fix deployment: Add gunicorn and update gitignore
  - What: Added deploy runtime pieces (`backend/Procfile`, `gunicorn` in requirements), deployment doc updates, gitignore tweaks, debug scripts.
  - Why: Make hosted backend startup reliable (especially on Render-style platforms).

- `62b9201` - Fix env var keys and typos in deployment guide
  - What: Corrected `DEPLOYMENT.md` environment variable references.
  - Why: Reduce deployment misconfiguration risk.

### 2026-02-13
- `12d7e5e` - Improve enhancement parsing and update README
  - What: Enhanced enhancement parsing logic in `backend/meta_client.py`; updated readme guidance.
  - Why: Better capture Advantage+/creative enhancement behavior for QA checks.

- `930077e` - Add browser add-ons extraction and display
  - What: Added extraction and UI display for browser add-ons (`backend/meta_client.py`, `frontend/src/components/CampaignReport.jsx`).
  - Why (Inferred): Surface additional ad creative metadata that affects QA validation.

- `33bfc07` - Classify enhancements as on off or implicit
  - What: Added enhancement state classification in backend parsing.
  - Why: Make enhancement status auditable instead of raw/unstructured flags.

- `dcc3c21` - Redesign report views with status-aware tabs and nested ad set accordions
  - What: Significant report UI redesign and matching backend support.
  - Why: Improve large-report navigation and status-focused review workflow.

### 2026-02-18
- `0101cfd` - Improve ad media extraction and video preview fallbacks
  - What: Improved media URL extraction and fallback behavior in backend + report UI.
  - Why: Increase preview reliability across image/video creative formats.

- `0964aad` - feat(frontend): migrate UI to shadcn-style modern dashboard
  - What: Frontend UI migration to shadcn/Tailwind component stack and dashboard layout.
  - Why: Modernize UX, improve consistency, and make UI components more reusable.

- `7205a82` - merge: shadcn modern UI refresh
  - What: Merged the shadcn UI refresh branch into main.
  - Why: Integrate the new frontend system as baseline.

- `cf2e0f1` - fix(report): surface API throttle warnings and restore full ad card fields
  - What: Updated backend warning handling and restored ad card completeness in frontend.
  - Why: Improve transparency during throttling and avoid regression in report detail coverage.

### 2026-02-23
- `10b7e21` - fix(api): batch Meta API calls to fix rate limiting and large campaign support
  - What: Reworked `backend/meta_client.py` to batch creative/video fetches; chunked requests by 50; improved warning/error propagation.
  - Why: Explicitly to reduce API calls and avoid batch-limit failures (`GraphBatchException`) on larger campaigns.

- `6c96f3a` - merge: fix Meta API rate limiting and large campaign batch support
  - What: Merged batch/rate-limit fix branch into main.
  - Why: Promote scalability/stability improvements to primary branch.

### 2026-03-03
- `e3790ab` - chore: update app and deployment docs
  - What: Updated `README.md`, `DEPLOYMENT.md`, and touched app/frontend files.
  - Why (Inferred): Bring docs and app behavior back into alignment after feature changes.

- `bd1b8d4` - fix(render): add root health route and explicit PORT bind
  - What: Added root health endpoint and deploy/runtime config fixes (`backend/app.py`, `backend/Procfile`).
  - Why: Improve Render health checks and runtime compatibility.

### 2026-03-04
- `f98124c` - Add username+password gate and tighten session auth
  - What: Added optional app-level credential gate and stricter session token validation (`backend/app.py`, `frontend/src/App.jsx`, docs).
  - Why: Improve access control before Supabase tenancy rollout.

### 2026-03-05
- `f6eb06b` - Update gitignore for env files
  - What: `.gitignore` updates for env-related safety.
  - Why: Reduce risk of accidentally committing secrets.

### 2026-03-10
- `2c4288b` - Add Supabase auth, workspace tenancy, and role guards
  - What:
    - Backend: Supabase token verification + workspace membership/role checks in `backend/app.py`.
    - Backend: Added `requests` dependency for Supabase HTTP validation.
    - Frontend: Added Supabase client (`frontend/src/lib/supabase.js`) and OTP/magic-link + workspace bootstrap flow in `frontend/src/App.jsx`.
    - Docs: Updated API/env documentation in `README.md`.
  - Why: Move from single-tenant/optional gate to multi-tenant workspace authorization model with role-based report access.

## Current Working Tree (Uncommitted, as of 2026-03-10)
- Documentation alignment pass completed but not committed yet:
  - `README.md`
  - `DEPLOYMENT.md`
  - `documentation/BACKEND_ARCHITECTURE.md`
  - `documentation/FRONTEND_ARCHITECTURE.md`
  - `documentation/README.md`
  - `frontend/README.md`
- Untracked local artifacts present:
  - `.claude/`
  - `BLOG_POST_DRAFT.md`
  - `META_API_PAGES.txt`

## Notes
- Branch history indicates feature work often landed via intermediate branches (for example `claude/peaceful-mendel`, `claude/practical-hugle`, `claude/hopeful-tesla`) and then merged into `main`.
- For future updates, prefer adding one devlog entry per commit or per cohesive uncommitted change set.

## Integration Work In Progress (Branch: `codex/google-ads-integration`)

### 2026-03-10 (uncommitted)
- What:
  - Added Google planner provider module under `backend/google_planner/` by porting planner, crawler, and prompt-loader logic from `google-ads-generator`.
  - Added Google planner prompt templates under `backend/google_planner/prompts/`.
  - Added backend endpoints:
    - `POST /api/google/autofill`
    - `POST /api/google/plan`
  - Reused existing workspace authorization (`owner|admin|analyst`) for Google planner endpoints.
  - Added frontend Google planner workflow in `frontend/src/components/GooglePlanner.jsx`.
  - Added `Google Planner` view to app navigation and wired conditional rendering in `frontend/src/App.jsx`.
  - Updated backend dependencies for planner flow (`openai`, `google-genai`, `beautifulsoup4`).
  - Updated docs (`README.md`, `DEPLOYMENT.md`, `documentation/*`) for Google planner env vars and API surfaces.
- Why:
  - Integrate planning capability first (without campaign creation) while preserving existing QA app auth/workspace architecture and minimizing risk to Meta functionality.
