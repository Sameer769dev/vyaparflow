"""Core business logic and Nepal 13% VAT billing services for VyaparFlow."""

import csv
import io
from datetime import datetime, timedelta
from database import get_connection

NEPAL_VAT_RATE = 0.13


def log_audit(conn, user_id, action, entity, details=""):
    conn.execute(
        "INSERT INTO audit_logs (user_id, action, entity, details, created_at) VALUES (?, ?, ?, ?, ?)",
        (user_id, action, entity, details, datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
    )


def get_dashboard_summary(db_path=None):
    conn = get_connection(db_path)
    try:
        today_prefix = datetime.now().strftime("%Y-%m-%d")
        month_prefix = datetime.now().strftime("%Y-%m")

        today_rev = conn.execute(
            "SELECT COALESCE(SUM(grand_total), 0) AS v FROM invoices WHERE created_at LIKE ?",
            (f"{today_prefix}%",),
        ).fetchone()["v"]
        month_rev = conn.execute(
            "SELECT COALESCE(SUM(grand_total), 0) AS v FROM invoices WHERE created_at LIKE ?",
            (f"{month_prefix}%",),
        ).fetchone()["v"]
        month_vat = conn.execute(
            "SELECT COALESCE(SUM(vat_amount), 0) AS v FROM invoices WHERE created_at LIKE ?",
            (f"{month_prefix}%",),
        ).fetchone()["v"]
        inv_value = conn.execute(
            "SELECT COALESCE(SUM(cost_price * stock_qty), 0) AS v FROM products"
        ).fetchone()["v"]
        total_products = conn.execute("SELECT COUNT(*) AS c FROM products").fetchone()["c"]
        low_stock_count = conn.execute(
            "SELECT COUNT(*) AS c FROM products WHERE stock_qty <= reorder_level"
        ).fetchone()["c"]

        # 7-day sales trend
        trend = []
        for i in range(6, -1, -1):
            day = (datetime.now() - timedelta(days=i)).strftime("%Y-%m-%d")
            row = conn.execute(
                "SELECT COALESCE(SUM(grand_total), 0) AS rev, COUNT(*) AS cnt FROM invoices WHERE created_at LIKE ?",
                (f"{day}%",),
            ).fetchone()
            trend.append({"date": day, "revenue": round(row["rev"], 2), "invoices": row["cnt"]})

        # Category inventory valuation
        cat_rows = conn.execute(
            """SELECT c.name, COALESCE(SUM(p.cost_price * p.stock_qty), 0) AS val, COALESCE(SUM(p.stock_qty), 0) AS qty
            FROM categories c LEFT JOIN products p ON c.category_id = p.category_id
            GROUP BY c.category_id ORDER BY val DESC"""
        ).fetchall()
        categories = [dict(r) for r in cat_rows]

        # Low stock items
        low_items = [
            dict(r)
            for r in conn.execute(
                """SELECT p.product_id, p.sku, p.name, p.stock_qty, p.reorder_level, s.name AS supplier_name
                FROM products p JOIN suppliers s ON p.supplier_id = s.supplier_id
                WHERE p.stock_qty <= p.reorder_level ORDER BY p.stock_qty ASC"""
            ).fetchall()
        ]

        # Recent invoices
        recent = [
            dict(r)
            for r in conn.execute(
                "SELECT invoice_id, invoice_no, customer_name, payment_method, grand_total, created_at FROM invoices ORDER BY invoice_id DESC LIMIT 6"
            ).fetchall()
        ]

        return {
            "kpis": {
                "today_revenue": round(today_rev, 2),
                "month_revenue": round(month_rev, 2),
                "month_vat_collected": round(month_vat, 2),
                "inventory_value": round(inv_value, 2),
                "total_products": total_products,
                "low_stock_count": low_stock_count,
            },
            "sales_trend": trend,
            "category_valuation": categories,
            "low_stock_items": low_items,
            "recent_invoices": recent,
        }
    finally:
        conn.close()


def list_products(search="", category_id=None, db_path=None):
    conn = get_connection(db_path)
    try:
        sql = """SELECT p.*, c.name AS category_name, s.name AS supplier_name
                 FROM products p
                 JOIN categories c ON p.category_id = c.category_id
                 JOIN suppliers s ON p.supplier_id = s.supplier_id
                 WHERE 1=1"""
        params = []
        if search:
            sql += " AND (p.name LIKE ? OR p.sku LIKE ?)"
            params.extend([f"%{search}%", f"%{search}%"])
        if category_id:
            sql += " AND p.category_id = ?"
            params.append(int(category_id))
        sql += " ORDER BY p.product_id DESC"
        return [dict(r) for r in conn.execute(sql, params).fetchall()]
    finally:
        conn.close()


def create_product(data, user_id, db_path=None):
    required = ["sku", "name", "category_id", "supplier_id", "cost_price", "unit_price"]
    for f in required:
        if f not in data or str(data[f]).strip() == "":
            raise ValueError(f"Missing required field: {f}")

    cost_price = float(data["cost_price"])
    unit_price = float(data["unit_price"])
    stock_qty = int(data.get("stock_qty", 0))
    reorder_level = int(data.get("reorder_level", 10))
    is_vat = 1 if data.get("is_vat_applicable", True) else 0
    if cost_price < 0 or unit_price < 0 or stock_qty < 0 or reorder_level < 0:
        raise ValueError("Prices and quantities must be non-negative.")

    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn = get_connection(db_path)
    try:
        cur = conn.execute(
            """INSERT INTO products
            (sku, name, category_id, supplier_id, cost_price, unit_price, stock_qty, reorder_level, is_vat_applicable, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                data["sku"].strip().upper(),
                data["name"].strip(),
                int(data["category_id"]),
                int(data["supplier_id"]),
                cost_price,
                unit_price,
                stock_qty,
                reorder_level,
                is_vat,
                now_str,
            ),
        )
        pid = cur.lastrowid
        if stock_qty > 0:
            conn.execute(
                "INSERT INTO stock_movements (product_id, change_qty, movement_type, reference_note, created_by, created_at) VALUES (?, ?, 'RESTOCK', 'Opening stock', ?, ?)",
                (pid, stock_qty, user_id, now_str),
            )
        log_audit(conn, user_id, "CREATE_PRODUCT", "products", f"Created SKU {data['sku'].strip().upper()} ({data['name'].strip()})")
        conn.commit()
        return dict(conn.execute("SELECT * FROM products WHERE product_id = ?", (pid,)).fetchone())
    finally:
        conn.close()


def adjust_stock(product_id, delta_qty, movement_type, note, user_id, db_path=None):
    delta = int(delta_qty)
    if delta == 0:
        raise ValueError("Adjustment quantity cannot be zero.")
    if movement_type not in ("RESTOCK", "ADJUSTMENT"):
        raise ValueError("Invalid movement type.")
    conn = get_connection(db_path)
    try:
        prod = conn.execute("SELECT * FROM products WHERE product_id = ?", (product_id,)).fetchone()
        if not prod:
            raise LookupError("Product not found.")
        new_qty = prod["stock_qty"] + delta
        if new_qty < 0:
            raise ValueError("Resulting stock quantity cannot be negative.")
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        conn.execute(
            "UPDATE products SET stock_qty = ?, updated_at = ? WHERE product_id = ?",
            (new_qty, now_str, product_id),
        )
        conn.execute(
            "INSERT INTO stock_movements (product_id, change_qty, movement_type, reference_note, created_by, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (product_id, delta, movement_type, note or "", user_id, now_str),
        )
        log_audit(conn, user_id, "STOCK_ADJUST", "products", f"SKU {prod['sku']} adjusted by {delta:+d} ({note})")
        conn.commit()
        return {"product_id": product_id, "new_stock_qty": new_qty}
    finally:
        conn.close()


def create_invoice(data, user_id, db_path=None):
    items = data.get("items", [])
    if not items:
        raise ValueError("Invoice must contain at least one item.")
    customer_name = str(data.get("customer_name", "Walk-in Customer")).strip() or "Walk-in Customer"
    customer_pan = str(data.get("customer_pan", "")).strip()
    payment_method = data.get("payment_method", "Cash")
    if payment_method not in ("Cash", "Fonepay/QR", "Card", "Credit"):
        raise ValueError("Unsupported payment method.")
    discount_amount = round(float(data.get("discount_amount", 0) or 0), 2)
    if discount_amount < 0:
        raise ValueError("Discount cannot be negative.")

    conn = get_connection(db_path)
    try:
        conn.execute("BEGIN IMMEDIATE")
        line_records = []
        subtotal = 0.0
        vat_eligible_subtotal = 0.0

        for entry in items:
            pid = int(entry["product_id"])
            qty = int(entry["quantity"])
            if qty <= 0:
                raise ValueError("Item quantity must be greater than zero.")
            prod = conn.execute("SELECT * FROM products WHERE product_id = ?", (pid,)).fetchone()
            if not prod:
                raise LookupError(f"Product ID {pid} not found.")
            if prod["stock_qty"] < qty:
                raise ValueError(f"Insufficient stock for {prod['name']} (Available: {prod['stock_qty']}, Requested: {qty}).")
            line_total = round(prod["unit_price"] * qty, 2)
            subtotal = round(subtotal + line_total, 2)
            if prod["is_vat_applicable"]:
                vat_eligible_subtotal = round(vat_eligible_subtotal + line_total, 2)
            line_records.append((prod, qty, line_total))

        if discount_amount > subtotal:
            raise ValueError("Discount cannot exceed subtotal.")

        taxable_amount = round(max(subtotal - discount_amount, 0.0), 2)
        # Apply proportional discount to VAT-eligible portion
        vat_base = round(taxable_amount * (vat_eligible_subtotal / subtotal), 2) if subtotal > 0 else 0.0
        vat_amount = round(vat_base * NEPAL_VAT_RATE, 2)
        grand_total = round(taxable_amount + vat_amount, 2)

        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        year = datetime.now().strftime("%Y")
        next_seq = conn.execute("SELECT COALESCE(MAX(invoice_id), 0) + 1 AS n FROM invoices").fetchone()["n"]
        invoice_no = f"INV-{year}-{next_seq:04d}"

        cur = conn.execute(
            """INSERT INTO invoices
            (invoice_no, customer_name, customer_pan, payment_method, subtotal, discount_amount, taxable_amount, vat_amount, grand_total, created_by, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (invoice_no, customer_name, customer_pan, payment_method, subtotal, discount_amount, taxable_amount, vat_amount, grand_total, user_id, now_str),
        )
        inv_id = cur.lastrowid

        for prod, qty, line_total in line_records:
            conn.execute(
                "INSERT INTO invoice_items (invoice_id, product_id, quantity, unit_price, line_total) VALUES (?, ?, ?, ?, ?)",
                (inv_id, prod["product_id"], qty, prod["unit_price"], line_total),
            )
            conn.execute(
                "UPDATE products SET stock_qty = stock_qty - ?, updated_at = ? WHERE product_id = ?",
                (qty, now_str, prod["product_id"]),
            )
            conn.execute(
                "INSERT INTO stock_movements (product_id, change_qty, movement_type, reference_note, created_by, created_at) VALUES (?, ?, 'SALE', ?, ?, ?)",
                (prod["product_id"], -qty, invoice_no, user_id, now_str),
            )

        log_audit(conn, user_id, "CREATE_INVOICE", "invoices", f"Issued {invoice_no} for {customer_name} (NPR {grand_total:,.2f})")
        conn.commit()
        return get_invoice_detail(inv_id, db_path=db_path)
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def get_invoice_detail(invoice_id, db_path=None):
    conn = get_connection(db_path)
    try:
        inv = conn.execute(
            """SELECT i.*, u.full_name AS cashier_name
            FROM invoices i JOIN users u ON i.created_by = u.user_id
            WHERE i.invoice_id = ?""",
            (invoice_id,),
        ).fetchone()
        if not inv:
            return None
        items = [
            dict(r)
            for r in conn.execute(
                """SELECT ii.*, p.sku, p.name AS product_name
                FROM invoice_items ii JOIN products p ON ii.product_id = p.product_id
                WHERE ii.invoice_id = ?""",
                (invoice_id,),
            ).fetchall()
        ]
        result = dict(inv)
        result["items"] = items
        return result
    finally:
        conn.close()


def get_sales_report(start_date=None, end_date=None, db_path=None):
    conn = get_connection(db_path)
    try:
        sql = "SELECT * FROM invoices WHERE 1=1"
        params = []
        if start_date:
            sql += " AND substr(created_at, 1, 10) >= ?"
            params.append(start_date)
        if end_date:
            sql += " AND substr(created_at, 1, 10) <= ?"
            params.append(end_date)
        sql += " ORDER BY invoice_id DESC"
        rows = [dict(r) for r in conn.execute(sql, params).fetchall()]
        summary = {
            "invoice_count": len(rows),
            "total_subtotal": round(sum(r["subtotal"] for r in rows), 2),
            "total_discount": round(sum(r["discount_amount"] for r in rows), 2),
            "total_taxable": round(sum(r["taxable_amount"] for r in rows), 2),
            "total_vat": round(sum(r["vat_amount"] for r in rows), 2),
            "total_grand": round(sum(r["grand_total"] for r in rows), 2),
        }
        return {"summary": summary, "invoices": rows}
    finally:
        conn.close()


def export_sales_csv(start_date=None, end_date=None, db_path=None) -> str:
    report = get_sales_report(start_date, end_date, db_path=db_path)
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["Invoice No", "Date", "Customer Name", "Customer PAN", "Payment Method", "Subtotal (NPR)", "Discount (NPR)", "Taxable (NPR)", "VAT 13% (NPR)", "Grand Total (NPR)"])
    for r in report["invoices"]:
        writer.writerow([
            r["invoice_no"], r["created_at"], r["customer_name"], r["customer_pan"],
            r["payment_method"], r["subtotal"], r["discount_amount"],
            r["taxable_amount"], r["vat_amount"], r["grand_total"],
        ])
    return buf.getvalue()
