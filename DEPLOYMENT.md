# Deployment Guide (Render Only)

This version is backend + frontend only, with password auth and no Supabase.

## 1) Backend (Render Web Service)

Service settings:
- Root Directory: `backend`
- Runtime: `Python 3`
- Build Command: `pip install -r requirements.txt`
- Start Command: `gunicorn app:app`

Required env vars:
- `ACCESS_TOKEN`
- `META_APP_ID`
- `META_APP_SECRET`
- `ACCESS_USER`
- `ACCESS_PASS`

Optional env vars:
- `ACCESS_TOKEN_SECRET`
- `ACCESS_TOKEN_MAX_AGE_SECONDS`

## 2) Frontend (Render Static Site or Vercel)

Build settings:
- Root Directory: `frontend`
- Build Command: `npm install && npm run build`
- Publish Directory: `dist`

Required frontend env var:
- `VITE_API_URL=https://<your-backend>.onrender.com`

## 3) Verification

- `GET https://<backend>/api/health`
- Sign in from frontend with `ACCESS_USER` / `ACCESS_PASS`
- Run a report by campaign ID
