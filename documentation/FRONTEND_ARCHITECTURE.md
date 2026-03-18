# Frontend Architecture

For complete frontend function-by-function documentation, see:
- `documentation/MASTER_DOCUMENTATION.md`

## Frontend Layers

1. Shell/State Layer (`frontend/src/App.jsx`)
- Auth bootstrap, workspace bootstrap, view switching, report trigger.

2. Domain Views
- `CampaignReport.jsx`: Meta QA display
- `RulesManager.jsx`: rule CRUD + logic builder
- `ViolationsDashboard.jsx`: violations + actions + forced evaluate
- `AccountManagement.jsx`: account selection for rule scope
- `GooglePlanner.jsx`: autofill and plan generation UX

3. Shared Layer
- `src/lib/supabase.js`: client config
- `src/lib/metaDisplay.js`: display formatting helpers
- `src/components/ui/*`: UI primitives

## UX Flow

1. User signs in via Supabase OTP/magic link.
2. App loads or creates a workspace.
3. User selects navigation view.
4. User runs report/planner/rule workflows depending on role.
5. API errors/session expiration are handled inline and in auth state.
