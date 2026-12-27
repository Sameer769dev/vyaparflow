const state = { user: null, products: [], categories: [], suppliers: [], cart: [] };

const fmt = (n) => "NPR " + Number(n || 0).toLocaleString("en-NP", { minimumFractionDigits: 2, maximumFractionDigits: 2 });

async function api(url, opts = {}) {
  const res = await fetch(url, {
    headers: { "Content-Type": "application/json", ...(opts.headers || {}) },
    ...opts,
  });
  const data = await res.json();
  if (!res.ok) throw new Error(data.error || "Request failed");
  return data;
}

function toast(msg) {
  const el = document.getElementById("toast");
  el.textContent = msg;
  el.classList.remove("hidden");
  setTimeout(() => el.classList.add("hidden"), 2800);
}

async function init() {
  try {
    const me = await api("/api/me");
    if (me.authenticated) {
      enterApp(me.user);
    }
  } catch (_) { }
}

document.getElementById("login-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  document.getElementById("login-error").textContent = "";
  try {
    const res = await api("/api/login", {
      method: "POST",
      body: JSON.stringify({
        username: document.getElementById("login-username").value,
        password: document.getElementById("login-password").value,
      }),
    });
    enterApp(res.user);
  } catch (err) {
    document.getElementById("login-error").textContent = err.message;
  }
});

document.getElementById("logout-btn").addEventListener("click", async () => {
  await api("/api/logout", { method: "POST" });
  location.reload();
});

function enterApp(user) {
  state.user = user;
  document.getElementById("login-view").classList.add("hidden");
  document.getElementById("app-view").classList.remove("hidden");
  document.getElementById("user-badge").textContent = `${user.n} (${user.r.toUpperCase()})`;
  document.querySelectorAll(".admin-only").forEach((el) => {
    el.classList.toggle("hidden", user.r !== "admin");
  });
  loadDashboard();
  loadCatalog();
}

document.querySelectorAll(".nav-btn").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".nav-btn").forEach((b) => b.classList.remove("active"));
    btn.classList.add("active");
    const tab = btn.dataset.tab;
    document.querySelectorAll(".tab-panel").forEach((p) => p.classList.add("hidden"));
    document.getElementById(`tab-${tab}`).classList.remove("hidden");
    document.getElementById("page-title").textContent = btn.textContent;
    if (tab === "dashboard") loadDashboard();
    if (tab === "inventory" || tab === "pos") loadCatalog();
    if (tab === "suppliers") loadSuppliers();
    if (tab === "invoices") loadInvoices();
    if (tab === "audit") loadAudit();
  });
});

async function loadDashboard() {
  const d = await api("/api/dashboard");
  const k = d.kpis;
  document.getElementById("kpi-grid").innerHTML = `
    <div class="kpi-card"><div class="kpi-label">Today's Revenue</div><div class="kpi-value">${fmt(k.today_revenue)}</div></div>
    <div class="kpi-card"><div class="kpi-label">Monthly Revenue</div><div class="kpi-value">${fmt(k.month_revenue)}</div></div>
    <div class="kpi-card"><div class="kpi-label">VAT Collected (13%)</div><div class="kpi-value">${fmt(k.month_vat_collected)}</div></div>
    <div class="kpi-card"><div class="kpi-label">Inventory Valuation</div><div class="kpi-value">${fmt(k.inventory_value)}</div></div>
    <div class="kpi-card"><div class="kpi-label">Low-Stock Alerts</div><div class="kpi-value ${k.low_stock_count > 0 ? "warn" : ""}">${k.low_stock_count} / ${k.total_products}</div></div>
  `;
  renderSalesChart(d.sales_trend);
  document.querySelector("#low-stock-table tbody").innerHTML = d.low_stock_items.length
    ? d.low_stock_items.map((i) => `<tr><td>${i.sku}</td><td>${i.name}</td><td><span class="badge low">${i.stock_qty}</span></td><td>${i.reorder_level}</td></tr>`).join("")
    : `<tr><td colspan="4">All products are above reorder levels.</td></tr>`;
  document.querySelector("#recent-invoices-table tbody").innerHTML = d.recent_invoices
    .map((inv) => `<tr><td>${inv.invoice_no}</td><td>${inv.customer_name}</td><td>${inv.payment_method}</td><td>${inv.created_at.slice(0, 10)}</td><td class="num">${fmt(inv.grand_total)}</td><td><button class="btn ghost" onclick="openInvoice(${inv.invoice_id})">View</button></td></tr>`)
    .join("");
}

