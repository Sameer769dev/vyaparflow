"""Automated unit and integration test suite for VyaparFlow (IT 352)."""

import importlib.util
import json
import os
import sys
import tempfile
import threading
import unittest
import urllib.request
import urllib.error
from http.server import ThreadingHTTPServer

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT_DIR)

from app import VyaparFlowHandler
from auth import hash_password, verify_password, create_token, verify_token
from database import init_db
from services import create_invoice, adjust_stock, export_sales_csv, get_dashboard_summary


class VyaparFlowTestSuite(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ["VYAPARFLOW_QUIET"] = "1"
        cls.tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        cls.tmp.close()
        cls.db_path = cls.tmp.name
        init_db(db_path=cls.db_path, seed=True)
        VyaparFlowHandler.db_path = cls.db_path
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), VyaparFlowHandler)
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base = f"http://127.0.0.1:{cls.port}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        if os.path.exists(cls.db_path):
            os.remove(cls.db_path)

    def _req(self, method, path, data=None, token=None):
        headers = {"Content-Type": "application/json"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        body = json.dumps(data).encode("utf-8") if data is not None else None
        req = urllib.request.Request(self.base + path, data=body, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req) as resp:
                return resp.status, resp.read().decode("utf-8")
        except urllib.error.HTTPError as e:
            return e.code, e.read().decode("utf-8")

    def _login(self, username, password):
        status, body = self._req("POST", "/api/login", {"username": username, "password": password})
        return status, json.loads(body)

    def test_01_password_hashing_and_verification(self):
        h = hash_password("SecurePass@2026")
        self.assertTrue(verify_password("SecurePass@2026", h))
        self.assertFalse(verify_password("WrongPass", h))

    def test_02_token_signing_and_tamper_rejection(self):
        tok = create_token(1, "admin", "admin", "Store Admin")
        payload = verify_token(tok)
        self.assertIsNotNone(payload)
        self.assertEqual(payload["u"], "admin")
        self.assertIsNone(verify_token(tok + "tampered"))

    def test_03_login_valid_and_invalid(self):
        st, res = self._login("admin", "admin123")
        self.assertEqual(st, 200)
        self.assertIn("token", res)
        st_bad, _ = self._login("admin", "wrong")
        self.assertEqual(st_bad, 401)

    def test_04_unauthenticated_access_blocked(self):
        st, _ = self._req("GET", "/api/dashboard")
        self.assertEqual(st, 401)

    def test_05_rbac_cashier_blocked_from_admin_endpoints(self):
        _, res = self._login("cashier", "cashier123")
        tok = res["token"]
        st_audit, _ = self._req("GET", "/api/audit-logs", token=tok)
        self.assertEqual(st_audit, 403)
        st_prod, _ = self._req("POST", "/api/products", {"sku": "X1", "name": "Test"}, token=tok)
        self.assertEqual(st_prod, 403)

    def test_06_admin_create_product_and_restock(self):
        _, res = self._login("admin", "admin123")
        tok = res["token"]
        st, body = self._req("POST", "/api/products", {
            "sku": "TST-100", "name": "HDMI Cable 2m", "category_id": 2, "supplier_id": 1,
            "cost_price": 300, "unit_price": 500, "stock_qty": 10, "reorder_level": 5
        }, token=tok)
        self.assertEqual(st, 201)
        pid = json.loads(body)["product_id"]
        adj = adjust_stock(pid, 15, "RESTOCK", "New shipment", 1, db_path=self.db_path)
        self.assertEqual(adj["new_stock_qty"], 25)

    def test_07_nepal_13_percent_vat_billing_and_stock_deduction(self):
        _, res = self._login("cashier", "cashier123")
        tok = res["token"]
        st, body = self._req("POST", "/api/invoices", {
            "customer_name": "Kaski Traders",
            "customer_pan": "605554433",
            "payment_method": "Fonepay/QR",
            "discount_amount": 100.0,
            "items": [{"product_id": 1, "quantity": 2}],  # 2 * 650 = 1300; taxable = 1200; VAT = 156; total = 1356
        }, token=tok)
        self.assertEqual(st, 201)
        inv = json.loads(body)
        self.assertEqual(inv["subtotal"], 1300.0)
        self.assertEqual(inv["taxable_amount"], 1200.0)
        self.assertEqual(inv["vat_amount"], 156.0)
        self.assertEqual(inv["grand_total"], 1356.0)

    def test_08_insufficient_stock_rejected_atomically(self):
        with self.assertRaises(ValueError):
            create_invoice({"customer_name": "Bulk Buyer", "items": [{"product_id": 1, "quantity": 9999}]}, 1, db_path=self.db_path)

    def test_09_dashboard_and_csv_export(self):
        dash = get_dashboard_summary(db_path=self.db_path)
        self.assertGreater(dash["kpis"]["inventory_value"], 0)
        self.assertEqual(len(dash["sales_trend"]), 7)
        csv_text = export_sales_csv(db_path=self.db_path)
        self.assertIn("Invoice No,Date,Customer Name", csv_text)
        self.assertIn("Kaski Traders", csv_text)

    def test_10_favicons_served(self):
        for path, expected_ct in (("/favicon.ico", "image/x-icon"), ("/favicon.svg", "image/svg+xml")):
            with urllib.request.urlopen(self.base + path) as resp:
                self.assertEqual(resp.status, 200)
                self.assertEqual(resp.headers.get("Content-Type"), expected_ct)
                data = resp.read()
                self.assertGreater(len(data), 0)
                if path == "/favicon.ico":
                    self.assertEqual(data[:4], b"\x00\x00\x01\x00")

    def test_11_vercel_config_has_no_api_index_rewrite(self):
        cfg_path = os.path.join(ROOT_DIR, "vercel", "vercel.json")
        with open(cfg_path, "r", encoding="utf-8") as f:
            cfg = json.load(f)
        rewrites = cfg.get("rewrites", [])
        for rule in rewrites:
            self.assertNotEqual(rule.get("destination"), "/api/index")

    def test_12_vercel_handler_health_me_and_login(self):
        vercel_api_path = os.path.join(ROOT_DIR, "vercel", "api", "index.py")
        saved_path = list(sys.path)
        saved_modules = {k: sys.modules[k] for k in ("auth", "database", "services") if k in sys.modules}
        tmp_db = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        tmp_db.close()
        server = None
        try:
            for k in ("auth", "database", "services"):
                sys.modules.pop(k, None)
            spec = importlib.util.spec_from_file_location("vercel_api_index", vercel_api_path)
            vercel_index = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(vercel_index)
            vercel_index.VERCEL_DB_PATH = tmp_db.name
            vercel_index._DB_READY = False

            server = ThreadingHTTPServer(("127.0.0.1", 0), vercel_index.handler)
            port = server.server_address[1]
            t = threading.Thread(target=server.serve_forever, daemon=True)
            t.start()
            base = f"http://127.0.0.1:{port}"

            with urllib.request.urlopen(base + "/api/health") as resp:
                self.assertEqual(resp.status, 200)
                self.assertEqual(json.loads(resp.read().decode("utf-8"))["status"], "ok")

            with urllib.request.urlopen(base + "/api/me") as resp:
                self.assertEqual(resp.status, 200)
                self.assertFalse(json.loads(resp.read().decode("utf-8"))["authenticated"])

            req = urllib.request.Request(
                base + "/api/login",
                data=json.dumps({"username": "admin", "password": "admin123"}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req) as resp:
                self.assertEqual(resp.status, 200)
                body = json.loads(resp.read().decode("utf-8"))
                self.assertIn("token", body)
                self.assertEqual(body["user"]["u"], "admin")
        finally:
            if server is not None:
                server.shutdown()
                server.server_close()
            sys.path[:] = saved_path
            for k in ("auth", "database", "services"):
                sys.modules.pop(k, None)
            sys.modules.update(saved_modules)
            if os.path.exists(tmp_db.name):
                os.remove(tmp_db.name)


if __name__ == "__main__":
    unittest.main(verbosity=2)
