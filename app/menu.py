"""
menu.py: the menu.

    GET /api/menu  ->  all dishes + today's 3 most popular dishes

The menu is stored in Cloud SQL. A copy is kept in Redis for 60 seconds,
so most visitors are served from Redis without asking the database.
"""
import json  # Turns Python lists into text and back (to store the menu in Redis)
from datetime import datetime, timedelta, timezone  # Dates and times

from fastapi import APIRouter  # A group of URLs that main.py adds to the app

from connections import get_db, get_redis  # Database and Redis
from helpers import error, reply  # JSON responses

router = APIRouter()  # The URLs in this file

MENU_CACHE_KEY = "menu:v1"  # Name of the menu copy in Redis
MENU_CACHE_SECONDS = 60  # How long Redis keeps the copy
INDIA_TIME = timezone(timedelta(hours=5, minutes=30))  # Indian time zone (UTC+5:30)


def popular_key() -> str:
    """Redis key for today's popularity ranking, e.g. popular:2026-12-15 (a new one every day)."""
    return "popular:" + datetime.now(INDIA_TIME).strftime("%Y-%m-%d")  # Today's date in India


def clear_menu_cache() -> None:
    """Delete the menu copy in Redis. Called when the kitchen changes the menu, so customers see it at once."""
    try:
        get_redis().delete(MENU_CACHE_KEY)  # Delete the copy
    except Exception:  # If Redis is down...
        pass  # ...ignore it; the copy expires by itself within 60 seconds


def load_menu() -> tuple[list[dict], str]:
    """Returns (the dishes, where they came from: "redis" or "sql")."""
    # 1. Try the copy in Redis first (fast)
    try:
        saved = get_redis().get(MENU_CACHE_KEY)  # Read the copy (None if there isn't one)
        if saved:  # Found it
            return json.loads(saved), "redis"  # Turn the text back into a list and return it
    except Exception:  # If Redis is down...
        pass  # ...just use the database

    # 2. No copy in Redis: read the menu from the database
    with get_db().connection() as conn:  # Borrow a database connection
        rows = conn.execute(  # Run the query
            "SELECT id, category, name, description, price, emoji, veg, available "
            "FROM menu_items ORDER BY sort, id"  # In menu order
        ).fetchall()  # Get all the rows
    dishes = [  # Turn each row into a dictionary the website understands
        {"id": r[0], "category": r[1], "name": r[2], "description": r[3],
         "price": r[4], "emoji": r[5], "veg": r[6], "available": r[7]}
        for r in rows  # One per row
    ]

    # 3. Save a copy in Redis for the next visitors
    try:
        get_redis().set(MENU_CACHE_KEY, json.dumps(dishes), ex=MENU_CACHE_SECONDS)  # ex = delete after 60 seconds
    except Exception:  # If Redis is down...
        pass  # ...never mind
    return dishes, "sql"  # Return the dishes, and say they came from the database


@router.get("/api/menu")  # When the browser asks for /api/menu...
def get_menu():
    try:
        dishes, source = load_menu()  # Get the menu (from Redis or the database)
    except Exception as e:  # Neither worked
        return error(500, f"Menu unavailable: {type(e).__name__}")  # 500 = server problem

    # Today's top 3 dishes. A Redis "sorted set" keeps: dish id -> how many were ordered today.
    try:
        popular = [int(dish_id) for dish_id in get_redis().zrevrange(popular_key(), 0, 2)]  # Highest 3 first
    except Exception:  # If Redis is down...
        popular = []  # ...no "popular" badges

    return reply(items=dishes, popular=popular, source=source)  # Send it all to the browser
