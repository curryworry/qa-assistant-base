
# Meta Ads QA Assistant Documentation

This directory contains architecture and implementation docs for the current project state.

## Documentation Index

- [BACKEND_ARCHITECTURE.md](BACKEND_ARCHITECTURE.md): Flask API structure, auth/authorization flow, Supabase integration, and Meta data normalization.
- [FRONTEND_ARCHITECTURE.md](FRONTEND_ARCHITECTURE.md): React app state orchestration, Supabase OTP login flow, workspace bootstrap, and report rendering.
- [../META_API_GUIDE.md](../META_API_GUIDE.md): Meta Marketing API field notes and edge cases.
- [../QA_REQUIREMENTS.md](../QA_REQUIREMENTS.md): Original QA checklist and required report fields.
- [../DEPLOYMENT.md](../DEPLOYMENT.md): Deployment setup for Render, Vercel, and required Supabase env configuration.

## Current Product Shape

The app is now multi-tenant by workspace:
- Users authenticate via Supabase email OTP/magic link.
- Backend validates Supabase bearer tokens.
- Report execution requires workspace membership and allowed role.
- Frontend auto-loads or auto-creates the user's first workspace.
- Google campaign planning workflow is available under a dedicated frontend section and backend provider module.

## Quick Local Start

1. Backend:
```bash
cd backend
pip install -r requirements.txt
python app.py
```

2. Frontend:
```bash
cd frontend
npm install
npm run dev
```

Required env vars:
- Backend: `ACCESS_TOKEN`, `META_APP_ID`, `META_APP_SECRET`, `SUPABASE_URL`, `SUPABASE_SECRET_KEY`
- Frontend: `VITE_API_URL`, `VITE_SUPABASE_URL`, `VITE_SUPABASE_PUBLISHABLE_KEY`
