"""Database layer for VyaparFlow (SQLite 3, 3NF normalized schema)."""

import os
import sqlite3
from datetime import datetime, timedelta
from auth import hash_password

DEFAULT_DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "vyaparflow.db")


def get_connection(db_path=None):
    path = db_path or os.environ.get("VYAPARFLOW_DB", DEFAULT_DB_PATH)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE,
    full_name TEXT NOT NULL,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL CHECK(role IN ('admin', 'cashier')),
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS categories (
    category_id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    description TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS suppliers (
    supplier_id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    contact_person TEXT NOT NULL,
    phone TEXT NOT NULL,
    email TEXT DEFAULT '',
    pan_number TEXT DEFAULT '',
    address TEXT DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS products (
    product_id INTEGER PRIMARY KEY AUTOINCREMENT,
    sku TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    category_id INTEGER NOT NULL,
    supplier_id INTEGER NOT NULL,
    cost_price REAL NOT NULL CHECK(cost_price >= 0),
    unit_price REAL NOT NULL CHECK(unit_price >= 0),
    stock_qty INTEGER NOT NULL DEFAULT 0 CHECK(stock_qty >= 0),
    reorder_level INTEGER NOT NULL DEFAULT 10 CHECK(reorder_level >= 0),
    is_vat_applicable INTEGER NOT NULL DEFAULT 1,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (category_id) REFERENCES categories(category_id) ON DELETE RESTRICT,
    FOREIGN KEY (supplier_id) REFERENCES suppliers(supplier_id) ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS invoices (
    invoice_id INTEGER PRIMARY KEY AUTOINCREMENT,
    invoice_no TEXT NOT NULL UNIQUE,
    customer_name TEXT NOT NULL,
    customer_pan TEXT DEFAULT '',
    payment_method TEXT NOT NULL CHECK(payment_method IN ('Cash', 'Fonepay/QR', 'Card', 'Credit')),
    subtotal REAL NOT NULL,
    discount_amount REAL NOT NULL DEFAULT 0,
    taxable_amount REAL NOT NULL,
    vat_amount REAL NOT NULL,
    grand_total REAL NOT NULL,
    created_by INTEGER NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (created_by) REFERENCES users(user_id) ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS invoice_items (
    item_id INTEGER PRIMARY KEY AUTOINCREMENT,
    invoice_id INTEGER NOT NULL,
    product_id INTEGER NOT NULL,
    quantity INTEGER NOT NULL CHECK(quantity > 0),
    unit_price REAL NOT NULL,
    line_total REAL NOT NULL,
    FOREIGN KEY (invoice_id) REFERENCES invoices(invoice_id) ON DELETE CASCADE,
    FOREIGN KEY (product_id) REFERENCES products(product_id) ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS stock_movements (
    movement_id INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id INTEGER NOT NULL,
    change_qty INTEGER NOT NULL,
    movement_type TEXT NOT NULL CHECK(movement_type IN ('RESTOCK', 'SALE', 'ADJUSTMENT')),
    reference_note TEXT DEFAULT '',
    created_by INTEGER NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (product_id) REFERENCES products(product_id) ON DELETE RESTRICT,
    FOREIGN KEY (created_by) REFERENCES users(user_id) ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS audit_logs (
    log_id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    action TEXT NOT NULL,
    entity TEXT NOT NULL,
    details TEXT DEFAULT '',
    created_at TEXT NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE SET NULL
);

CREATE INDEX IF NOT EXISTS idx_products_category ON products(category_id);
CREATE INDEX IF NOT EXISTS idx_products_sku ON products(sku);
CREATE INDEX IF NOT EXISTS idx_invoices_date ON invoices(created_at);
CREATE INDEX IF NOT EXISTS idx_stock_product ON stock_movements(product_id);
"""


def init_db(db_path=None, seed=True):
    conn = get_connection(db_path)
    try:
        conn.executescript(SCHEMA_SQL)
        conn.commit()
        if seed:
            seed_sample_data(conn)
    finally:
        conn.close()


def seed_sample_data(conn):
    existing = conn.execute("SELECT COUNT(*) AS c FROM users").fetchone()["c"]
    if existing > 0:
        return

    now = datetime.now()
    now_str = now.strftime("%Y-%m-%d %H:%M:%S")

    users = [
        ("admin", "Store Administrator", hash_password("admin123"), "admin", 1, now_str),
        ("cashier", "POS Cashier", hash_password("cashier123"), "cashier", 1, now_str),
    ]
    conn.executemany(
        "INSERT INTO users (username, full_name, password_hash, role, is_active, created_at) VALUES (?, ?, ?, ?, ?, ?)",
        users,
    )

    categories = [
        ("Office Stationery", "Paper, pens, files, and everyday office supplies"),
        ("Computer Accessories", "Keyboards, mice, cables, and storage devices"),
        ("Printing & Toners", "Laser toners, ink cartridges, and thermal rolls"),
        ("Networking Gear", "Routers, switches, and patch cables"),
    ]
    conn.executemany("INSERT INTO categories (name, description) VALUES (?, ?)", categories)

    suppliers = [
        ("Himalayan Tech Distributors", "Ramesh Adhikari", "9851001122", "sales@himalayantech.com.np", "601234567", "New Road, Kathmandu", now_str),
        ("Gandaki Paper & Stationery House", "Sita Gurung", "9846002233", "orders@gandakipaper.com.np", "602345678", "Mahendrapul, Pokhara", now_str),
        ("Everest Netcom Pvt. Ltd.", "Bikash Shrestha", "9851103344", "info@everestnetcom.com.np", "603456789", "Putalisadak, Kathmandu", now_str),
    ]
    conn.executemany(
        "INSERT INTO suppliers (name, contact_person, phone, email, pan_number, address, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
        suppliers,
    )

    products = [
        ("STN-001", "A4 Photocopy Paper 75gsm (Ream)", 1, 2, 520.0, 650.0, 48, 15, 1, now_str),
        ("STN-002", "Gel Pen Box (12 pcs, Blue)", 1, 2, 180.0, 260.0, 32, 10, 1, now_str),
        ("STN-003", "Lever Arch Box File", 1, 2, 145.0, 210.0, 8, 12, 1, now_str),
        ("ACC-001", "Wireless Optical Mouse", 2, 1, 680.0, 950.0, 24, 8, 1, now_str),
        ("ACC-002", "Mechanical USB Keyboard", 2, 1, 1850.0, 2450.0, 6, 8, 1, now_str),
        ("ACC-003", "64GB USB 3.2 Flash Drive", 2, 1, 720.0, 1050.0, 19, 10, 1, now_str),
        ("PRT-001", "HP 85A Compatible Toner Cartridge", 3, 1, 1250.0, 1750.0, 5, 10, 1, now_str),
        ("PRT-002", "Thermal POS Receipt Roll (Pack of 10)", 3, 2, 650.0, 900.0, 28, 10, 1, now_str),
        ("NET-001", "Dual-Band Wi-Fi 6 Router", 4, 3, 3900.0, 4950.0, 11, 5, 1, now_str),
        ("NET-002", "Cat6 Patch Cable (5 Meter)", 4, 3, 210.0, 320.0, 40, 15, 1, now_str),
    ]
    conn.executemany(
        """INSERT INTO products
        (sku, name, category_id, supplier_id, cost_price, unit_price, stock_qty, reorder_level, is_vat_applicable, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        products,
    )

    sample_sales = [
        (6, "INV-2026-0001", "Pokhara Valley Traders", "604512389", "Fonepay/QR", [(1, 4, 650.0), (2, 2, 260.0)], 100.0),
        (5, "INV-2026-0002", "Annapurna Book & Cyber", "605623490", "Cash", [(4, 2, 950.0), (6, 3, 1050.0)], 0.0),
        (4, "INV-2026-0003", "Lakeside Hospitality Pvt. Ltd.", "606734501", "Card", [(9, 1, 4950.0), (10, 5, 320.0)], 250.0),
        (3, "INV-2026-0004", "Walk-in Customer", "", "Cash", [(1, 2, 650.0), (8, 2, 900.0)], 0.0),
        (2, "INV-2026-0005", "Machhapuchhre Academy", "607845612", "Fonepay/QR", [(1, 6, 650.0), (7, 2, 1750.0)], 200.0),
        (1, "INV-2026-0006", "Kalika Hardware & Suppliers", "608956723", "Credit", [(5, 2, 2450.0), (4, 2, 950.0)], 300.0),
        (0, "INV-2026-0007", "Sagarmatha Consultancy", "609067834", "Fonepay/QR", [(1, 3, 650.0), (3, 4, 210.0), (10, 3, 320.0)], 50.0),
    ]

    for days_ago, inv_no, cust, pan, method, items, disc in sample_sales:
        ts = (now - timedelta(days=days_ago)).strftime("%Y-%m-%d 11:30:00")
        subtotal = round(sum(q * p for _, q, p in items), 2)
        taxable = round(max(subtotal - disc, 0.0), 2)
        vat = round(taxable * 0.13, 2)
        total = round(taxable + vat, 2)
        cur = conn.execute(
            """INSERT INTO invoices
            (invoice_no, customer_name, customer_pan, payment_method, subtotal, discount_amount, taxable_amount, vat_amount, grand_total, created_by, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (inv_no, cust, pan, method, subtotal, disc, taxable, vat, total, 1, ts),
        )
        inv_id = cur.lastrowid
        for pid, qty, price in items:
            conn.execute(
                "INSERT INTO invoice_items (invoice_id, product_id, quantity, unit_price, line_total) VALUES (?, ?, ?, ?, ?)",
                (inv_id, pid, qty, price, round(qty * price, 2)),
            )
            conn.execute(
                "INSERT INTO stock_movements (product_id, change_qty, movement_type, reference_note, created_by, created_at) VALUES (?, ?, 'SALE', ?, 1, ?)",
                (pid, -qty, inv_no, ts),
            )

    conn.execute(
        "INSERT INTO audit_logs (user_id, action, entity, details, created_at) VALUES (1, 'SYSTEM_INIT', 'database', 'Initialized VyaparFlow database with sample Nepalese SME data', ?)",
        (now_str,),
    )
    conn.commit()