function renderSalesChart(trend) {
  const maxVal = Math.max(...trend.map((t) => t.revenue), 1000);
  const w = 520, h = 190, pad = 28;
  const barW = 44, gap = 22;
  const bars = trend.map((t, i) => {
    const bh = Math.round((t.revenue / maxVal) * (h - 55));
    const x = pad + i * (barW + gap);
    const y = h - 28 - bh;
    return `<rect x="${x}" y="${y}" width="${barW}" height="${bh}" rx="5" fill="#1e3a5f"></rect>
            <text x="${x + barW / 2}" y="${h - 10}" text-anchor="middle" font-size="10" fill="#475569">${t.date.slice(5)}</text>
            <text x="${x + barW / 2}" y="${y - 5}" text-anchor="middle" font-size="9" fill="#0f172a">${Math.round(t.revenue)}</text>`;
  }).join("");
  document.getElementById("sales-chart").innerHTML = `<svg viewBox="0 0 ${w} ${h}" width="100%" height="190">${bars}</svg>`;
}

async function loadCatalog(q = "") {
  const [pRes, cRes, sRes] = await Promise.all([
    api(`/api/products?q=${encodeURIComponent(q)}`),
    api("/api/categories"),
    api("/api/suppliers"),
  ]);
  state.products = pRes.products;
  state.categories = cRes.categories;
  state.suppliers = sRes.suppliers;

  document.getElementById("pos-product").innerHTML = state.products
    .map((p) => `<option value="${p.product_id}">${p.sku}  ${p.name} (${fmt(p.unit_price)} | Stock: ${p.stock_qty})</option>`)
    .join("");
  document.getElementById("p-cat").innerHTML = state.categories.map((c) => `<option value="${c.category_id}">${c.name}</option>`).join("");
  document.getElementById("p-sup").innerHTML = state.suppliers.map((s) => `<option value="${s.supplier_id}">${s.name}</option>`).join("");

  const isAdmin = state.user && state.user.r === "admin";
  document.querySelector("#inventory-table tbody").innerHTML = state.products
    .map((p) => `<tr>
      <td>${p.sku}</td><td>${p.name}</td><td>${p.category_name}</td>
      <td class="num">${fmt(p.cost_price)}</td><td class="num">${fmt(p.unit_price)}</td>
      <td class="num">${p.stock_qty}</td>
      <td><span class="badge ${p.stock_qty <= p.reorder_level ? "low" : "ok"}">${p.stock_qty <= p.reorder_level ? "Low Stock" : "Healthy"}</span></td>
      ${isAdmin ? `<td><button class="btn ghost" onclick="quickRestock(${p.product_id})">+10</button></td>` : ""}
    </tr>`).join("");
  renderCart();
}

window.quickRestock = async (pid) => {
  try {
    await api(`/api/products/${pid}/adjust`, {
      method: "POST",
      body: JSON.stringify({ change_qty: 10, movement_type: "RESTOCK", note: "Quick restock +10" }),
    });
    toast("Stock replenished (+10 units)");
    loadCatalog(document.getElementById("inv-search").value);
  } catch (e) { toast(e.message); }
};

document.getElementById("inv-search").addEventListener("input", (e) => loadCatalog(e.target.value));
document.getElementById("show-add-product-btn").addEventListener("click", () => {
  document.getElementById("add-product-form").classList.toggle("hidden");
});
document.getElementById("add-product-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  try {
    await api("/api/products", {
      method: "POST",
      body: JSON.stringify({
        sku: document.getElementById("p-sku").value,
        name: document.getElementById("p-name").value,
        category_id: document.getElementById("p-cat").value,
        supplier_id: document.getElementById("p-sup").value,
        cost_price: document.getElementById("p-cost").value,
        unit_price: document.getElementById("p-price").value,
        stock_qty: document.getElementById("p-qty").value,
        reorder_level: document.getElementById("p-reorder").value,
      }),
    });
    e.target.reset();
    e.target.classList.add("hidden");
    toast("Product added to inventory");
    loadCatalog();
  } catch (err) { toast(err.message); }
});

