"""Masala Corner: restaurant menu & orders.

  Cloud SQL      -> menu_items, orders, order_items
  Redis          -> menu cache (menu:v1, 60 s), "popular today" ranking, rate limits
  Cloud Storage  -> one receipt per order (receipts/<code>.html)

Customer pages need no login. Kitchen endpoints need the PIN in the
X-Kitchen-Pin header (env KITCHEN_PIN, from Secret Manager).
"""
import hmac
import html
import json
import os
import secrets
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi import APIRouter, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from pydantic import BaseModel

from services import bucket, db_pool, redis_client

router = APIRouter()

STATIC = Path(__file__).parent / "static"
MENU_CACHE = "menu:v1"
MENU_TTL = 60
TAX_PERCENT = 5
STATUSES = ["received", "preparing", "ready", "served"]
CODE_CHARS = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
IST = timezone(timedelta(hours=5, minutes=30))


# ---------------------------------------------------------------- helpers


def ok(status: int = 200, **data) -> JSONResponse:
    return JSONResponse(data, status_code=status, headers={"Cache-Control": "no-store"})


def err(status: int, message: str) -> JSONResponse:
    return ok(status, error=message)


def client_ip(request: Request) -> str:
    # The Google load balancer appends "<client-ip>, <lb-ip>" to X-Forwarded-For.
    xff = [p.strip() for p in request.headers.get("x-forwarded-for", "").split(",") if p.strip()]
    if len(xff) >= 2:
        return xff[-2]
    return xff[0] if xff else (request.client.host if request.client else "")


def over_limit(request: Request, bucket_name: str, per_minute: int) -> bool:
    key = f"ratelimit:{bucket_name}:{client_ip(request)}:{int(time.time() // 60)}"
    try:
        r = redis_client()
        n = r.incr(key)
        r.expire(key, 90)
        return n > per_minute
    except Exception:  # noqa: BLE001  (if Redis is down, don't block orders)
        return False


def popular_key() -> str:
    return "popular:" + datetime.now(IST).strftime("%Y-%m-%d")


def load_menu() -> tuple[list[dict], str]:
    r = redis_client()
    try:
        cached = r.get(MENU_CACHE)
        if cached:
            return json.loads(cached), "redis"
    except Exception:  # noqa: BLE001
        pass
    with db_pool().connection() as conn:
        rows = conn.execute(
            "SELECT id, category, name, description, price, emoji, veg, available "
            "FROM menu_items ORDER BY sort, id"
        ).fetchall()
    items = [
        dict(id=a, category=b, name=c, description=d, price=e, emoji=f, veg=g, available=h)
        for a, b, c, d, e, f, g, h in rows
    ]
    try:
        r.set(MENU_CACHE, json.dumps(items), ex=MENU_TTL)
    except Exception:  # noqa: BLE001
        pass
    return items, "sql"


def order_dict(row, items) -> dict:
    oid, code, customer, table_no, note, status, subtotal, tax, total, receipt, created, updated = row
    return {
        "id": oid,
        "code": code,
        "customer": customer,
        "table": table_no,
        "note": note,
        "status": status,
        "subtotal": subtotal,
        "tax": tax,
        "total": total,
        "has_receipt": bool(receipt),
        "created_at": created.isoformat(),
        "updated_at": updated.isoformat(),
        "items": [{"name": n, "price": p, "qty": q} for n, p, q in items],
    }


ORDER_COLS = "id, code, customer, table_no, note, status, subtotal, tax, total, receipt_object, created_at, updated_at"


def fetch_order(conn, where: str, arg) -> dict | None:
    row = conn.execute(f"SELECT {ORDER_COLS} FROM orders WHERE {where}", (arg,)).fetchone()
    if not row:
        return None
    items = conn.execute(
        "SELECT name, price, qty FROM order_items WHERE order_id = %s ORDER BY name", (row[0],)
    ).fetchall()
    return order_dict(row, items)


def render_receipt(order: dict) -> str:
    e = lambda v: html.escape(str(v))  # noqa: E731
    when = datetime.fromisoformat(order["created_at"]).astimezone(IST).strftime("%d %b %Y, %I:%M %p IST")
    lines = "".join(
        f"<tr><td>{e(i['qty'])} × {e(i['name'])}</td><td>₹{i['price'] * i['qty']}</td></tr>" for i in order["items"]
    )
    note = f"<p><b>Note:</b> {e(order['note'])}</p>" if order["note"] else ""
    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Receipt {e(order['code'])}</title>
