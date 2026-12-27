"""Vercel Python Serverless entry point for VyaparFlow (/api/*)."""

import json
import os
import sys
import threading
import urllib.parse
from datetime import datetime
from http import cookies
from http.server import BaseHTTPRequestHandler

# Ensure sibling modules in vercel/api/ are importable on Vercel
API_DIR = os.path.dirname(os.path.abspath(__file__))
if API_DIR not in sys.path:
    sys.path.insert(0, API_DIR)

from auth import create_token, verify_password, verify_token
from database import get_connection, init_db
from services import (
    adjust_stock,
    create_invoice,
    create_product,
    export_sales_csv,
    get_dashboard_summary,
    get_invoice_detail,
    get_sales_report,
    list_products,
    log_audit,
)

# Vercel serverless filesystem is read-only except /tmp
VERCEL_DB_PATH = os.environ.get("VYAPARFLOW_DB", "/tmp/vyaparflow.db")
_DB_LOCK = threading.Lock()
_DB_READY = False


def _ensure_db():
    global _DB_READY
    if _DB_READY and os.path.exists(VERCEL_DB_PATH):
        return
    with _DB_LOCK:
        if not (_DB_READY and os.path.exists(VERCEL_DB_PATH)):
            init_db(db_path=VERCEL_DB_PATH, seed=True)
            _DB_READY = True