document.getElementById("pos-add-btn").addEventListener("click", () => {
  const pid = Number(document.getElementById("pos-product").value);
  const qty = Number(document.getElementById("pos-qty").value);
  const prod = state.products.find((p) => p.product_id === pid);
  if (!prod || qty <= 0) return;
  const existing = state.cart.find((c) => c.product_id === pid);
  if (existing) existing.quantity += qty;
  else state.cart.push({ product_id: pid, name: prod.name, unit_price: prod.unit_price, quantity: qty });
  renderCart();
});

document.getElementById("pos-discount").addEventListener("input", renderCart);

function renderCart() {
  document.querySelector("#cart-table tbody").innerHTML = state.cart.length
    ? state.cart.map((c, idx) => `<tr><td>${c.name}</td><td class="num">${fmt(c.unit_price)}</td><td class="num">${c.quantity}</td><td class="num">${fmt(c.unit_price * c.quantity)}</td><td><button class="btn ghost" onclick="removeCart(${idx})">x</button></td></tr>`).join("")
    : `<tr><td colspan="5">No items added yet.</td></tr>`;
  const subtotal = state.cart.reduce((s, c) => s + c.unit_price * c.quantity, 0);
  const discount = Math.min(Number(document.getElementById("pos-discount").value || 0), subtotal);
  const taxable = Math.max(subtotal - discount, 0);
  const vat = taxable * 0.13;
  const grand = taxable + vat;
  document.getElementById("vat-summary").innerHTML = `
    <div>Subtotal: <strong>${fmt(subtotal)}</strong></div>
    <div>Discount: <strong>${fmt(discount)}</strong></div>
    <div>Taxable Amount: <strong>${fmt(taxable)}</strong></div>
    <div>Nepal VAT (13%): <strong>${fmt(vat)}</strong></div>
    <div class="grand">Grand Total: ${fmt(grand)}</div>
  `;
}

window.removeCart = (idx) => { state.cart.splice(idx, 1); renderCart(); };

document.getElementById("pos-checkout-btn").addEventListener("click", async () => {
  if (!state.cart.length) return toast("Add at least one item to bill.");
  try {
    const inv = await api("/api/invoices", {
      method: "POST",
      body: JSON.stringify({
        customer_name: document.getElementById("pos-customer").value || "Walk-in Customer",
        customer_pan: document.getElementById("pos-pan").value,
        payment_method: document.getElementById("pos-payment").value,
        discount_amount: Number(document.getElementById("pos-discount").value || 0),
        items: state.cart.map((c) => ({ product_id: c.product_id, quantity: c.quantity })),
      }),
    });
    state.cart = [];
    document.getElementById("pos-discount").value = 0;
    toast(`Issued ${inv.invoice_no}`);
    loadCatalog();
    showInvoiceModal(inv);
  } catch (err) { toast(err.message); }
});

async function loadSuppliers() {
  const res = await api("/api/suppliers");
  document.querySelector("#suppliers-table tbody").innerHTML = res.suppliers
    .map((s) => `<tr><td>${s.name}</td><td>${s.contact_person}</td><td>${s.phone}</td><td>${s.pan_number || "-"}</td><td>${s.address}</td></tr>`)
    .join("");
}

document.getElementById("show-add-supplier-btn").addEventListener("click", () => {
  document.getElementById("add-supplier-form").classList.toggle("hidden");
});
document.getElementById("add-supplier-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  try {
    await api("/api/suppliers", {
      method: "POST",
      body: JSON.stringify({
        name: document.getElementById("s-name").value,
        contact_person: document.getElementById("s-contact").value,
        phone: document.getElementById("s-phone").value,
        pan_number: document.getElementById("s-pan").value,
        address: document.getElementById("s-address").value,
      }),
    });
    e.target.reset();
    e.target.classList.add("hidden");
    toast("Supplier saved");
    loadSuppliers();
  } catch (err) { toast(err.message); }
});

