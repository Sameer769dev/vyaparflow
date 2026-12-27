# VyaparFlow  Smart Inventory, Sales & 13% VAT Billing System

![Python](https://img.shields.io/badge/Python-3.9%2B-1E3A5F?logo=python&logoColor=white)
![SQLite](https://img.shields.io/badge/Database-SQLite%203%20(3NF)-0F766E)
![Vercel](https://img.shields.io/badge/Deploy-Vercel%20Ready-000000?logo=vercel)
![License](https://img.shields.io/badge/License-MIT-blue)

**VyaparFlow** is a lightweight, offline-capable, zero-dependency web application built for Nepalese Small and Medium Enterprises (SMEs). Developed in partial fulfillment of **IT 352: Project (BIM 6th Semester)** under the **Faculty of Management, Tribhuvan University**.

| Academic Metadata | Details |
| :--- | :--- |
| **Course** | IT 352: Project (Bachelor of Information Management  6th Semester) |
| **College** | Aarambha College, Bharatpur, Chitwan, Nepal |
| **University** | Faculty of Management, Tribhuvan University |
| **Project Members** | Samir Baral (T.U. Reg. `7-2-1234-104-2023`, Roll `16595/23`)<br>Santosh Subedi (T.U. Reg. `7-2-1234-103-2024`, Roll `16600/23`) |
| **Project Supervisor** | Prithivi Raj Paneru |

---

## Key Features
- **Executive Dashboard**: Real-time NPR KPIs (Today's Revenue, Monthly Revenue, 13% VAT Collected, Inventory Valuation, Low-Stock Alerts) and a 7-day SVG sales trend chart.
- **Nepal 13% VAT POS Billing**: Multi-item cart, discount calculation, Buyer PAN capture, Fonepay/QR/Cash/Card/Credit payment tracking, atomic stock deduction (`BEGIN IMMEDIATE`), and printable A4/thermal Tax Invoices.
- **Inventory & Supplier Management**: 3NF SQLite catalog with unique SKU enforcement, live search, supplier PAN records, reorder thresholds, and immutable `stock_movements` ledger.
- **Security & RBAC**: PBKDF2-SHA256 salted password hashing (100,000 iterations), HMAC-SHA256 signed `HttpOnly` session tokens, Admin vs. Cashier role isolation, and full `audit_logs`.
- **Sales & VAT Register Export**: Date-range filtering and one-click CSV export for IRD VAT reconciliation.
- **Vercel Hosting Folder (`vercel/`)**: Self-contained serverless Python + static asset setup ready to deploy directly from GitHub.

---

## Repository Structure
```text
vyaparflow/
├── .github/workflows/ci.yml   # GitHub Actions CI (runs all 12 tests on push/PR)
├── docs/                      # Architecture, API, Database, Deployment & Diagrams
│   ├── ARCHITECTURE.md
│   ├── API.md
│   ├── DATABASE.md
│   ├── DEPLOYMENT.md
│   └── diagrams/              # Gantt, 3-Tier Architecture, DFD-0, ER Diagram
├── vercel/                    # Dedicated folder for hosting on Vercel from GitHub
│   ├── vercel.json            # Vercel config (direct Python /api/* routing)
│   ├── requirements.txt
│   ├── README.md
│   ├── api/                   # Vercel Python Serverless Function + backend modules
│   └── public/                # Static SPA frontend (index.html, CSS, JS)
├── templates/index.html       # Local SPA template
├── static/                    # Local CSS & JavaScript
├── tests/test_app.py          # 12 automated unit & HTTP integration tests
├── app.py                     # Local multi-threaded HTTP server entry point
├── auth.py                    # PBKDF2-SHA256 hashing & HMAC-SHA256 tokens
├── database.py                # 3NF SQLite schema & Nepalese SME sample seeder
├── services.py                # Business logic, 13% VAT engine & CSV export
├── CHANGELOG.md
├── CONTRIBUTING.md
├── LICENSE
└── README.md
```

---

## Quick Start (Local Development & Defense Demo)

No `pip install` or external database setup is required.

```bash
git clone https://github.com/<your-username>/vyaparflow.git
cd vyaparflow
python3 app.py
```

Open **`http://127.0.0.1:5000`** in your browser.

### Demo Credentials
| Role | Username | Password | Permissions |
| :--- | :--- | :--- | :--- |
| **Administrator** | `admin` | `admin123` | Full access (Dashboard, POS, Inventory, Suppliers, Reports, Audit Logs) |
| **POS Cashier** | `cashier` | `cashier123` | Dashboard, POS & 13% VAT Billing, View Inventory & Reports |

---

## Running Automated Tests
```bash
python3 -m unittest discover -s tests -v
```
Expected output: `Ran 12 tests ... OK` (covers password hashing, token tamper rejection, HTTP 401/403 RBAC, product CRUD, Nepal 13% VAT precision, atomic overselling rollback, CSV export, favicons, and Vercel handler routing).

---

## Deploy to Vercel from GitHub

This repository includes a dedicated **`vercel/`** directory configured for zero-config Vercel deployment:

1. Push this repository to GitHub (see [`docs/DEPLOYMENT.md`](docs/DEPLOYMENT.md)).
2. Go to [vercel.com/new](https://vercel.com/new) and import your GitHub repository.
3. Under **Configure Project → Root Directory**, click **Edit** and select **`vercel`**.
4. Leave Build Command and Output Directory as default (Vercel auto-detects `vercel.json`, `api/index.py`, and `public/`).
5. Click **Deploy**.

> **Note on Persistence:** On Vercel Serverless Functions, SQLite writes to `/tmp/vyaparflow.db` (auto-seeded on cold start), which is ideal for live academic demos and examiner previews. For long-term multi-user cloud persistence, see [`docs/DEPLOYMENT.md`](docs/DEPLOYMENT.md).

---

## Documentation
- [System Architecture](docs/ARCHITECTURE.md)
- [REST API Reference](docs/API.md)
- [3NF Database Schema](docs/DATABASE.md)
- [GitHub & Vercel Deployment Guide](docs/DEPLOYMENT.md)
