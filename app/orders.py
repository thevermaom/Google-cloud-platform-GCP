"""
orders.py: customer orders.

    POST /api/orders          ->  place an order       (saved in Cloud SQL, receipt saved in Cloud Storage)
    GET  /api/orders/{code}   ->  check an order's status
    GET  /receipts/{code}     ->  the receipt page, read from Cloud Storage
"""
import html  # Escapes text so customer input can't become HTML code
import secrets  # Secure random choices (for order codes)
from datetime import datetime  # Dates and times

from fastapi import APIRouter, Request  # URL group + request info
from fastapi.responses import Response  # A plain response (for the receipt page)
from pydantic import BaseModel  # Describes and checks the shape of incoming JSON

from connections import get_bucket, get_db, get_redis  # Bucket, database, Redis
from helpers import error, reply, too_many  # JSON responses + spam protection
from menu import INDIA_TIME, popular_key  # Indian time zone + today's popularity key

router = APIRouter()  # The URLs in this file

GST_PERCENT = 5  # Tax added to every order
CODE_LETTERS = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"  # Letters for order codes (no 0/O or 1/I, so they're easy to read)
# The columns we read from the orders table, in this order
ORDER_COLUMNS = "id, code, customer, table_no, note, status, subtotal, tax, total, receipt_object, created_at, updated_at"


# ================================================================ shared with kitchen.py

def order_to_dict(row, items) -> dict:
    """Turns one `orders` row + its dishes into the JSON the website uses."""
    return {
        "id": row[0],  # Internal order number
        "code": row[1],  # Code shown to the customer
        "customer": row[2],  # Customer's name
        "table": row[3],  # Table or Takeaway
        "note": row[4],  # Note for the kitchen
        "status": row[5],  # received / preparing / ready / served
        "subtotal": row[6],  # Food total
        "tax": row[7],  # GST
        "total": row[8],  # Subtotal + GST
        "has_receipt": bool(row[9]),  # Is there a receipt file in the bucket?
        "created_at": row[10].isoformat(),  # When it was ordered (as text)
        "updated_at": row[11].isoformat(),  # When the status last changed (as text)
        "items": [{"name": name, "price": price, "qty": qty} for name, price, qty in items],  # The dishes
    }


def find_order(conn, column: str, value) -> dict | None:
    """Loads one order by its `id` or its `code`. Returns None if it doesn't exist."""
    row = conn.execute(f"SELECT {ORDER_COLUMNS} FROM orders WHERE {column} = %s", (value,)).fetchone()  # Find the order
    if not row:  # Not found
        return None
    items = conn.execute(  # Find its dishes
        "SELECT name, price, qty FROM order_items WHERE order_id = %s ORDER BY name", (row[0],)
    ).fetchall()
    return order_to_dict(row, items)  # Combine them into one dictionary


# ================================================================ place an order

class OrderLine(BaseModel):  # One line of the cart
    id: int  # Dish id
    qty: int  # How many


class NewOrder(BaseModel):  # What the browser sends when placing an order
    customer: str = ""  # Customer's name
    table: str = ""  # Table or Takeaway
    note: str = ""  # Note for the kitchen
    items: list[OrderLine] = []  # The cart


