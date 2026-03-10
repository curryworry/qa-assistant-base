# Frontend (Vite + React)

This frontend provides:
- Supabase email OTP/magic-link authentication
- Workspace selection/bootstrapping
- Campaign report request/visualization for Meta Ads QA

## Run Locally

```bash
npm install
npm run dev
```

Default local API target:
- `http://127.0.0.1:5001` when `VITE_API_URL` is not set

## Required Environment Variables

Set these in `frontend/.env.development` (or your runtime environment):

- `VITE_API_URL`
- `VITE_SUPABASE_URL`
- `VITE_SUPABASE_PUBLISHABLE_KEY`

If Supabase vars are missing, the app intentionally shows a "Supabase not configured" screen.

## Key Files

- `src/App.jsx`: Auth flow, workspace bootstrap, report fetch orchestration
- `src/lib/supabase.js`: Supabase client initialization
- `src/components/CampaignReport.jsx`: Report rendering UI

## Build

```bash
npm run build
npm run preview
```
