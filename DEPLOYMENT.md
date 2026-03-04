# 🚀 Deployment Guide

This guide details how to deploy your **Meta Ads QA Assistant** for free using **Vercel** (Frontend) and **Render** (Backend).

> **Note on Repository Structure (Monorepo):**
> Your project is a "monorepo" (both frontend and backend in one GitHub repo). This is fully supported!
> *   **Render** will ignore the `frontend` folder because we set the **Root Directory** to `backend`.
> *   **Vercel** will ignore the `backend` folder because we set the **Root Directory** to `frontend`.
> You simply connect the **same GitHub repository** to both services.

## 1. Backend Deployment (Render)

We will use [Render](https://render.com/) for the Flask backend.

1.  **Push your code to GitHub** (if you haven't already).
2.  **Create a Web Service on Render**:
    *   Go to the Render Dashboard and click **New +** -> **Web Service**.
    *   Connect your GitHub repository.
    *   **Root Directory**: `backend`
    *   **Runtime**: `Python 3`
    *   **Build Command**: `pip install -r requirements.txt`
    *   **Start Command**: `gunicorn app:app`
    *   **Instance Type**: Select **Free**.
3.  **Environment Variables**:
    *   Scroll down to the "Environment Variables" section.
    *   Add the following keys from your local `.env`:
        *   `ACCESS_TOKEN`
        *   `META_APP_ID`
        *   `META_APP_SECRET`
        *   `ACCESS_USER` (optional, username for app login)
        *   `ACCESS_PASS` (optional, password for app login)
4.  **Deploy**: Click **Create Web Service**.
5.  **Copy the URL**: Once deployed, Render will give you a URL (e.g., `https://qa-assistant-backend.onrender.com`). **Save this URL.**

> **Note:** The free tier on Render spins down after 15 minutes of inactivity. The first request after a break may take ~50 seconds to load.

## 2. Frontend Deployment (Vercel)

We will use [Vercel](https://vercel.com/) for the React frontend.

1.  **Install Vercel CLI** (Optional but recommended): `npm i -g vercel`
2.  **Deploy via Dashboard**:
    *   Go to [Vercel](https://vercel.com/) and click **Add New** -> **Project**.
    *   Import your GitHub repository.
    *   **Root Directory**: Click "Edit" and select `frontend`.
    *   **Framework Preset**: It should auto-detect `Vite`.
3.  **Environment Variables**:
    *   Expand the **Environment Variables** section.
    *   Key: `VITE_API_URL`
    *   Value: The **Render URL** you copied earlier (e.g., `https://qa-assistant-backend.onrender.com`).
4.  **Deploy**: Click **Deploy**.

## 3. Custom Domain (Optional)

You mentioned you have a domain with Google Workspace. You can easily use a subdomain (e.g., `qa.yourdomain.com`) for this app without affecting your email.

1.  **In Vercel**: Go to your Project Settings -> **Domains**.
2.  **Add Domain**: Enter your desired subdomain (e.g., `qa.yourcompany.com`).
3.  **Configure DNS**: Vercel will give you a **CNAME** record (e.g., `cname.vercel-dns.com`).
4.  **Go to your DNS Provider** (where you bought the domain):
    *   Add a new **CNAME** record.
    *   **Name**: `qa` (or whatever subdomain you chose).
    *   **Value/Target**: The value Vercel gave you.
    *   **Do NOT touch your MX records** (these are for Google Workspace/Email).

> **Pro Tip:** You can reuse your domain for other projects!
> *   `qa.yourdomain.com` -> Vercel (Project A)
> *   `dashboard.yourdomain.com` -> Heroku (Project B)
> *   `api.yourdomain.com` -> AWS (Project C)
> Each subdomain is a separate DNS record, so they can point to completely different hosting providers.

## 4. Local Development

To run the project locally after these changes:

1.  **Backend**:
    ```bash
    cd backend
    source venv/bin/activate  # if using venv
    python app.py
    ```
2.  **Frontend**:
    ```bash
    cd frontend
    npm run dev
    ```
    The frontend will now read from `.env.development` and connect to `http://127.0.0.1:5001`.
