# Deployment Guide

This guide covers production deployment for the monorepo using:
- Render for the Flask backend (`backend/`)
- Vercel for the Vite frontend (`frontend/`)
- Supabase for user authentication and workspace authorization

## 1. Supabase Prerequisites

The app now requires Supabase for login and tenant enforcement.

Configure a Supabase project with:
- Auth enabled for email OTP / magic link sign-in
- `workspaces` table
- `workspace_members` table
- A trigger/policy flow that creates owner membership when a workspace is created by a user

Backend expectations:
- `workspace_members` contains `workspace_id`, `user_id`, and `role`
- `workspaces` contains `id`, `name`, `created_at`, and `created_by`

## 2. Backend Deployment (Render)

1. Create a Render Web Service:
   - Root Directory: `backend`
   - Runtime: `Python 3`
   - Build Command: `pip install -r requirements.txt`
   - Start Command: `gunicorn app:app`
2. Add backend environment variables:
   - `ACCESS_TOKEN`
   - `META_APP_ID`
   - `META_APP_SECRET`
   - `SUPABASE_URL`
   - `SUPABASE_SECRET_KEY` (or `SUPABASE_SERVICE_ROLE_KEY`)
   - `GEMINI_API_KEY` (if using Gemini for Google planner)
   - `GEMINI_MODEL` (optional)
   - `OPENAI_API_KEY` (if using OpenAI for Google planner)
   - `OPENAI_MODEL` (optional)
   - `LLM_PROVIDER` (optional default: `gemini` or `openai`)
   - `ACCESS_USER` (optional)
   - `ACCESS_PASS` (optional)
3. Deploy and keep the backend URL (example: `https://qa-assistant-backend.onrender.com`).

Notes:
- `/api/report/*` and `/api/me/*` require Supabase configuration.
- If either `ACCESS_USER` or `ACCESS_PASS` is set, both are required.
- Render free services may cold start after inactivity.

## 3. Frontend Deployment (Vercel)

1. Create/import a Vercel project:
   - Root Directory: `frontend`
   - Framework Preset: `Vite`
2. Add frontend environment variables:
   - `VITE_API_URL` = Render backend URL
   - `VITE_SUPABASE_URL`
   - `VITE_SUPABASE_PUBLISHABLE_KEY`
3. Deploy.

## 4. API Health Checks

After deployment, verify:
- Backend health: `GET /api/health`
- Backend root health: `GET /`
- Frontend can sign in with Supabase email OTP
- Frontend can load/create workspace and run a campaign report

## 5. Local Development

Backend:
```bash
cd backend
pip install -r requirements.txt
python app.py
```

Frontend:
```bash
cd frontend
npm install
npm run dev
```

Required local env vars:
- Backend: `ACCESS_TOKEN`, `META_APP_ID`, `META_APP_SECRET`, `SUPABASE_URL`, `SUPABASE_SECRET_KEY`
- Frontend: `VITE_API_URL`, `VITE_SUPABASE_URL`, `VITE_SUPABASE_PUBLISHABLE_KEY`