@router.post("/api/orders")  # When the browser sends a new order...
def place_order(request: Request, order_in: NewOrder):
    # ---- 1. Check the form ----
    customer = order_in.customer.strip()[:40]  # Remove spaces at the ends, max 40 characters
    table = order_in.table.strip()[:20]  # Max 20 characters
    note = order_in.note.strip()[:200]  # Max 200 characters
    if not customer:  # Name is empty
        return error(400, "Please enter your name.")  # 400 = bad input
    if not table:  # No table chosen
        return error(400, "Please choose a table or takeaway.")

    quantities: dict[int, int] = {}  # dish id -> how many
    for line in order_in.items:  # For each cart line...
        if line.qty > 0:  # ...ignore zero or negative amounts
            quantities[line.id] = min(quantities.get(line.id, 0) + line.qty, 20)  # Add it up, max 20 of each dish
    if not quantities:  # Nothing in the cart
        return error(400, "Your cart is empty.")
    if len(quantities) > 30:  # Suspiciously big
        return error(400, "Too many different dishes in one order.")
    if too_many(request, "order", per_minute=5):  # More than 5 orders this minute from this visitor
        return error(429, "Too many orders from you just now. Please wait a minute.")  # 429 = too many requests

    # ---- 2. Save the order in Cloud SQL ----
    try:
        with get_db().connection() as conn:  # Everything inside is one transaction: all saved, or nothing
            dishes = {  # Look up the ordered dishes: dish id -> name, price, available
                row[0]: {"name": row[1], "price": row[2], "available": row[3]}
                for row in conn.execute(
                    "SELECT id, name, price, available FROM menu_items WHERE id = ANY(%s)", (list(quantities),)
                ).fetchall()
            }
            if any(dish_id not in dishes for dish_id in quantities):  # A dish id that doesn't exist
                return error(400, "Some dishes are no longer on the menu. Please refresh.")
            sold_out = [dishes[i]["name"] for i in quantities if not dishes[i]["available"]]  # Names of sold-out dishes
            if sold_out:  # Can't order sold-out dishes
                return error(409, f"Sorry, sold out: {', '.join(sold_out)}. Please remove it from your cart.")  # 409 = conflict

            # Prices always come from the database, never from the browser (so nobody can change them)
            subtotal = sum(dishes[i]["price"] * qty for i, qty in quantities.items())  # Price × quantity, added up
            tax = (subtotal * GST_PERCENT + 50) // 100  # 5% GST, rounded to the nearest rupee (same as the website)
            total = subtotal + tax  # What the customer pays

            code = new_order_code(conn)  # A new code like 3G6XSE
            order_id = conn.execute(  # Add the order row and get its id back
                "INSERT INTO orders (code, customer, table_no, note, subtotal, tax, total) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING id",
                (code, customer, table, note, subtotal, tax, total),
            ).fetchone()[0]
            for dish_id, qty in quantities.items():  # For each dish in the order...
                conn.execute(  # ...add a row to order_items
                    "INSERT INTO order_items (order_id, item_id, name, price, qty) VALUES (%s, %s, %s, %s, %s)",
                    (order_id, dish_id, dishes[dish_id]["name"], dishes[dish_id]["price"], qty),
                )
            order = find_order(conn, "id", order_id)  # Read the whole order back
    except Exception as e:  # Something went wrong with the database
        return error(500, f"Could not place the order: {type(e).__name__}")  # 500 = server problem

    # ---- 3. Save the receipt in Cloud Storage (the order is already saved, even if this fails) ----
    try:
        receipt_path = f"receipts/{code}.html"  # File name in the bucket
        get_bucket().blob(receipt_path).upload_from_string(  # Upload the receipt
            receipt_html(order), content_type="text/html; charset=utf-8"  # It's an HTML page
        )
        with get_db().connection() as conn:  # Remember where the receipt is
            conn.execute("UPDATE orders SET receipt_object = %s WHERE id = %s", (receipt_path, order_id))
        order["has_receipt"] = True  # Tell the website a receipt exists
    except Exception:  # Upload failed
        pass  # The order still counts; there's just no receipt

    # ---- 4. Count the dishes for "Popular today" in Redis ----
    try:
        for dish_id, qty in quantities.items():  # For each dish...
            get_redis().zincrby(popular_key(), qty, str(dish_id))  # ...add its quantity to today's ranking
        get_redis().expire(popular_key(), 2 * 86400)  # Delete the ranking after 2 days
    except Exception:  # If Redis is down...
        pass  # ...the badge just won't update

    return reply(201, order=order)  # 201 = created. Send the order back to the browser.


def new_order_code(conn) -> str:
    """A random 6-letter code like 3G6XSE that no other order uses."""
    while True:  # Keep trying until we find an unused one (almost always the first try)
        code = "".join(secrets.choice(CODE_LETTERS) for _ in range(6))  # 6 random letters/digits
        if not conn.execute("SELECT 1 FROM orders WHERE code = %s", (code,)).fetchone():  # Not used yet?
            return code  # Use it


# ================================================================ check an order

@router.get("/api/orders/{code}")  # e.g. /api/orders/3G6XSE
def get_order(code: str):
    try:
        with get_db().connection() as conn:  # Borrow a database connection
            order = find_order(conn, "code", code.upper()[:12])  # Look it up (codes are capital letters)
    except Exception as e:  # Database problem
        return error(500, f"Could not load the order: {type(e).__name__}")
    if not order:  # No such order
        return error(404, "Order not found.")  # 404 = not found
    return reply(order=order)  # Send it to the browser


# ================================================================ receipts

def receipt_html(order: dict) -> str:
    """Makes the receipt page. Everything the customer typed is escaped, so it can't run as code."""
    e = lambda value: html.escape(str(value))  # noqa: E731  # Short name: e(x) = safe version of x
    when = datetime.fromisoformat(order["created_at"]).astimezone(INDIA_TIME).strftime("%d %b %Y, %I:%M %p IST")  # e.g. 15 Dec 2026, 04:43 PM IST
    lines = "".join(  # One table row per dish
        f"<tr><td>{e(i['qty'])} × {e(i['name'])}</td><td>₹{i['price'] * i['qty']}</td></tr>"
        for i in order["items"]
    )
    note = f"<p><b>Note:</b> {e(order['note'])}</p>" if order["note"] else ""  # The note, if there is one
    # The whole page. {{ and }} are a literal { and } in an f-string (needed for the CSS).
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


@router.get("/receipts/{code}")  # e.g. /receipts/3G6XSE
def get_receipt(code: str):
    with get_db().connection() as conn:  # Find where the receipt file is
        row = conn.execute("SELECT receipt_object FROM orders WHERE code = %s", (code.upper()[:12],)).fetchone()
    if not row or not row[0]:  # No order, or no receipt saved
        return Response("Receipt not found", status_code=404)
    file = get_bucket().get_blob(row[0])  # Find the file in the bucket
    if file is None:  # File is missing
        return Response("Receipt not found", status_code=404)
    return Response(  # Send the file to the browser
        file.download_as_bytes(),  # The file's contents
        media_type="text/html; charset=utf-8",  # It's an HTML page
        headers={
            "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'",  # Safety: no scripts can run on a receipt
            "X-Content-Type-Options": "nosniff",  # Safety: browser must treat it as HTML, nothing else
            "Cache-Control": "private, max-age=300",  # The browser may keep it for 5 minutes
        },
    )
