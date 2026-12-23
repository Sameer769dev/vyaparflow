# Changelog

## [1.0.0] - 2026-12-23
### Added
- Complete 3NF SQLite 3 schema (8 tables with foreign-key enforcement and sample Nepalese SME data).
- PBKDF2-SHA256 authentication, HMAC-SHA256 signed session tokens, and Admin/Cashier RBAC.
- Point-of-Sale (POS) billing engine with Nepal 13% VAT calculation, Buyer PAN capture, and atomic stock deduction.
- Responsive offline-capable SPA frontend with SVG 7-day sales chart and printable Tax Invoice modal.
- 9 automated unit and HTTP integration tests (`tests/test_app.py`) + GitHub Actions CI workflow.
- Dedicated `vercel/` hosting folder for instant GitHub-to-Vercel deployment.