class handler(BaseHTTPRequestHandler):
    """Vercel @vercel/python BaseHTTPRequestHandler entry point."""

    def _send_json(self, data, status=200, extra_headers=None):
        body = json.dumps(data).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        if extra_headers:
            for k, v in extra_headers:
                self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def _send_bytes(self, content: bytes, content_type: str, status=200, extra_headers=None):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(content)))
        if extra_headers:
            for k, v in extra_headers:
                self.send_header(k, v)
        self.end_headers()
        self.wfile.write(content)

    def _read_json(self):
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length) if length > 0 else b"{}"
        return json.loads(raw.decode("utf-8"))

    def _get_user(self):
        auth_hdr = self.headers.get("Authorization", "")
        if auth_hdr.startswith("Bearer "):
            return verify_token(auth_hdr[7:].strip())
        cookie_hdr = self.headers.get("Cookie", "")
        if cookie_hdr:
            c = cookies.SimpleCookie()
            c.load(cookie_hdr)
            if "vf_token" in c:
                return verify_token(c["vf_token"].value)
        return None

    def _require_auth(self, roles=None):
        user = self._get_user()
        if not user:
            self._send_json({"error": "Authentication required."}, status=401)
            return None
        if roles and user["r"] not in roles:
            self._send_json({"error": "Forbidden: insufficient role privileges."}, status=403)
            return None
        return user

    def do_GET(self):
        _ensure_db()
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path.rstrip("/") or "/"
        qs = urllib.parse.parse_qs(parsed.query)

        if path == "/api/health":
            return self._send_json({"status": "ok", "runtime": "vercel-python", "db": VERCEL_DB_PATH})

        if path == "/api/me":
            user = self._get_user()
            if not user:
                return self._send_json({"authenticated": False}, status=200)
            return self._send_json({"authenticated": True, "user": user})

        if path == "/api/dashboard":
            if not self._require_auth():
                return
            return self._send_json(get_dashboard_summary(VERCEL_DB_PATH))

        if path == "/api/products":
            if not self._require_auth():
                return
            q = qs.get("q", [""])[0]
            cat = qs.get("category_id", [None])[0]
            return self._send_json({"products": list_products(q, cat, VERCEL_DB_PATH)})

        if path == "/api/categories":
            if not self._require_auth():
                return
            conn = get_connection(VERCEL_DB_PATH)
            try:
                rows = [dict(r) for r in conn.execute("SELECT * FROM categories ORDER BY name").fetchall()]
                return self._send_json({"categories": rows})
            finally:
                conn.close()

        if path == "/api/suppliers":
            if not self._require_auth():
                return
            conn = get_connection(VERCEL_DB_PATH)
            try:
                rows = [dict(r) for r in conn.execute("SELECT * FROM suppliers ORDER BY supplier_id DESC").fetchall()]
                return self._send_json({"suppliers": rows})
            finally:
                conn.close()

        if path == "/api/invoices":
            if not self._require_auth():
                return
            start = qs.get("start", [None])[0]
            end = qs.get("end", [None])[0]
            return self._send_json(get_sales_report(start, end, VERCEL_DB_PATH))

        if path.startswith("/api/invoices/"):
            if not self._require_auth():
                return
            try:
                inv_id = int(path.rsplit("/", 1)[-1])
            except ValueError:
                return self._send_json({"error": "Invalid invoice ID"}, status=400)
            detail = get_invoice_detail(inv_id, VERCEL_DB_PATH)
            if not detail:
                return self._send_json({"error": "Invoice not found"}, status=404)
            return self._send_json(detail)

        if path == "/api/export/sales.csv":
            if not self._require_auth():
                return
            start = qs.get("start", [None])[0]
            end = qs.get("end", [None])[0]
            csv_text = export_sales_csv(start, end, VERCEL_DB_PATH)
            return self._send_bytes(
                csv_text.encode("utf-8"),
                "text/csv; charset=utf-8",
                extra_headers=[("Content-Disposition", 'attachment; filename="vyaparflow_sales_vat_report.csv"')],
            )

        if path == "/api/audit-logs":
            if not self._require_auth(roles=["admin"]):
                return
            conn = get_connection(VERCEL_DB_PATH)
            try:
                rows = [
                    dict(r)
                    for r in conn.execute(
                        """SELECT a.*, COALESCE(u.username, 'system') AS username
                        FROM audit_logs a LEFT JOIN users u ON a.user_id = u.user_id
                        ORDER BY a.log_id DESC LIMIT 50"""
                    ).fetchall()
                ]
                return self._send_json({"logs": rows})
            finally:
                conn.close()

        self._send_json({"error": "Endpoint not found"}, status=404)

    def do_POST(self):
        _ensure_db()
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path.rstrip("/") or "/"

        if path == "/api/login":
            try:
                body = self._read_json()
            except Exception:
                return self._send_json({"error": "Invalid JSON"}, status=400)
            username = str(body.get("username", "")).strip()
            password = str(body.get("password", ""))
            conn = get_connection(VERCEL_DB_PATH)
            try:
                user = conn.execute(
                    "SELECT * FROM users WHERE username = ? AND is_active = 1", (username,)
                ).fetchone()
                if not user or not verify_password(password, user["password_hash"]):
                    return self._send_json({"error": "Invalid username or password."}, status=401)
                token = create_token(user["user_id"], user["username"], user["role"], user["full_name"])
                log_audit(conn, user["user_id"], "LOGIN", "users", f"User {username} logged in (Vercel)")
                conn.commit()
                return self._send_json(
                    {
                        "token": token,
                        "user": {"uid": user["user_id"], "u": user["username"], "r": user["role"], "n": user["full_name"]},
                    },
                    extra_headers=[("Set-Cookie", f"vf_token={token}; HttpOnly; Path=/; SameSite=Lax")],
                )
            finally:
                conn.close()

        if path == "/api/logout":
            return self._send_json(
                {"status": "logged_out"},
                extra_headers=[("Set-Cookie", "vf_token=; HttpOnly; Path=/; Max-Age=0")],
            )

        if path == "/api/products":
            user = self._require_auth(roles=["admin"])
            if not user:
                return
            try:
                body = self._read_json()
                prod = create_product(body, user["uid"], VERCEL_DB_PATH)
                return self._send_json(prod, status=201)
            except Exception as e:
                return self._send_json({"error": str(e)}, status=400)

        if path == "/api/suppliers":
            user = self._require_auth(roles=["admin"])
            if not user:
                return
            try:
                body = self._read_json()
                for f in ("name", "contact_person", "phone"):
                    if not str(body.get(f, "")).strip():
                        raise ValueError(f"Missing required field: {f}")
                conn = get_connection(VERCEL_DB_PATH)
                try:
                    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    cur = conn.execute(
                        "INSERT INTO suppliers (name, contact_person, phone, email, pan_number, address, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                        (
                            body["name"].strip(),
                            body["contact_person"].strip(),
                            body["phone"].strip(),
                            body.get("email", "").strip(),
                            body.get("pan_number", "").strip(),
                            body.get("address", "").strip(),
                            now_str,
                        ),
                    )
                    log_audit(conn, user["uid"], "CREATE_SUPPLIER", "suppliers", f"Added supplier {body['name'].strip()}")
                    conn.commit()
                    row = dict(conn.execute("SELECT * FROM suppliers WHERE supplier_id = ?", (cur.lastrowid,)).fetchone())
                    return self._send_json(row, status=201)
                finally:
                    conn.close()
            except Exception as e:
                return self._send_json({"error": str(e)}, status=400)

        if path.startswith("/api/products/") and path.endswith("/adjust"):
            user = self._require_auth(roles=["admin"])
            if not user:
                return
            try:
                pid = int(path.split("/")[3])
                body = self._read_json()
                res = adjust_stock(pid, body["change_qty"], body.get("movement_type", "RESTOCK"), body.get("note", ""), user["uid"], VERCEL_DB_PATH)
                return self._send_json(res, status=200)
            except LookupError as e:
                return self._send_json({"error": str(e)}, status=404)
            except Exception as e:
                return self._send_json({"error": str(e)}, status=400)

        if path == "/api/invoices":
            user = self._require_auth(roles=["admin", "cashier"])
            if not user:
                return
            try:
                body = self._read_json()
                inv = create_invoice(body, user["uid"], VERCEL_DB_PATH)
                return self._send_json(inv, status=201)
            except LookupError as e:
                return self._send_json({"error": str(e)}, status=404)
            except Exception as e:
                return self._send_json({"error": str(e)}, status=400)

        self._send_json({"error": "Endpoint not found"}, status=404)
