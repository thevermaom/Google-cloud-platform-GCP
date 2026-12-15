"""
The menu.

    GET /api/menu  ->  all dishes + today's 3 most popular dishes

The menu is stored in Cloud SQL. A copy is kept in Redis for 60 seconds,
so most visitors are served from Redis without asking the database.
"""
import json
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter

from connections import get_db, get_redis
from helpers import error, reply

router = APIRouter()

MENU_CACHE_KEY = "menu:v1"
MENU_CACHE_SECONDS = 60
INDIA_TIME = timezone(timedelta(hours=5, minutes=30))


def popular_key() -> str:
    """Redis key for today's popularity ranking, e.g. popular:2026-12-15 (resets every day)."""
    return "popular:" + datetime.now(INDIA_TIME).strftime("%Y-%m-%d")


def clear_menu_cache() -> None:
    """Called when the kitchen changes the menu, so customers see the change at once."""
    try:
        get_redis().delete(MENU_CACHE_KEY)
    except Exception:
        pass


def load_menu() -> tuple[list[dict], str]:
    """Returns (dishes, where they came from: "redis" or "sql")."""
    # 1. Try the copy in Redis
    try:
        saved = get_redis().get(MENU_CACHE_KEY)
        if saved:
            return json.loads(saved), "redis"
    except Exception:
        pass

    # 2. Not in Redis: read from the database
    with get_db().connection() as conn:
        rows = conn.execute(
            "SELECT id, category, name, description, price, emoji, veg, available "
            "FROM menu_items ORDER BY sort, id"
        ).fetchall()
    dishes = [
        {"id": r[0], "category": r[1], "name": r[2], "description": r[3],
         "price": r[4], "emoji": r[5], "veg": r[6], "available": r[7]}
        for r in rows
    ]

    # 3. Save a copy in Redis for next time
    try:
        get_redis().set(MENU_CACHE_KEY, json.dumps(dishes), ex=MENU_CACHE_SECONDS)
    except Exception:
        pass
    return dishes, "sql"


@router.get("/api/menu")
def get_menu():
    try:
        dishes, source = load_menu()
    except Exception as e:
        return error(500, f"Menu unavailable: {type(e).__name__}")

    # Top 3 dishes ordered today (a Redis "sorted set": dish id -> how many ordered)
    try:
        popular = [int(dish_id) for dish_id in get_redis().zrevrange(popular_key(), 0, 2)]
    except Exception:
        popular = []

    return reply(items=dishes, popular=popular, source=source)
