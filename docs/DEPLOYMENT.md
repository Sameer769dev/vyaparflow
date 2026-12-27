# GitHub & Vercel Deployment Guide

## 1. Push to GitHub
```bash
# Inside the unzipped repository folder
git init
git add .
git commit -m "Initial commit: VyaparFlow TU BIM IT 352 project with Vercel hosting"
git branch -M main
git remote add origin https://github.com/<your-username>/vyaparflow.git
git push -u origin main
```

GitHub Actions (`.github/workflows/ci.yml`) will automatically run all 12 automated tests on your push.

## 2. Host on Vercel from GitHub (Using the `vercel/` Folder)
1. Sign in to [Vercel](https://vercel.com) with your GitHub account.
2. Click **Add New → Project** and select your `vyaparflow` repository.
3. In **Configure Project**, find **Root Directory**, click **Edit**, and enter:
   ```text
   vercel
   ```
4. Optional: Under **Environment Variables**, add `VYAPARFLOW_SECRET` with a long random string.
5. Click **Deploy**.

### How the `vercel/` Folder Works
- `vercel/public/` serves the SPA frontend (`index.html`, `favicon.svg`, `favicon.ico`, `static/style.css`, `static/app.js`) via Vercel's global CDN.
- `vercel/vercel.json` leaves routing un-rewritten so Vercel's Python framework preset routes `/api/*` directly to `vercel/api/index.py` with the original request path preserved. (An internal rewrite to `/api/index` would replace the request path and cause 404s.)
- `vercel/api/index.py` exposes Vercel's native `handler(BaseHTTPRequestHandler)` and initializes SQLite at `/tmp/vyaparflow.db` (the writable directory on Vercel Serverless) with pre-seeded Nepalese SME demo data on cold start.
- **Note**: Serverless `/tmp` storage resets on cold starts, which is ideal for live demonstrations and TU defense previews. For permanent multi-branch cloud storage in production, connect an external PostgreSQL or Turso/LibSQL database.
