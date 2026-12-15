"""
Customer orders.

    POST /api/orders          ->  place an order       (saved in Cloud SQL, receipt saved in Cloud Storage)
    GET  /api/orders/{code}   ->  check an order's status
    GET  /receipts/{code}     ->  the receipt page, read from Cloud Storage
"""
import html
import secrets
from datetime import datetime

from fastapi import APIRouter, Request
from fastapi.responses import Response
from pydantic import BaseModel

from connections import get_bucket, get_db, get_redis
from helpers import error, reply, too_many
from menu import INDIA_TIME, popular_key

router = APIRouter()

GST_PERCENT = 5
CODE_LETTERS = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"  # no 0/O or 1/I, so codes are easy to read
ORDER_COLUMNS = "id, code, customer, table_no, note, status, subtotal, tax, total, receipt_object, created_at, updated_at"


# ---------------------------------------------------------------- shared with kitchen.py

def order_to_dict(row, items) -> dict:
    """Turns one `orders` row + its dishes into the JSON the website uses."""
    return {
        "id": row[0],
        "code": row[1],
        "customer": row[2],
        "table": row[3],
        "note": row[4],
        "status": row[5],
        "subtotal": row[6],
        "tax": row[7],
        "total": row[8],
        "has_receipt": bool(row[9]),
        "created_at": row[10].isoformat(),
        "updated_at": row[11].isoformat(),
        "items": [{"name": name, "price": price, "qty": qty} for name, price, qty in items],
    }


def find_order(conn, column: str, value) -> dict | None:
    """Loads one order by `id` or `code`."""
    row = conn.execute(f"SELECT {ORDER_COLUMNS} FROM orders WHERE {column} = %s", (value,)).fetchone()
    if not row:
        return None
    items = conn.execute(
        "SELECT name, price, qty FROM order_items WHERE order_id = %s ORDER BY name", (row[0],)
    ).fetchall()
    return order_to_dict(row, items)


# ---------------------------------------------------------------- place an order

class OrderLine(BaseModel):
    id: int   # dish id
    qty: int  # how many


class NewOrder(BaseModel):
    customer: str = ""
    table: str = ""
    note: str = ""
    items: list[OrderLine] = []


@router.post("/api/orders")
def place_order(request: Request, order_in: NewOrder):
    # 1. Check the form
    customer = order_in.customer.strip()[:40]
    table = order_in.table.strip()[:20]
    note = order_in.note.strip()[:200]
    if not customer:
        return error(400, "Please enter your name.")
    if not table:
        return error(400, "Please choose a table or takeaway.")

    quantities: dict[int, int] = {}  # dish id -> qty (max 20 of each)
    for line in order_in.items:
        if line.qty > 0:
            quantities[line.id] = min(quantities.get(line.id, 0) + line.qty, 20)
    if not quantities:
        return error(400, "Your cart is empty.")
    if len(quantities) > 30:
        return error(400, "Too many different dishes in one order.")
    if too_many(request, "order", per_minute=5):
        return error(429, "Too many orders from you just now. Please wait a minute.")

    # 2. Save it in Cloud SQL (all in one transaction)
    try:
        with get_db().connection() as conn:
            dishes = {
                row[0]: {"name": row[1], "price": row[2], "available": row[3]}
                for row in conn.execute(
                    "SELECT id, name, price, available FROM menu_items WHERE id = ANY(%s)", (list(quantities),)
                ).fetchall()
            }
            if any(dish_id not in dishes for dish_id in quantities):
                return error(400, "Some dishes are no longer on the menu. Please refresh.")
            sold_out = [dishes[i]["name"] for i in quantities if not dishes[i]["available"]]
            if sold_out:
                return error(409, f"Sorry, sold out: {', '.join(sold_out)}. Please remove it from your cart.")

            # Prices always come from the database, never from the browser
            subtotal = sum(dishes[i]["price"] * qty for i, qty in quantities.items())
            tax = (subtotal * GST_PERCENT + 50) // 100  # rounded half up, same as the website
            total = subtotal + tax

            code = new_order_code(conn)
            order_id = conn.execute(
                "INSERT INTO orders (code, customer, table_no, note, subtotal, tax, total) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING id",
                (code, customer, table, note, subtotal, tax, total),
            ).fetchone()[0]
            for dish_id, qty in quantities.items():
                conn.execute(
                    "INSERT INTO order_items (order_id, item_id, name, price, qty) VALUES (%s, %s, %s, %s, %s)",
                    (order_id, dish_id, dishes[dish_id]["name"], dishes[dish_id]["price"], qty),
                )
            order = find_order(conn, "id", order_id)
    except Exception as e:
        return error(500, f"Could not place the order: {type(e).__name__}")

    # 3. Save the receipt in Cloud Storage (the order is already saved, even if this fails)
    try:
        receipt_path = f"receipts/{code}.html"
        get_bucket().blob(receipt_path).upload_from_string(
            receipt_html(order), content_type="text/html; charset=utf-8"
        )
        with get_db().connection() as conn:
            conn.execute("UPDATE orders SET receipt_object = %s WHERE id = %s", (receipt_path, order_id))
        order["has_receipt"] = True
    except Exception:
        pass

    # 4. Count the dishes for "Popular today" in Redis
    try:
        for dish_id, qty in quantities.items():
            get_redis().zincrby(popular_key(), qty, str(dish_id))
        get_redis().expire(popular_key(), 2 * 86400)
    except Exception:
        pass

    return reply(201, order=order)


def new_order_code(conn) -> str:
    """A random 6-letter code like 3G6XSE that isn't used yet."""
    while True:
        code = "".join(secrets.choice(CODE_LETTERS) for _ in range(6))
        if not conn.execute("SELECT 1 FROM orders WHERE code = %s", (code,)).fetchone():
            return code


# ---------------------------------------------------------------- check an order

@router.get("/api/orders/{code}")
def get_order(code: str):
    try:
        with get_db().connection() as conn:
            order = find_order(conn, "code", code.upper()[:12])
    except Exception as e:
        return error(500, f"Could not load the order: {type(e).__name__}")
    if not order:
        return error(404, "Order not found.")
    return reply(order=order)


# ---------------------------------------------------------------- receipts

def receipt_html(order: dict) -> str:
    """The receipt page. Everything the customer typed is escaped, so it can't run as code."""
    e = lambda value: html.escape(str(value))  # noqa: E731
    when = datetime.fromisoformat(order["created_at"]).astimezone(INDIA_TIME).strftime("%d %b %Y, %I:%M %p IST")
    lines = "".join(
        f"<tr><td>{e(i['qty'])} × {e(i['name'])}</td><td>₹{i['price'] * i['qty']}</td></tr>"
        for i in order["items"]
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


@router.get("/receipts/{code}")
def get_receipt(code: str):
    with get_db().connection() as conn:
        row = conn.execute("SELECT receipt_object FROM orders WHERE code = %s", (code.upper()[:12],)).fetchone()
    if not row or not row[0]:
        return Response("Receipt not found", status_code=404)
    file = get_bucket().get_blob(row[0])
    if file is None:
        return Response("Receipt not found", status_code=404)
    return Response(
        file.download_as_bytes(),
        media_type="text/html; charset=utf-8",
        headers={
            "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'",  # no scripts on receipts
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, max-age=300",
        },
    )
