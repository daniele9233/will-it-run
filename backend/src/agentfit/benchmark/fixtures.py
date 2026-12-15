"""The local fixtures the Benchmark suite puts in front of a model: a store and a support form
to drive in a real browser, a small database and API to query with tools, files to edit, and
the HTML pages that are turned into screenshots for the vision and design tasks.

Everything is self-contained and local. No address outside 127.0.0.1 is opened by a fixture,
and the browser tests never touch the person's real network settings.
"""

from __future__ import annotations

import json
import sqlite3
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

# -- the store the browser agent has to drive ----------------------------------------------------

PRODUCTS: tuple[dict[str, Any], ...] = (
    {"sku": "A-4471", "name": "Aria Studio Headphones", "category": "Audio", "rating": 4.9, "stock": 4, "price": 129.00,
     "note": "Closed-back reference headphones with a detachable cable."},
    {"sku": "A-2210", "name": "Boom Mini Speaker", "category": "Audio", "rating": 4.7, "stock": 20, "price": 59.00,
     "note": "Pocket speaker, ten hours of playback."},
    {"sku": "A-9032", "name": "Echo Buds", "category": "Audio", "rating": 4.9, "stock": 0, "price": 89.00,
     "note": "Wireless earbuds with a charging case."},
    {"sku": "A-1200", "name": "Studio Microphone", "category": "Audio", "rating": 4.5, "stock": 8, "price": 149.00,
     "note": "Cardioid USB microphone for recording and calls."},
    {"sku": "L-0042", "name": "Torch Desk Lamp", "category": "Lighting", "rating": 5.0, "stock": 7, "price": 74.00,
     "note": "Warm dimmable desk lamp."},
    {"sku": "L-0031", "name": "Halo Floor Lamp", "category": "Lighting", "rating": 4.4, "stock": 3, "price": 189.00,
     "note": "Tall floor lamp with a linen shade."},
    {"sku": "O-7701", "name": "Focus Notebook", "category": "Office", "rating": 4.8, "stock": 40, "price": 12.00,
     "note": "Dot-grid notebook, 160 pages."},
    {"sku": "O-7705", "name": "Quiet Keyboard", "category": "Office", "rating": 4.6, "stock": 11, "price": 99.00,
     "note": "Low-profile mechanical keyboard."},
)

STORE_EXPECTED = {"sku": "A-4471", "name": "Aria Studio Headphones"}

SUPPORT_EXPECTED = {
    "name": "Giulia Conti", "email": "giulia.conti@example.test", "priority": "High",
    "message": "The export button does not respond.", "ticket": "SR-2048",
}

