# Meta Ads QA Assistant (Internal)

Internal-only manual QA tool for Meta ad campaigns.

- Backend: Flask API in `backend/`
- Frontend: React (Vite) app in `frontend/`
- Auth: Simple username/password gate via backend token

## Required Environment Variables (Backend)

- `ACCESS_TOKEN`
- `META_APP_ID`
- `META_APP_SECRET`
- `ACCESS_USER`
- `ACCESS_PASS`

Optional:
- `ACCESS_TOKEN_SECRET` (defaults to `ACCESS_PASS`)
- `ACCESS_TOKEN_MAX_AGE_SECONDS` (defaults to 7 days)

## Local Development

### Backend

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Backend runs on `http://127.0.0.1:5001`.

### Frontend

```bash
cd frontend
npm install
npm run dev
```

Set `VITE_API_URL` in `frontend/.env.development` if needed.
Default API URL is `http://127.0.0.1:5001`.

## API Endpoints

- `GET /api/health`
- `GET /`
- `GET /api/auth/status`
- `POST /api/auth/login`
- `GET /api/report/<campaign_id>`
