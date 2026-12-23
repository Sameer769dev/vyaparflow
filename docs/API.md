# REST API Reference

All protected endpoints accept either the `vf_token` `HttpOnly` cookie set by `/api/login` or an `Authorization: Bearer <token>` header.

| Method | Endpoint | Auth / Role | Description |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/login` | Public | Authenticate with `{ "username", "password" }`; returns token & sets cookie. |
| `POST` | `/api/logout` | Public | Clears `vf_token` cookie. |
| `GET` | `/api/me` | Public | Returns `{ "authenticated": true, "user": ... }` if signed in. |
| `GET` | `/api/dashboard` | Any user | KPIs, 7-day sales trend, category valuation, low-stock alerts, recent invoices. |
| `GET` | `/api/products?q=&category_id=` | Any user | List/search products with category and supplier names. |
| `POST` | `/api/products` | `admin` | Create new product SKU (`201 Created`). |
| `POST` | `/api/products/<id>/adjust` | `admin` | Restock or adjust product quantity with stock movement audit entry. |
| `GET` | `/api/categories` | Any user | List product categories. |
| `GET` | `/api/suppliers` | Any user | List registered suppliers. |
| `POST` | `/api/suppliers` | `admin` | Register a new supplier (`201 Created`). |
| `GET` | `/api/invoices?start=&end=` | Any user | Date-filtered sales & 13% VAT summary register. |
| `GET` | `/api/invoices/<id>` | Any user | Full invoice header + line items for Tax Invoice printing. |
| `POST` | `/api/invoices` | Any user | Atomic 13% VAT invoice creation + stock deduction (`201 Created`). |
| `GET` | `/api/export/sales.csv` | Any user | Download Sales & VAT Register as CSV. |
| `GET` | `/api/audit-logs` | `admin` | Retrieve latest 50 system audit log entries. |