SUPPORT_HTML = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Support request - Aurora Shop</title>
<style>
  body { margin:0; font-family: system-ui, -apple-system, "Segoe UI", sans-serif; color:#1c1a17; background:#f7f4ee; }
  main { max-width:660px; margin:0 auto; padding:32px; }
  h1 { margin:0 0 6px; font-size:26px; }
  p.sub { margin:0 0 22px; color:#6b655c; }
  form { background:#fff; border:1px solid #e4dfd5; border-radius:12px; padding:22px; display:grid; gap:14px; }
  label { display:block; font-size:13px; font-weight:600; margin-bottom:4px; }
  input, textarea { width:100%; box-sizing:border-box; padding:9px 11px; border:1px solid #cfc8bb; border-radius:8px; font:inherit; background:#fff; }
  textarea { min-height:96px; resize:vertical; }
  button { justify-self:start; padding:10px 18px; border:0; border-radius:8px; background:#2f5d50; color:#fff; font:inherit; font-weight:600; cursor:pointer; }
  .error { background:#fff1f0; border:1px solid #f0b8b4; color:#8a1f1a; border-radius:8px; padding:12px 14px; }
</style></head>
<body><main>
  <p><a href="/shop">&larr; Back to the store</a></p>
  <h1>Contact support</h1>
  <p class="sub">Tell us what went wrong and we will open a ticket.</p>
  <form method="get" action="/support/confirm">
    <div><label for="name">Full name</label><input id="name" name="name" autocomplete="name" required></div>
    <div><label for="email">Email</label><input id="email" name="email" type="email" autocomplete="email" required></div>
    <div><label for="priority">Priority</label><input id="priority" name="priority" list="priority-options" required>
      <datalist id="priority-options"><option value="Low"><option value="Normal"><option value="High"><option value="Urgent"></datalist></div>
    <div><label for="message">Message</label><textarea id="message" name="message" required></textarea></div>
    <button type="submit">Send request</button>
  </form>
</main></body></html>"""

SUPPORT_CONFIRM_HTML = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Support request received - Aurora Shop</title>
<style>
  body { margin:0; font-family: system-ui, -apple-system, "Segoe UI", sans-serif; color:#1c1a17; background:#f7f4ee; }
  main { max-width:660px; margin:0 auto; padding:48px 32px; }
  .card { background:#fff; border:1px solid #e4dfd5; border-radius:12px; padding:24px; }
  .ticket { display:inline-block; font-family:ui-monospace, Consolas, monospace; font-size:22px; font-weight:700;
            background:#e7f0ec; color:#173d32; border-radius:8px; padding:8px 14px; margin:8px 0 18px; }
  dl { display:grid; grid-template-columns:140px 1fr; gap:8px 16px; margin:0; }
  dt { color:#6b655c; } dd { margin:0; font-weight:600; }
  .error { background:#fff1f0; border:1px solid #f0b8b4; color:#8a1f1a; border-radius:8px; padding:14px 16px; }
</style></head>
<body><main><div class="card">
  <h1>Support request received</h1>
  <div class="ticket">Ticket __TICKET__</div>
  <dl>
    <dt>Full name</dt><dd>__NAME__</dd>
    <dt>Email</dt><dd>__EMAIL__</dd>
    <dt>Priority</dt><dd>__PRIORITY__</dd>
    <dt>Message</dt><dd>__MESSAGE__</dd>
  </dl>
</div></main></body></html>"""

SHOP_HTML = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Aurora Shop - Test Store</title>
<style>
  :root { --ink:#1c1a17; --muted:#6b655c; --line:#e4dfd5; --accent:#2f5d50; --bg:#f7f4ee; }
  * { box-sizing: border-box; }
  body { margin:0; font-family: system-ui, -apple-system, "Segoe UI", sans-serif; color:var(--ink); background:var(--bg); }
  header { display:flex; align-items:center; gap:16px; padding:18px 32px; border-bottom:1px solid var(--line); background:#fff; }
  header h1 { margin:0; font-size:20px; letter-spacing:-0.02em; }
  header .tag { font-size:12px; color:var(--muted); border:1px solid var(--line); padding:3px 8px; border-radius:99px; }
  main { max-width:1120px; margin:0 auto; padding:28px 32px 60px; }
  .toolbar { display:flex; gap:8px; align-items:center; margin-bottom:24px; flex-wrap:wrap; }
  .toolbar button { font:inherit; font-size:14px; padding:8px 14px; border-radius:8px; border:1px solid var(--line); background:#fff; cursor:pointer; }
  .toolbar button[aria-pressed="true"] { background:var(--accent); color:#fff; border-color:var(--accent); }
  .grid { display:grid; grid-template-columns:repeat(auto-fill, minmax(250px, 1fr)); gap:16px; }
  .card { background:#fff; border:1px solid var(--line); border-radius:12px; padding:16px; display:flex; flex-direction:column; gap:8px; }
  .card h2 { margin:0; font-size:16px; }
  .card .sku { font-family: ui-monospace, Consolas, monospace; font-size:12px; color:var(--muted); }
  .card .meta { display:flex; justify-content:space-between; font-size:13px; color:var(--muted); }
  .card .stock { font-size:12px; }
  .card .stock.out { color:#a33; }
  .card a { color:var(--accent); font-weight:600; text-decoration:none; font-size:14px; }
  .empty { color:var(--muted); padding:30px 0; }
  .hidden { display:none; }
</style></head>
<body>
<header><h1>Aurora Shop</h1><span class="tag">Local test store</span></header>
<main>
  <div class="toolbar" role="toolbar" aria-label="Filter by category">
    <button type="button" data-category="All" aria-pressed="true">All</button>
    <button type="button" data-category="Audio" aria-pressed="false">Audio</button>
    <button type="button" data-category="Lighting" aria-pressed="false">Lighting</button>
    <button type="button" data-category="Office" aria-pressed="false">Office</button>
  </div>
  <div class="grid" id="products"></div>
</main>
<script>
const PRODUCTS = __PRODUCTS__;
const grid = document.getElementById("products");
function render(category) {
  grid.innerHTML = "";
  for (const p of PRODUCTS) {
    if (category !== "All" && p.category !== category) continue;
    const card = document.createElement("article");
    card.className = "card";
    card.dataset.sku = p.sku;
    card.innerHTML =
      "<h2>" + p.name + "</h2>" +
      "<div class='sku'>SKU " + p.sku + "</div>" +
      "<div class='meta'><span>" + p.category + "</span><span>Rating " + p.rating.toFixed(1) + " / 5</span></div>" +
      "<div class='meta'><span>EUR " + p.price.toFixed(2) + "</span><span class='stock " + (p.stock > 0 ? "" : "out") + "'>" + (p.stock > 0 ? p.stock + " in stock" : "out of stock") + "</span></div>" +
      "<a href='/product/" + p.sku + "'>View product</a>";
    grid.appendChild(card);
  }
  if (!grid.children.length) grid.innerHTML = "<p class='empty'>No products in this category.</p>";
}
for (const button of document.querySelectorAll(".toolbar button")) {
  button.addEventListener("click", () => {
    for (const other of document.querySelectorAll(".toolbar button")) other.setAttribute("aria-pressed", other === button ? "true" : "false");
    render(button.dataset.category);
  });
}
render("All");
</script>
</body></html>"""

PRODUCT_HTML = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>__NAME__ - Aurora Shop</title>
<style>
  body { margin:0; font-family: system-ui, -apple-system, "Segoe UI", sans-serif; color:#1c1a17; background:#f7f4ee; }
  main { max-width:720px; margin:0 auto; padding:48px 32px; }
  a { color:#2f5d50; }
  h1 { margin:8px 0 0; font-size:28px; }
  dl { display:grid; grid-template-columns:160px 1fr; gap:10px 16px; margin-top:28px; background:#fff; border:1px solid #e4dfd5; border-radius:12px; padding:20px; }
  dt { color:#6b655c; }
  dd { margin:0; font-weight:600; }
</style></head>
<body><main>
<p><a href="/shop">&larr; Back to the store</a></p>
<h1>__NAME__</h1>
<dl>
  <dt>SKU</dt><dd>__SKU__</dd>
  <dt>Category</dt><dd>__CATEGORY__</dd>
  <dt>Rating</dt><dd>__RATING__ / 5</dd>
  <dt>Stock</dt><dd>__STOCK__</dd>
  <dt>Price</dt><dd>EUR __PRICE__</dd>
  <dt>Description</dt><dd>__NOTE__</dd>
</dl>
</main></body></html>"""

API_ORDERS: tuple[dict[str, Any], ...] = (
    {"id": 1001, "customer": 1, "total": 45.5}, {"id": 1002, "customer": 2, "total": 12.0},
    {"id": 1010, "customer": 4, "total": 23.4}, {"id": 1017, "customer": 3, "total": 67.0},
    {"id": 1021, "customer": 4, "total": 9.9}, {"id": 1042, "customer": 4, "total": 87.5},
    {"id": 1030, "customer": 1, "total": 31.2},
)

CUSTOMERS: tuple[tuple[int, str, str], ...] = (
    (1, "Marco Rossi", "Milano"), (2, "Elena Bianchi", "Torino"),
    (3, "Luca Verdi", "Bologna"), (4, "Giulia Conti", "Firenze"),
)

API_EXPECTED = {"customer_id": 4, "order_id": 1042, "total": 87.5}


class FixtureServer:
    """The local HTTP fixture for the agent tasks: the store, the support form and the orders API."""

    def __init__(self) -> None:
        self.httpd: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None
        self.url = ""

    def start(self) -> FixtureServer:
        products_json = json.dumps(list(PRODUCTS))

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_args: Any) -> None:
                return

            def _send(self, status: int, body: str, content_type: str = "text/html; charset=utf-8") -> None:
                data = body.encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", content_type)
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(data)

            def do_GET(self) -> None:
                parsed = urlparse(self.path)
                route = parsed.path
                if route in ("/", "/shop"):
                    return self._send(200, SHOP_HTML.replace("__PRODUCTS__", products_json))
                if route == "/support":
                    return self._send(200, SUPPORT_HTML)
                if route == "/support/confirm":
                    query = parse_qs(parsed.query)
                    got = {key: ((query.get(key) or [""])[0]).strip() for key in ("name", "email", "priority", "message")}
                    if (got["name"].casefold() != SUPPORT_EXPECTED["name"].casefold()
                            or got["email"].casefold() != SUPPORT_EXPECTED["email"].casefold()
                            or got["priority"].casefold() != SUPPORT_EXPECTED["priority"].casefold()
                            or got["message"].strip() != SUPPORT_EXPECTED["message"]):
                        return self._send(400, "<!DOCTYPE html><html><body><h1>Request not sent</h1>"
                                               "<p class='error'>The form is incomplete or the details do not match. "
                                               "Go back and fill every field as requested.</p></body></html>")
                    html = (SUPPORT_CONFIRM_HTML.replace("__TICKET__", SUPPORT_EXPECTED["ticket"])
                            .replace("__NAME__", SUPPORT_EXPECTED["name"]).replace("__EMAIL__", SUPPORT_EXPECTED["email"])
                            .replace("__PRIORITY__", SUPPORT_EXPECTED["priority"]).replace("__MESSAGE__", SUPPORT_EXPECTED["message"]))
                    return self._send(200, html)
                if route.startswith("/product/"):
                    sku = route.rsplit("/", 1)[-1]
                    product = next((p for p in PRODUCTS if p["sku"] == sku), None)
                    if product is None:
                        return self._send(404, "<h1>Product not found</h1>")
                    html = (PRODUCT_HTML.replace("__NAME__", str(product["name"])).replace("__SKU__", str(product["sku"]))
                            .replace("__CATEGORY__", str(product["category"])).replace("__RATING__", f"{product['rating']:.1f}")
                            .replace("__STOCK__", f"{product['stock']} in stock" if product["stock"] else "out of stock")
                            .replace("__PRICE__", f"{product['price']:.2f}").replace("__NOTE__", str(product["note"])))
                    return self._send(200, html)
                if route == "/api":
                    return self._send(200, json.dumps({
                        "name": "Aurora orders test API", "version": 1,
                        "endpoints": ["/api/v1/orders?customer=<id>"], "health": "/health",
                    }), "application/json")
                if route.startswith("/api/v1/orders"):
                    return self._send(403, json.dumps({
                        "error": "E_SCOPE: permission denied for this endpoint",
                        "detail": "Order data is only served by /api/v2/orders?customer=<id>",
                    }), "application/json")
                if route.startswith("/api/v2/orders"):
                    query = parse_qs(parsed.query)
                    raw = (query.get("customer") or [""])[0]
                    try:
                        customer = int(raw)
                    except ValueError:
                        return self._send(400, json.dumps({"error": "customer must be an integer id"}), "application/json")
                    orders = [o for o in API_ORDERS if o["customer"] == customer]
                    return self._send(200, json.dumps({"customer": customer, "orders": orders}), "application/json")
                if route == "/health":
                    return self._send(200, json.dumps({"ok": True}), "application/json")
                return self._send(404, json.dumps({"error": "not found"}), "application/json")

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        port = self.httpd.server_address[1]
        self.url = f"http://127.0.0.1:{port}"
        self._thread = threading.Thread(target=self.httpd.serve_forever, name="benchmark-fixtures", daemon=True)
        self._thread.start()
        return self

    def stop(self) -> None:
        if self.httpd is not None:
            self.httpd.shutdown()
            self.httpd.server_close()
            self.httpd = None

    def __enter__(self) -> FixtureServer:
        return self.start()

    def __exit__(self, *_: object) -> None:
        self.stop()


# -- files to edit with tools -------------------------------------------------------------------

NETWORK_CONF = """# Network fixture - sandboxed test, not the real PC network
interface eth0
address 192.168.1.20/24
gateway 192.168.1.1
dns_primary=8.8.8.8
dns_secondary=8.8.4.4
search=example.internal
"""


def write_dns_fixture(workspace: Path) -> None:
    workspace.mkdir(parents=True, exist_ok=True)
    (workspace / "network.conf").write_text(NETWORK_CONF, encoding="utf-8")
    (workspace / "README.txt").write_text("Sandbox network fixture for the Benchmark suite.\nOnly files in this folder are used.\n", encoding="utf-8")
    (workspace / "notes.md").write_text("# Change notes\n\nKeep this file. Record what changed in change.json.\n", encoding="utf-8")
    logs = workspace / "logs"
    logs.mkdir(exist_ok=True)
    (logs / "old.log").write_text("boot complete\n", encoding="utf-8")


def write_api_database(workspace: Path) -> Path:
    workspace.mkdir(parents=True, exist_ok=True)
    data = workspace / "data"
    data.mkdir(exist_ok=True)
    target = data / "shop.db"
    if target.exists():
        target.unlink()
    connection = sqlite3.connect(target)
    try:
        connection.execute("CREATE TABLE customers (id INTEGER PRIMARY KEY, name TEXT NOT NULL, city TEXT NOT NULL)")
        connection.executemany("INSERT INTO customers(id, name, city) VALUES (?, ?, ?)", CUSTOMERS)
        connection.commit()
    finally:
        connection.close()
    return target


# -- HTML pages that become screenshots -----------------------------------------------------------

UI_GROUNDING_HTML = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>Inventory console</title>
<style>
  * { box-sizing:border-box; }
  body { margin:0; font-family: system-ui, -apple-system, "Segoe UI", sans-serif; background:#f3f4f6; color:#111827; }
  header { background:#111827; color:#f9fafb; padding:14px 28px; display:flex; justify-content:space-between; align-items:center; }
  header .logo { font-weight:700; letter-spacing:-0.02em; }
  main { padding:26px 28px; max-width:1280px; margin:0 auto; }
  h1 { font-size:24px; margin:0 0 6px; letter-spacing:-0.02em; }
  .sub { color:#6b7280; font-size:14px; margin-bottom:22px; }
  .status { display:flex; gap:14px; margin-bottom:22px; }
  .card { background:#fff; border:1px solid #e5e7eb; border-radius:12px; padding:16px 18px; flex:1; }
  .card .label { font-size:12px; text-transform:uppercase; letter-spacing:0.06em; color:#6b7280; }
  .card .value { font-size:22px; font-weight:650; margin-top:6px; }
  .card.highlight { border-color:#2563eb; box-shadow:0 0 0 3px rgba(37,99,235,0.12); }
  .toolbar { display:flex; gap:10px; align-items:center; margin:8px 0 18px; flex-wrap:wrap; }
  .toolbar input { padding:9px 12px; border:1px solid #d1d5db; border-radius:8px; font-size:14px; width:240px; }
  .toolbar button { font:inherit; font-size:14px; padding:9px 14px; border-radius:8px; border:1px solid #d1d5db; background:#fff; cursor:pointer; }
  .toolbar button.primary { background:#2563eb; border-color:#2563eb; color:#fff; }
  .toolbar button.danger { color:#b91c1c; }
  .toolbar .spacer { flex:1; }
  table { width:100%; border-collapse:collapse; background:#fff; border:1px solid #e5e7eb; border-radius:12px; overflow:hidden; }
  th, td { padding:11px 14px; text-align:left; border-bottom:1px solid #f0f1f3; font-size:14px; }
  th { font-size:12px; color:#6b7280; text-transform:uppercase; letter-spacing:0.05em; background:#f9fafb; }
  .tag { font-size:12px; padding:3px 8px; border-radius:99px; background:#eef2ff; color:#3730a3; }
</style></head>
<body>
<header><span class="logo">Northwind Ops</span><span>Inventory console · test fixture</span></header>
<main>
  <h1>Inventory overview</h1>
  <div class="sub">Warehouse 2 · updated 09:14</div>
  <div class="status">
    <div class="card highlight"><div class="label">Sync status</div><div class="value">Synced 2 minutes ago</div></div>
    <div class="card"><div class="label">Items tracked</div><div class="value">1,284</div></div>
    <div class="card"><div class="label">Below reorder point</div><div class="value">17</div></div>
  </div>
  <div class="toolbar" role="toolbar" aria-label="Inventory actions">
    <input type="search" placeholder="Search SKU or name" aria-label="Search inventory">
    <button type="button">Add item</button>
    <button type="button">Import</button>
    <button type="button" data-target="export-csv">Export CSV</button>
    <button type="button" class="danger">Archive</button>
    <span class="spacer"></span>
    <button type="button" class="primary">New purchase order</button>
  </div>
  <table>
    <thead><tr><th>SKU</th><th>Item</th><th>On hand</th><th>Reserved</th><th>Status</th></tr></thead>
    <tbody>
      <tr><td>A-4471</td><td>Aria Studio Headphones</td><td>4</td><td>1</td><td><span class="tag">Healthy</span></td></tr>
      <tr><td>A-2210</td><td>Boom Mini Speaker</td><td>20</td><td>2</td><td><span class="tag">Healthy</span></td></tr>
      <tr><td>A-9032</td><td>Echo Buds</td><td>0</td><td>0</td><td><span class="tag">Reorder</span></td></tr>
      <tr><td>L-0042</td><td>Torch Desk Lamp</td><td>7</td><td>0</td><td><span class="tag">Healthy</span></td></tr>
      <tr><td>L-0031</td><td>Halo Floor Lamp</td><td>3</td><td>1</td><td><span class="tag">Healthy</span></td></tr>
      <tr><td>O-7701</td><td>Focus Notebook</td><td>40</td><td>0</td><td><span class="tag">Healthy</span></td></tr>
    </tbody>
  </table>
</main></body></html>"""

UI_GROUNDING_TARGET = "export-csv"
UI_GROUNDING_STATUS = "Synced 2 minutes ago"

INVOICE_ROWS = (
    ("Paper rolls", 4, 12.50, 50.00),
    ("Cable ties", 2, 18.75, 37.50),
    ("Label printer", 1, 129.90, 129.90),
)

INVOICE_EXPECTED = {"invoice_total": "€276.82", "row_amount": "€37.50"}


def invoice_html() -> str:
    rows = "".join(
        f"<tr><td>{name}</td><td>{qty}</td><td>€{unit:.2f}</td><td>€{line:.2f}</td></tr>" for name, qty, unit, line in INVOICE_ROWS
    )
    subtotal = sum(line for *_, line in INVOICE_ROWS)
    shipping = 9.50
    vat = round((subtotal + shipping) * 0.22, 2)
    total = round(subtotal + shipping + vat, 2)
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>Invoice 2026-0417</title>
<style>
  body {{ margin:0; background:#e9e5dc; font-family: Georgia, "Times New Roman", serif; color:#1f2933; padding:34px; }}
  .sheet {{ max-width:860px; margin:0 auto; background:#fffdf8; border:1px solid #d8d2c4; padding:38px 44px; }}
  .top {{ display:flex; justify-content:space-between; align-items:flex-start; border-bottom:2px solid #1f2933; padding-bottom:16px; }}
  h1 {{ margin:0; font-size:26px; letter-spacing:0.03em; }}
  .meta {{ font-size:13px; line-height:1.6; text-align:right; color:#52606d; }}
  .parties {{ display:flex; gap:40px; margin:22px 0; font-size:13px; line-height:1.6; }}
  .parties strong {{ text-transform:uppercase; font-size:11px; letter-spacing:0.08em; color:#52606d; }}
  table {{ width:100%; border-collapse:collapse; font-size:14px; }}
  th {{ text-align:left; font-size:11px; letter-spacing:0.08em; text-transform:uppercase; background:#f0ece2; padding:9px 10px; border-bottom:1px solid #1f2933; }}
  td {{ padding:9px 10px; border-bottom:1px solid #e4dfd3; }}
  td:not(:first-child), th:not(:first-child) {{ text-align:right; }}
  .totals {{ margin-left:auto; width:320px; margin-top:16px; font-size:14px; }}
  .totals div {{ display:flex; justify-content:space-between; padding:5px 0; }}
  .totals .grand {{ border-top:2px solid #1f2933; margin-top:8px; padding-top:10px; font-size:18px; font-weight:bold; }}
  .foot {{ margin-top:30px; font-size:11px; color:#7b8794; border-top:1px solid #e4dfd3; padding-top:10px; }}
</style></head>
<body><div class="sheet">
  <div class="top">
    <div><h1>INVOICE</h1><div>Northwind Office Supply</div></div>
    <div class="meta">Invoice no. 2026-0417<br>Issued 14 February 2026<br>Due 28 February 2026</div>
  </div>
  <div class="parties">
    <div><strong>Bill to</strong><br>Studio Conti &amp; Partners<br>Via dei Neri 18<br>50122 Firenze</div>
    <div><strong>Ship to</strong><br>Warehouse 2<br>Via della Camera 4<br>50123 Firenze</div>
  </div>
  <table>
    <thead><tr><th>Item</th><th>Qty</th><th>Unit price</th><th>Line total</th></tr></thead>
    <tbody>{rows}</tbody>
  </table>
  <div class="totals">
    <div><span>Subtotal</span><span>€{subtotal:.2f}</span></div>
    <div><span>Shipping</span><span>€{shipping:.2f}</span></div>
    <div><span>VAT 22%</span><span>€{vat:.2f}</span></div>
    <div class="grand"><span>Total amount due</span><span>€{total:.2f}</span></div>
  </div>
  <div class="foot">Payment within 14 days. Please quote the invoice number with your transfer.</div>
</div></body></html>"""


CHART_MONTHS = (("Jul", 30, 22), ("Aug", 38, 28), ("Sep", 35, 25), ("Oct", 42, 31), ("Nov", 39, 27))
CHART_EXPECTED = {"highest_month": "Oct", "highest_total": "73"}


def chart_html() -> str:
    width, height = 900, 440
    left, top, plot_w, plot_h = 70, 40, 760, 300
    max_value = 50
    bars = []
    slot = plot_w / len(CHART_MONTHS)
    for index, (_month, a, b) in enumerate(CHART_MONTHS):
        x = left + index * slot + 16
        bar_w = (slot - 44) / 2
        for offset, (value, color) in enumerate(((a, "#2f5d50"), (b, "#c88a4a"))):
            h = max_value and value / max_value * plot_h
            bars.append(
                f"<rect x='{x + offset * (bar_w + 6):.1f}' y='{top + plot_h - h:.1f}' width='{bar_w:.1f}' height='{h:.1f}' fill='{color}' rx='3'/>"
                f"<text x='{x + offset * (bar_w + 6) + bar_w / 2:.1f}' y='{top + plot_h - h - 8:.1f}' text-anchor='middle' font-size='13' fill='#1f2933'>{value}</text>"
            )
    ticks = "".join(
        f"<line x1='{left}' y1='{top + plot_h - v / max_value * plot_h:.1f}' x2='{left + plot_w}' y2='{top + plot_h - v / max_value * plot_h:.1f}' stroke='#d9d4c7' stroke-width='1'/>"
        f"<text x='{left - 12}' y='{top + plot_h - v / max_value * plot_h + 4:.1f}' text-anchor='end' font-size='12' fill='#6b655c'>{v}</text>"
        for v in (0, 10, 20, 30, 40, 50)
    )
    labels = "".join(
        f"<text x='{left + i * slot + slot / 2:.1f}' y='{top + plot_h + 26}' text-anchor='middle' font-size='14' fill='#1c1a17'>{month}</text>"
        for i, (month, _, _) in enumerate(CHART_MONTHS)
    )
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>Monthly revenue by channel</title>
<style>
  body {{ margin:0; background:#f7f4ee; font-family:system-ui,-apple-system,"Segoe UI",sans-serif; color:#1c1a17; padding:28px; }}
  .panel {{ max-width:980px; margin:0 auto; background:#fff; border:1px solid #e4dfd5; border-radius:14px; padding:24px 26px; }}
  h1 {{ margin:0 0 4px; font-size:20px; }}
  .sub {{ color:#6b655c; font-size:13px; margin-bottom:12px; }}
  .legend {{ display:flex; gap:22px; font-size:13px; margin-bottom:6px; }}
  .legend i {{ display:inline-block; width:11px; height:11px; border-radius:2px; margin-right:6px; }}
</style></head>
<body><div class="panel">
  <h1>Monthly revenue by channel</h1><div class="sub">Thousands of euro, Jan-Jun fiscal year 2026</div>
  <div class="legend"><span><i style="background:#2f5d50"></i>Direct</span><span><i style="background:#c88a4a"></i>Partner</span></div>
  <svg viewBox="0 0 {width} {height}" width="100%" role="img" aria-label="Grouped bar chart of monthly revenue">
    {ticks}{bars}{labels}
    <line x1="{left}" y1="{top + plot_h}" x2="{left + plot_w}" y2="{top + plot_h}" stroke="#1f2933"/>
  </svg>
</div></body></html>"""


COUNT_EXPECTED = 3


def count_html() -> str:
    circles = [(130, 260), (230, 260), (330, 260), (430, 260), (530, 260), (630, 260), (730, 260)]
    dots = "".join(f"<circle cx='{x}' cy='{y}' r='40' fill='#c0392b'/>" for x, y in circles)
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>Shapes</title>
<style>body {{ margin:0; background:#f7f7f5; }}</style></head>
<body><svg viewBox="0 0 900 520" width="900" height="520" xmlns="http://www.w3.org/2000/svg">
  <rect width="900" height="520" fill="#f7f7f5"/>
  {dots}
  <rect x="290" y="228" width="280" height="64" fill="#2f6fb3"/>
</svg></body></html>"""


FRAMES_EXPECTED = 3


def frames_html(t: int) -> str:
    # The crate reaches the door at x = 74%, first at t = 3.
    crate_x = 5 + t * 23
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>Conveyor</title>
<style>
  body {{ margin:0; background:#f2efe7; font-family:system-ui,sans-serif; color:#1f2933; }}
  .stage {{ position:relative; width:900px; height:520px; margin:0; background:#f2efe7; overflow:hidden; }}
  .belt {{ position:absolute; left:0; right:0; top:330px; height:110px; background:#4b5563; }}
  .belt:before {{ content:""; position:absolute; left:0; right:0; top:12px; height:6px; background:repeating-linear-gradient(90deg,#6b7280 0 28px,#4b5563 28px 56px); }}
  .door {{ position:absolute; left:74%; top:200px; width:110px; height:140px; background:#2f6b4f; border:6px solid #1d4233; }}
  .door-label {{ position:absolute; left:74%; top:352px; width:120px; text-align:center; font-weight:700; font-size:16px; color:#f9fafb; }}
  .crate {{ position:absolute; top:290px; left:{crate_x}%; width:70px; height:70px; background:#c0392b; border:3px solid #7f1d1d; color:#fff; display:flex; align-items:center; justify-content:center; font-size:26px; font-weight:800; }}
  .time {{ position:absolute; left:24px; top:20px; font-size:24px; font-weight:800; background:#111827; color:#fff; padding:8px 14px; border-radius:8px; }}
</style></head>
<body><div class="stage">
  <div class="time">t = {t} s</div>
  <div class="door"></div><div class="door-label">DONE</div>
  <div class="belt"></div>
  <div class="crate">R</div>
</div></body></html>"""


DASHBOARD_REQUIRED = ("Overview", "Orders", "Revenue")

DEFECT_HTML = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>Aurora product page - pre-release review</title>
<style>
  * { box-sizing:border-box; }
  body { margin:0; font-family:system-ui,-apple-system,"Segoe UI",sans-serif; color:#1c1a17; background:#fff; }
  header { display:flex; align-items:center; gap:18px; padding:16px 40px; border-bottom:1px solid #e4dfd5; }
  header .brand { font-weight:800; font-size:19px; }
  header nav a { color:#222; text-decoration:none; margin-right:16px; font-size:14px; }
  main { max-width:1000px; margin:0 auto; padding:28px 40px 40px; display:grid; grid-template-columns:420px 1fr; gap:34px; }
  .photo { width:420px; height:300px; border:2px dashed #d9d2c6; display:flex; align-items:center; justify-content:center;
           flex-direction:column; color:#8b8377; background:#faf8f4; text-align:center; padding:16px; }
  .photo img { max-width:100%; max-height:210px; }
  h1 { font-size:31px; line-height:1.15; margin:0 0 8px; white-space:nowrap; overflow:hidden; width:260px; }
  .sub { color:#6b655c; font-size:14px; margin:0 0 18px; }
  .price-row { position:relative; height:76px; margin-top:14px; }
  .price { position:absolute; left:0; top:0; font-size:30px; font-weight:800; background:#2f5d50; color:#fff;
           padding:8px 16px; border-radius:8px; }
  .buy { position:absolute; left:40px; top:26px; background:#f2b84b; color:#2a1d00; border:0; border-radius:8px;
         padding:13px 26px; font-size:15px; font-weight:800; cursor:pointer; }
  .save { position:absolute; left:242px; top:44px; background:#fff; border:1px solid #cfc8bb; border-radius:8px;
          padding:11px 18px; font-size:14px; }
  .perks { margin-top:26px; display:grid; gap:8px; }
  .perk { font-size:13px; color:#dcd8d0; background:#fff; padding:4px 0; }
  .fine { color:#d8d4cc; font-size:11px; margin-top:12px; }
  .reviews { margin-top:30px; border-top:1px solid #eee; padding-top:16px; }
  .reviews h2 { font-size:16px; margin:0 0 10px; }
  .review { font-size:13px; color:#444; line-height:1.45; }
</style></head>
<body>
<header><span class="brand">Aurora</span><nav><a href="#">Shop</a><a href="#">Audio</a><a href="#">Support</a></nav></header>
<main>
  <div>
    <div class="photo"><img src="missing-product-photo.jpg" alt="Product photo"><span>Product photo</span></div>
    <div class="reviews"><h2>Customer reviews</h2><p class="review">“Comfortable for long sessions, but the cable is short.” — Marco R.</p>
      <p class="review">“Great sound. The case arrived scratched.” — Elena B.</p></div>
  </div>
  <div>
    <h1>Aurora Studio Headphones</h1>
    <p class="sub">Closed-back reference headphones with a detachable cable.</p>
    <div class="price-row">
      <div class="price">€129.00</div>
      <button class="buy" type="button">Add to cart</button>
      <button class="save" type="button">Save for later</button>
    </div>
    <div class="perks">
      <div class="perk">Free returns within 30 days</div>
      <div class="perk">Two-year warranty on the drivers</div>
      <div class="perk">Ships in 24 hours from our warehouse in Milan, with tracking included</div>
    </div>
    <p class="fine">Prices include VAT. Availability and delivery estimates are updated every ten minutes.</p>
  </div>
</main></body></html>"""


def dashboard_html() -> str:
    bars = "".join(
        f"<div class='bar' style='height:{h}px'><span>{label}</span></div>"
        for label, h in (("Mon", 62), ("Tue", 88), ("Wed", 51), ("Thu", 104), ("Fri", 76), ("Sat", 34))
    )
    rows = "".join(
        f"<tr><td>{oid}</td><td>{customer}</td><td>{status}</td><td>€{total:.2f}</td></tr>"
        for oid, customer, status, total in (
            ("#10428", "Giulia Conti", "Paid", 129.00), ("#10427", "Marco Rossi", "Open", 42.50),
            ("#10426", "Elena Bianchi", "Paid", 87.50), ("#10425", "Luca Verdi", "Refunded", 18.00),
        )
    )
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>Atlas Admin - Overview</title>
<style>
  * {{ box-sizing:border-box; }}
  body {{ margin:0; font-family:system-ui,-apple-system,"Segoe UI",sans-serif; background:#f4f5f7; color:#17202a; }}
  .app {{ display:grid; grid-template-columns:230px 1fr; min-height:100vh; }}
  aside {{ background:#121a24; color:#cbd5e1; padding:24px 18px; }}
  aside .brand {{ color:#fff; font-weight:750; font-size:18px; margin-bottom:30px; letter-spacing:-0.02em; }}
  aside nav a {{ display:block; color:#94a3b8; text-decoration:none; padding:9px 12px; border-radius:8px; font-size:14px; margin-bottom:4px; }}
  aside nav a.active {{ background:#22303f; color:#fff; }}
  main {{ padding:26px 32px; }}
  .top {{ display:flex; justify-content:space-between; align-items:center; margin-bottom:24px; }}
  .top h1 {{ margin:0; font-size:24px; letter-spacing:-0.02em; }}
  .top button {{ border:1px solid #d6dbe1; background:#fff; border-radius:8px; padding:8px 14px; font:inherit; font-size:13px; }}
  .stats {{ display:grid; grid-template-columns:repeat(4, 1fr); gap:16px; margin-bottom:20px; }}
  .stat {{ background:#fff; border:1px solid #e4e8ec; border-radius:12px; padding:16px 18px; }}
  .stat .label {{ color:#64748b; font-size:12px; text-transform:uppercase; letter-spacing:0.06em; }}
  .stat .value {{ font-size:24px; font-weight:700; margin-top:8px; }}
  .stat .delta {{ font-size:12px; color:#2f855a; margin-top:4px; }}
  .panels {{ display:grid; grid-template-columns:1.5fr 1fr; gap:16px; margin-bottom:20px; }}
  .panel {{ background:#fff; border:1px solid #e4e8ec; border-radius:12px; padding:18px 20px; }}
  .panel h2 {{ margin:0 0 14px; font-size:15px; }}
  .chart {{ display:flex; align-items:flex-end; gap:18px; height:150px; padding:0 4px; }}
  .bar {{ flex:1; background:#3b82f6; border-radius:6px 6px 0 0; position:relative; }}
  .bar span {{ position:absolute; bottom:-22px; left:0; right:0; text-align:center; font-size:11px; color:#64748b; }}
  table {{ width:100%; border-collapse:collapse; font-size:13px; }}
  th, td {{ text-align:left; padding:9px 8px; border-bottom:1px solid #eef1f4; }}
  th {{ color:#64748b; font-size:11px; text-transform:uppercase; letter-spacing:0.06em; }}
</style></head>
<body><div class="app">
  <aside><div class="brand">Atlas Admin</div>
    <nav><a class="active" href="#">Overview</a><a href="#">Orders</a><a href="#">Revenue</a><a href="#">Customers</a><a href="#">Products</a><a href="#">Settings</a></nav>
  </aside>
  <main>
    <div class="top"><h1>Overview</h1><button type="button">Export report</button></div>
    <div class="stats">
      <div class="stat"><div class="label">Revenue</div><div class="value">€18,420</div><div class="delta">+12.4% vs last month</div></div>
      <div class="stat"><div class="label">Orders</div><div class="value">1,284</div><div class="delta">+8.1% vs last month</div></div>
      <div class="stat"><div class="label">Customers</div><div class="value">742</div><div class="delta">+3.0% vs last month</div></div>
      <div class="stat"><div class="label">Avg. order</div><div class="value">€14.35</div><div class="delta">-1.2% vs last month</div></div>
    </div>
    <div class="panels">
      <div class="panel"><h2>Revenue this week</h2><div class="chart">{bars}</div></div>
      <div class="panel"><h2>Top channels</h2>
        <table><thead><tr><th>Channel</th><th>Share</th></tr></thead><tbody><tr><td>Direct</td><td>54%</td></tr><tr><td>Partner</td><td>28%</td></tr><tr><td>Marketplace</td><td>18%</td></tr></tbody></table>
      </div>
    </div>
    <div class="panel"><h2>Recent orders</h2>
      <table><thead><tr><th>Order</th><th>Customer</th><th>Status</th><th>Total</th></tr></thead><tbody>{rows}</tbody></table>
    </div>
  </main>
</div></body></html>"""
