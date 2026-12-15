"""
The kitchen (restaurant staff only). Every request must send the PIN in the X-Kitchen-Pin header.
The PIN comes from Secret Manager (env KITCHEN_PIN, see terraform/secrets/).

    POST /api/kitchen/login                 ->  check the PIN
    GET  /api/kitchen/orders                ->  orders from the last 24 hours
    POST /api/kitchen/orders/{id}/status    ->  move an order along: received -> preparing -> ready -> served
    POST /api/kitchen/menu/{id}             ->  mark a dish available / sold out
"""
import hmac
import os

from fastapi import APIRouter, Request
from pydantic import BaseModel

from connections import get_db
from helpers import error, reply, too_many
from menu import clear_menu_cache
from orders import ORDER_COLUMNS, order_to_dict

router = APIRouter()

STATUSES = ["received", "preparing", "ready", "served"]


def wrong_pin(request: Request):
    """Returns an error if the PIN is missing or wrong, otherwise None."""
    pin = os.environ.get("KITCHEN_PIN", "")
    if not pin:
        return error(503, "Kitchen is not configured.")
    if too_many(request, "pin", per_minute=30):
        return error(429, "Too many attempts. Wait a minute.")
    if not hmac.compare_digest(request.headers.get("x-kitchen-pin", "").encode(), pin.encode()):
        return error(401, "Wrong PIN.")
    return None


@router.post("/api/kitchen/login")
def login(request: Request):
    return wrong_pin(request) or reply(ok=True)


@router.get("/api/kitchen/orders")
def list_orders(request: Request):
    if problem := wrong_pin(request):
        return problem
    with get_db().connection() as conn:
        # Open orders from the last 24 h, plus orders served in the last 2 h
        rows = conn.execute(
            f"SELECT {ORDER_COLUMNS} FROM orders "
            "WHERE created_at > now() - interval '24 hours' "
            "  AND (status <> 'served' OR updated_at > now() - interval '2 hours') "
            "ORDER BY id DESC LIMIT 80"
        ).fetchall()
        order_ids = [row[0] for row in rows]
        dishes = {order_id: [] for order_id in order_ids}
        if order_ids:
            for order_id, name, price, qty in conn.execute(
                "SELECT order_id, name, price, qty FROM order_items WHERE order_id = ANY(%s) ORDER BY name",
                (order_ids,),
            ).fetchall():
                dishes[order_id].append((name, price, qty))
    return reply(orders=[order_to_dict(row, dishes[row[0]]) for row in rows])


class NewStatus(BaseModel):
    status: str


@router.post("/api/kitchen/orders/{order_id}/status")
def change_status(request: Request, order_id: int, body: NewStatus):
    if problem := wrong_pin(request):
        return problem
    if body.status not in STATUSES:
        return error(400, "Unknown status.")
    with get_db().connection() as conn:
        updated = conn.execute(
            "UPDATE orders SET status = %s, updated_at = now() WHERE id = %s RETURNING id", (body.status, order_id)
        ).fetchone()
    if not updated:
        return error(404, "Order not found.")
    return reply(ok=True)


class Availability(BaseModel):
    available: bool


@router.post("/api/kitchen/menu/{dish_id}")
def set_availability(request: Request, dish_id: int, body: Availability):
    if problem := wrong_pin(request):
        return problem
    with get_db().connection() as conn:
        updated = conn.execute(
            "UPDATE menu_items SET available = %s WHERE id = %s RETURNING id", (body.available, dish_id)
        ).fetchone()
    if not updated:
        return error(404, "Dish not found.")
    clear_menu_cache()
    return reply(ok=True)
