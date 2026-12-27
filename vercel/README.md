# VyaparFlow — Vercel Deployment Directory

Set **Root Directory = `vercel`** in your Vercel Project Settings when importing from GitHub.

- **Static Frontend**: `public/index.html`, `public/favicon.svg`, `public/favicon.ico`, `public/static/style.css`, `public/static/app.js`
- **Python Serverless API**: `api/index.py` (Vercel's Python framework preset routes `/api/*` directly to `api/index.py` with the original request path preserved — no rewrite rule is needed in `vercel.json`)
- **Database**: Auto-initializes SQLite at `/tmp/vyaparflow.db` on cold start with sample Nepalese SME data (Admin: `admin`/`admin123`, Cashier: `cashier`/`cashier123`).
