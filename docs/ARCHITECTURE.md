# System Architecture

VyaparFlow uses a clean **Three-Tier Architecture** separating presentation, business rules, and data persistence:

![Three-Tier System Architecture](diagrams/fig_2_2_architecture.png)

## 1. Presentation Tier
- Responsive Single-Page Application (`index.html`, `style.css`, `app.js`).
- Inline SVG 7-day sales bar chart (no external Chart.js CDN required).
- CSS `@media print` styling for clean A4/thermal Nepal Tax Invoices.

## 2. Application & Business Logic Tier
- **`app.py` / `vercel/api/index.py`**: HTTP REST router enforcing authentication (`401`) and Admin/Cashier RBAC (`403`).
- **`auth.py`**: 100,000-iteration PBKDF2-SHA256 password hashing with random 16-byte salts + 8-hour HMAC-SHA256 signed tokens.
- **`services.py`**: Atomic `BEGIN IMMEDIATE` invoice transactions guaranteeing stock validation, 13% VAT computation, inventory deduction, and audit logging succeed or roll back together.

## 3. Data Persistence Tier
- SQLite 3 with `PRAGMA foreign_keys = ON` and indexed lookups on SKU and invoice dates.

![Context Diagram (Level-0 DFD)](diagrams/fig_2_3_dfd0.png)