async function loadInvoices() {
  const start = document.getElementById("rep-start").value;
  const end = document.getElementById("rep-end").value;
  const qs = new URLSearchParams();
  if (start) qs.set("start", start);
  if (end) qs.set("end", end);
  const res = await api(`/api/invoices?${qs.toString()}`);
  const s = res.summary;
  document.getElementById("export-csv-btn").href = `/api/export/sales.csv?${qs.toString()}`;
  document.getElementById("report-summary").innerHTML = `
    <div class="kpi-card"><div class="kpi-label">Invoices</div><div class="kpi-value">${s.invoice_count}</div></div>
    <div class="kpi-card"><div class="kpi-label">Taxable Sales</div><div class="kpi-value">${fmt(s.total_taxable)}</div></div>
    <div class="kpi-card"><div class="kpi-label">13% VAT Output</div><div class="kpi-value">${fmt(s.total_vat)}</div></div>
    <div class="kpi-card"><div class="kpi-label">Gross Revenue</div><div class="kpi-value">${fmt(s.total_grand)}</div></div>
  `;
  document.querySelector("#invoices-table tbody").innerHTML = res.invoices
    .map((i) => `<tr><td>${i.invoice_no}</td><td>${i.created_at.slice(0, 10)}</td><td>${i.customer_name}</td><td>${i.customer_pan || "-"}</td><td>${i.payment_method}</td><td class="num">${fmt(i.taxable_amount)}</td><td class="num">${fmt(i.vat_amount)}</td><td class="num">${fmt(i.grand_total)}</td><td><button class="btn ghost" onclick="openInvoice(${i.invoice_id})">Print</button></td></tr>`)
    .join("");
}
document.getElementById("rep-filter-btn").addEventListener("click", loadInvoices);

async function loadAudit() {
  const res = await api("/api/audit-logs");
  document.querySelector("#audit-table tbody").innerHTML = res.logs
    .map((l) => `<tr><td>${l.created_at}</td><td>${l.username}</td><td>${l.action}</td><td>${l.entity}</td><td>${l.details}</td></tr>`)
    .join("");
}

window.openInvoice = async (id) => {
  const inv = await api(`/api/invoices/${id}`);
  showInvoiceModal(inv);
};

function showInvoiceModal(inv) {
  const rows = inv.items.map((it, i) => `<tr><td>${i + 1}</td><td>${it.sku} - ${it.product_name}</td><td class="num">${it.quantity}</td><td class="num">${fmt(it.unit_price)}</td><td class="num">${fmt(it.line_total)}</td></tr>`).join("");
  document.getElementById("printable-invoice").innerHTML = `
    <div style="text-align:center;border-bottom:2px solid #0f172a;padding-bottom:10px;margin-bottom:14px;">
      <h2>TAX INVOICE</h2>
      <div style="font-size:13px;color:#475569;">VyaparFlow SME Retail &amp; Wholesale | Seller PAN: 600987654</div>
    </div>
    <div style="display:flex;justify-content:space-between;font-size:13px;margin-bottom:12px;">
      <div><strong>Invoice No:</strong> ${inv.invoice_no}<br/><strong>Date:</strong> ${inv.created_at}</div>
      <div><strong>Buyer:</strong> ${inv.customer_name}<br/><strong>Buyer PAN:</strong> ${inv.customer_pan || "N/A"} | <strong>Payment:</strong> ${inv.payment_method}</div>
    </div>
    <table class="data-table"><thead><tr><th>#</th><th>Item</th><th class="num">Qty</th><th class="num">Rate</th><th class="num">Amount</th></tr></thead><tbody>${rows}</tbody></table>
    <div class="vat-summary" style="text-align:right;">
      <div>Subtotal: ${fmt(inv.subtotal)}</div>
      <div>Discount: ${fmt(inv.discount_amount)}</div>
      <div>Taxable Amount: ${fmt(inv.taxable_amount)}</div>
      <div>VAT (13%): ${fmt(inv.vat_amount)}</div>
      <div class="grand">Grand Total: ${fmt(inv.grand_total)}</div>
    </div>
    <div class="no-print" style="display:flex;gap:10px;justify-content:flex-end;">
      <button class="btn primary" onclick="window.print()">Print Tax Invoice</button>
      <button class="btn ghost" onclick="document.getElementById('invoice-modal').classList.add('hidden')">Close</button>
    </div>
  `;
  document.getElementById("invoice-modal").classList.remove("hidden");
}

init();