<style>body{{font:15px/1.5 -apple-system,Segoe UI,Roboto,sans-serif;max-width:420px;margin:32px auto;padding:0 16px;color:#222}}
h1{{font-size:22px;margin:0}}table{{width:100%;border-collapse:collapse;margin:14px 0}}td{{padding:6px 0;border-bottom:1px dashed #ccc}}
td:last-child{{text-align:right}}.t td{{border:0;font-weight:700}}.m{{color:#666;font-size:13px}}</style></head><body>
<h1>Masala Corner</h1><p class="m">Receipt · Order <b>{e(order['code'])}</b><br>{e(when)}<br>
{e(order['customer'])} · {e(order['table'])}</p>
<table>{lines}
<tr><td class="m">Subtotal</td><td class="m">₹{order['subtotal']}</td></tr>
<tr><td class="m">GST 5%</td><td class="m">₹{order['tax']}</td></tr>
<tr class="t"><td>Total</td><td>₹{order['total']}</td></tr></table>{note}
<p class="m">Thank you! Stored in Google Cloud Storage.</p></body></html>"""


def kitchen_ok(request: Request) -> JSONResponse | None:
    """Returns an error response if the kitchen PIN is missing or wrong."""
    pin = os.environ.get("KITCHEN_PIN", "")
    if not pin:
        return err(503, "Kitchen is not configured.")
    if over_limit(request, "pin", 30):
        return err(429, "Too many attempts. Wait a minute.")
    given = request.headers.get("x-kitchen-pin", "")
    if not hmac.compare_digest(given.encode(), pin.encode()):
        return err(401, "Wrong PIN.")
    return None


# ---------------------------------------------------------------- pages


@router.get("/", include_in_schema=False)
def home():
    return FileResponse(STATIC / "index.html", headers={"Cache-Control": "no-cache"})


# ---------------------------------------------------------------- customer API


@router.get("/api/menu")
def menu():
    try:
        items, source = load_menu()
    except Exception as ex:  # noqa: BLE001
        return err(500, f"Menu unavailable: {type(ex).__name__}")
    popular = []
    try:
        popular = [int(i) for i in redis_client().zrevrange(popular_key(), 0, 2)]
    except Exception:  # noqa: BLE001
        pass
    return ok(items=items, popular=popular, source=source)


class Line(BaseModel):
    id: int
    qty: int


class NewOrder(BaseModel):
    customer: str = ""
    table: str = ""
    note: str = ""
    items: list[Line] = []


@router.post("/api/orders")
def place_order(request: Request, body: NewOrder):
    customer = body.customer.strip()[:40]
    table = body.table.strip()[:20]
    note = body.note.strip()[:200]
    if not customer:
        return err(400, "Please enter your name.")
    if not table:
        return err(400, "Please choose a table or takeaway.")
    qty: dict[int, int] = {}
    for line in body.items:
        if line.qty > 0:
            qty[line.id] = min(qty.get(line.id, 0) + line.qty, 20)
    if not qty:
        return err(400, "Your cart is empty.")
    if len(qty) > 30:
        return err(400, "Too many different dishes in one order.")
    if over_limit(request, "order", 5):
        return err(429, "Too many orders from you just now. Please wait a minute.")

    try:
        with db_pool().connection() as conn:  # one transaction
            rows = conn.execute(
                "SELECT id, name, price, available FROM menu_items WHERE id = ANY(%s)", (list(qty),)
            ).fetchall()
            found = {r[0]: r for r in rows}
            missing = [i for i in qty if i not in found]
            if missing:
                return err(400, "Some dishes are no longer on the menu. Please refresh.")
            sold_out = [found[i][1] for i in qty if not found[i][3]]
            if sold_out:
                return err(409, f"Sorry, sold out: {', '.join(sold_out)}. Please remove it from your cart.")

            subtotal = sum(found[i][2] * q for i, q in qty.items())
            tax = (subtotal * TAX_PERCENT + 50) // 100  # round half up, same as the page
            total = subtotal + tax
            for _ in range(5):
                code = "".join(secrets.choice(CODE_CHARS) for _ in range(6))
                if not conn.execute("SELECT 1 FROM orders WHERE code = %s", (code,)).fetchone():
                    break
            oid = conn.execute(
                "INSERT INTO orders (code, customer, table_no, note, subtotal, tax, total) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING id",
                (code, customer, table, note, subtotal, tax, total),
            ).fetchone()[0]
            for i, q in qty.items():
                conn.execute(
                    "INSERT INTO order_items (order_id, item_id, name, price, qty) VALUES (%s, %s, %s, %s, %s)",
                    (oid, i, found[i][1], found[i][2], q),
                )
            order = fetch_order(conn, "id = %s", oid)
    except Exception as ex:  # noqa: BLE001
        return err(500, f"Could not place the order: {type(ex).__name__}")

    # Receipt -> Cloud Storage (the order is already saved even if this fails)
    try:
        obj = f"receipts/{code}.html"
        bucket().blob(obj).upload_from_string(render_receipt(order), content_type="text/html; charset=utf-8")
        with db_pool().connection() as conn:
            conn.execute("UPDATE orders SET receipt_object = %s WHERE id = %s", (obj, oid))
        order["has_receipt"] = True
    except Exception:  # noqa: BLE001
        pass

    # Popular today -> Redis sorted set
    try:
        r = redis_client()
        key = popular_key()
        for i, q in qty.items():
            r.zincrby(key, q, str(i))
        r.expire(key, 2 * 86400)
    except Exception:  # noqa: BLE001
        pass

    return ok(201, order=order)


@router.get("/api/orders/{code}")
def get_order(code: str):
    code = code.upper()[:12]
    try:
        with db_pool().connection() as conn:
            order = fetch_order(conn, "code = %s", code)
    except Exception as ex:  # noqa: BLE001
        return err(500, f"Could not load the order: {type(ex).__name__}")
    if not order:
        return err(404, "Order not found.")
    return ok(order=order)


@router.get("/receipts/{code}")
def receipt(code: str):
    code = code.upper()[:12]
    with db_pool().connection() as conn:
        row = conn.execute("SELECT receipt_object FROM orders WHERE code = %s", (code,)).fetchone()
    if not row or not row[0]:
        return Response("Receipt not found", status_code=404)
    blob = bucket().get_blob(row[0])
    if blob is None:
        return Response("Receipt not found", status_code=404)
    return Response(
        blob.download_as_bytes(),
        media_type="text/html; charset=utf-8",
        headers={
            "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'",
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, max-age=300",
        },
    )


# ---------------------------------------------------------------- kitchen API


@router.post("/api/kitchen/login")
def kitchen_login(request: Request):
    return kitchen_ok(request) or ok(ok=True)


@router.get("/api/kitchen/orders")
def kitchen_orders(request: Request):
    if denied := kitchen_ok(request):
        return denied
    with db_pool().connection() as conn:
        rows = conn.execute(
            f"SELECT {ORDER_COLS} FROM orders "
            "WHERE created_at > now() - interval '24 hours' "
            "  AND (status <> 'served' OR updated_at > now() - interval '2 hours') "
            "ORDER BY id DESC LIMIT 80"
        ).fetchall()
        ids = [r[0] for r in rows]
        items: dict[int, list] = {i: [] for i in ids}
        if ids:
            for oid, n, p, q in conn.execute(
                "SELECT order_id, name, price, qty FROM order_items WHERE order_id = ANY(%s) ORDER BY name", (ids,)
            ).fetchall():
                items[oid].append((n, p, q))
    return ok(orders=[order_dict(r, items[r[0]]) for r in rows])


class StatusChange(BaseModel):
    status: str


@router.post("/api/kitchen/orders/{oid}/status")
def kitchen_status(request: Request, oid: int, body: StatusChange):
    if denied := kitchen_ok(request):
        return denied
    if body.status not in STATUSES:
        return err(400, "Unknown status.")
    with db_pool().connection() as conn:
        row = conn.execute(
            "UPDATE orders SET status = %s, updated_at = now() WHERE id = %s RETURNING id", (body.status, oid)
        ).fetchone()
    if not row:
        return err(404, "Order not found.")
    return ok(ok=True)


class Availability(BaseModel):
    available: bool


@router.post("/api/kitchen/menu/{item_id}")
def kitchen_menu(request: Request, item_id: int, body: Availability):
    if denied := kitchen_ok(request):
        return denied
    with db_pool().connection() as conn:
        row = conn.execute(
            "UPDATE menu_items SET available = %s WHERE id = %s RETURNING id", (body.available, item_id)
        ).fetchone()
    if not row:
        return err(404, "Dish not found.")
    try:
        redis_client().delete(MENU_CACHE)  # customers see the change immediately
    except Exception:  # noqa: BLE001
        pass
    return ok(ok=True)
