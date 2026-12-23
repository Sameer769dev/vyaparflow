# Database Schema (3NF SQLite 3)

![Entity-Relationship Diagram](diagrams/fig_2_4_erd.png)

| Table | Primary Key | Foreign Keys | Description |
| :--- | :--- | :--- | :--- |
| `users` | `user_id` | — | Credentials (`pbkdf2_sha256$salt$hash`) and role (`admin`, `cashier`). |
| `categories` | `category_id` | — | Product classification groups. |
| `suppliers` | `supplier_id` | — | Vendor contacts, phone, PAN, and address. |
| `products` | `product_id` | `category_id`, `supplier_id` | SKU, cost/selling price, stock quantity, reorder level, VAT flag. |
| `invoices` | `invoice_id` | `created_by` | Invoice header, Buyer PAN, subtotal, discount, taxable, 13% VAT, grand total. |
| `invoice_items` | `item_id` | `invoice_id`, `product_id` | Snapshot unit price and quantity per invoice line. |
| `stock_movements` | `movement_id` | `product_id`, `created_by` | Immutable audit ledger (`RESTOCK`, `SALE`, `ADJUSTMENT`). |
| `audit_logs` | `log_id` | `user_id` | Security and operational event trail. |
