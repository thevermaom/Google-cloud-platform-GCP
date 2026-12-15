"""
kitchen.py: the kitchen (restaurant staff only).
Every request must send the PIN in the X-Kitchen-Pin header.
The PIN comes from Secret Manager (env KITCHEN_PIN, see terraform/secrets/).

    POST /api/kitchen/login                 ->  check the PIN
    GET  /api/kitchen/orders                ->  orders from the last 24 hours
    POST /api/kitchen/orders/{id}/status    ->  move an order along: received -> preparing -> ready -> served
    POST /api/kitchen/menu/{id}             ->  mark a dish available / sold out
"""
import hmac  # Compares PINs safely (in a way that doesn't leak hints through timing)
import os  # Reads environment variables

from fastapi import APIRouter, Request  # URL group + request info
from pydantic import BaseModel  # Describes and checks the shape of incoming JSON

from connections import get_db  # Database
from helpers import error, reply, too_many  # JSON responses + spam protection
from menu import clear_menu_cache  # Deletes the menu copy in Redis
from orders import ORDER_COLUMNS, order_to_dict  # Reuse the order helpers

router = APIRouter()  # The URLs in this file

STATUSES = ["received", "preparing", "ready", "served"]  # Allowed order statuses, in order


def wrong_pin(request: Request):
    """Returns an error if the PIN is missing or wrong. Returns None if the PIN is correct."""
    pin = os.environ.get("KITCHEN_PIN", "")  # The real PIN
    if not pin:  # The PIN isn't set up
        return error(503, "Kitchen is not configured.")  # 503 = not available
    if too_many(request, "pin", per_minute=30):  # More than 30 tries this minute: someone may be guessing
        return error(429, "Too many attempts. Wait a minute.")
    if not hmac.compare_digest(request.headers.get("x-kitchen-pin", "").encode(), pin.encode()):  # PIN sent by the browser is different
        return error(401, "Wrong PIN.")  # 401 = not allowed
    return None  # PIN is correct


@router.post("/api/kitchen/login")  # The PIN form on the Kitchen tab
def login(request: Request):
    return wrong_pin(request) or reply(ok=True)  # Error if wrong, otherwise {"ok": true}


@router.get("/api/kitchen/orders")  # The orders board
def list_orders(request: Request):
    if problem := wrong_pin(request):  # Check the PIN first
        return problem  # Wrong: stop here
    with get_db().connection() as conn:  # Borrow a database connection
        rows = conn.execute(  # Open orders from the last 24 hours, plus orders served in the last 2 hours
            f"SELECT {ORDER_COLUMNS} FROM orders "
            "WHERE created_at > now() - interval '24 hours' "
            "  AND (status <> 'served' OR updated_at > now() - interval '2 hours') "
            "ORDER BY id DESC LIMIT 80"  # Newest first, at most 80
        ).fetchall()
        order_ids = [row[0] for row in rows]  # Just the order ids
        dishes = {order_id: [] for order_id in order_ids}  # order id -> its dishes (empty for now)
        if order_ids:  # If there are any orders...
            for order_id, name, price, qty in conn.execute(  # ...get the dishes of all of them in one query
                "SELECT order_id, name, price, qty FROM order_items WHERE order_id = ANY(%s) ORDER BY name",
                (order_ids,),
            ).fetchall():
                dishes[order_id].append((name, price, qty))  # Put each dish under its order
    return reply(orders=[order_to_dict(row, dishes[row[0]]) for row in rows])  # Send the orders to the browser


class NewStatus(BaseModel):  # What the browser sends to change a status
    status: str  # e.g. "preparing"


@router.post("/api/kitchen/orders/{order_id}/status")  # e.g. /api/kitchen/orders/12/status
def change_status(request: Request, order_id: int, body: NewStatus):
    if problem := wrong_pin(request):  # Check the PIN first
        return problem
    if body.status not in STATUSES:  # Not one of the 4 allowed statuses
        return error(400, "Unknown status.")
    with get_db().connection() as conn:  # Update the order
        updated = conn.execute(
            "UPDATE orders SET status = %s, updated_at = now() WHERE id = %s RETURNING id", (body.status, order_id)
        ).fetchone()  # Gives back the id if the order existed
    if not updated:  # No such order
        return error(404, "Order not found.")
    return reply(ok=True)  # Done. The customer's page sees the new status within 5 seconds.


class Availability(BaseModel):  # What the browser sends to change a dish
    available: bool  # true = available, false = sold out


@router.post("/api/kitchen/menu/{dish_id}")  # e.g. /api/kitchen/menu/5
def set_availability(request: Request, dish_id: int, body: Availability):
    if problem := wrong_pin(request):  # Check the PIN first
        return problem
    with get_db().connection() as conn:  # Update the dish
        updated = conn.execute(
            "UPDATE menu_items SET available = %s WHERE id = %s RETURNING id", (body.available, dish_id)
        ).fetchone()  # Gives back the id if the dish existed
    if not updated:  # No such dish
        return error(404, "Dish not found.")
    clear_menu_cache()  # Delete the menu copy in Redis, so customers see the change straight away
    return reply(ok=True)  # Done
