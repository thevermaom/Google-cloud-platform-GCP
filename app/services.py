"""Connections to the three backing services. Each is created once per container
and reused across requests.

  Cloud SQL (Postgres) -> private IP inside the VPC   (env: DB_HOST, DB_NAME, DB_USER, DB_PASS)
  Memorystore (Redis)  -> private IP inside the VPC   (env: REDIS_HOST, REDIS_PORT)
  Cloud Storage bucket -> Google API, auth = the Cloud Run service account (env: GCS_BUCKET)
"""
import os

import redis
from google.cloud import storage
from psycopg_pool import ConnectionPool

_pool = None
_redis = None
_bucket = None

SCHEMA = [
    """CREATE TABLE IF NOT EXISTS visits (
           id         SERIAL PRIMARY KEY,
           created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
           client_ip  TEXT,
           revision   TEXT
       )""",
    """CREATE TABLE IF NOT EXISTS menu_items (
           id          SERIAL PRIMARY KEY,
           name        TEXT NOT NULL,
           description TEXT NOT NULL,
           category    TEXT NOT NULL,
           price       INTEGER NOT NULL,
           emoji       TEXT NOT NULL,
           veg         BOOLEAN NOT NULL,
           available   BOOLEAN NOT NULL DEFAULT TRUE,
           sort        INTEGER NOT NULL DEFAULT 0
       )""",
    """CREATE TABLE IF NOT EXISTS orders (
           id             SERIAL PRIMARY KEY,
           code           TEXT NOT NULL UNIQUE,
           customer       TEXT NOT NULL,
           table_no       TEXT NOT NULL,
           note           TEXT NOT NULL DEFAULT '',
           status         TEXT NOT NULL DEFAULT 'received',
           subtotal       INTEGER NOT NULL,
           tax            INTEGER NOT NULL,
           total          INTEGER NOT NULL,
           receipt_object TEXT,
           created_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
           updated_at     TIMESTAMPTZ NOT NULL DEFAULT now()
       )""",
    """CREATE TABLE IF NOT EXISTS order_items (
           order_id INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
           item_id  INTEGER NOT NULL,
           name     TEXT NOT NULL,
           price    INTEGER NOT NULL,
           qty      INTEGER NOT NULL
       )""",
]

# Starter menu, inserted once when the menu table is empty.
# (category, name, description, price in rupees, emoji, vegetarian)
SEED_MENU = [
    ("Starters", "Paneer Tikka", "Chargrilled cottage cheese with peppers and onion", 240, "🍢", True),
    ("Starters", "Chicken 65", "Crispy, spicy fried chicken with curry leaves", 260, "🍗", False),
    ("Starters", "Samosa (2 pcs)", "Flaky pastry with spiced potato and peas", 80, "🥟", True),
    ("Starters", "Masala Fries", "Fries tossed in chaat masala", 120, "🍟", True),
    ("Mains", "Butter Chicken", "Tandoori chicken in a creamy tomato gravy", 340, "🍛", False),
    ("Mains", "Dal Makhani", "Black lentils slow-cooked with butter and cream", 220, "🥣", True),
    ("Mains", "Palak Paneer", "Cottage cheese in a smooth spinach gravy", 250, "🥬", True),
    ("Mains", "Chicken Biryani", "Fragrant basmati layered with spiced chicken", 320, "🍚", False),
    ("Mains", "Veg Biryani", "Basmati rice with garden vegetables and saffron", 260, "🍚", True),
    ("Breads & Rice", "Butter Naan", "Soft tandoor bread brushed with butter", 50, "🫓", True),
    ("Breads & Rice", "Garlic Naan", "Tandoor bread with garlic and coriander", 60, "🧄", True),
    ("Breads & Rice", "Jeera Rice", "Basmati rice tempered with cumin", 140, "🍚", True),
    ("Desserts & Drinks", "Gulab Jamun", "Warm milk dumplings in rose syrup", 90, "🍡", True),
    ("Desserts & Drinks", "Mango Lassi", "Chilled yoghurt drink with Alphonso mango", 110, "🥭", True),
    ("Desserts & Drinks", "Masala Chai", "Spiced Indian tea with milk", 40, "☕", True),
]


def _seed_menu(conn) -> None:
    conn.execute("SELECT pg_advisory_xact_lock(4242)")  # only one container seeds
    if conn.execute("SELECT count(*) FROM menu_items").fetchone()[0] == 0:
        for i, (cat, name, desc, price, emoji, veg) in enumerate(SEED_MENU):
            conn.execute(
                "INSERT INTO menu_items (category, name, description, price, emoji, veg, sort) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s)",
                (cat, name, desc, price, emoji, veg, i),
            )


def db_pool() -> ConnectionPool:
    global _pool
    if _pool is None:
        _pool = ConnectionPool(
            conninfo="",
            kwargs={
                "host": os.environ["DB_HOST"],
                "dbname": os.environ.get("DB_NAME", "appdb"),
                "user": os.environ.get("DB_USER", "app"),
                "password": os.environ["DB_PASS"],
                "connect_timeout": 5,
            },
            min_size=1,
            max_size=5,
            open=True,
        )
        with _pool.connection() as conn:
            for stmt in SCHEMA:
                conn.execute(stmt)
            _seed_menu(conn)
    return _pool


def redis_client() -> redis.Redis:
    global _redis
    if _redis is None:
        _redis = redis.Redis(
            host=os.environ["REDIS_HOST"],
            port=int(os.environ.get("REDIS_PORT", "6379")),
            socket_timeout=5,
            decode_responses=True,
        )
    return _redis


def bucket() -> storage.Bucket:
    global _bucket
    if _bucket is None:
        _bucket = storage.Client().bucket(os.environ["GCS_BUCKET"])
    return _bucket


def revision() -> str:
    return os.environ.get("K_REVISION", "local")
