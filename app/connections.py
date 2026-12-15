"""
Connections to the 3 places where the app keeps data.

    Cloud SQL (PostgreSQL)  ->  menu and orders           env: DB_HOST, DB_NAME, DB_USER, DB_PASS
    Redis                   ->  fast cache and counters   env: REDIS_HOST, REDIS_PORT
    Cloud Storage bucket    ->  receipt files             env: GCS_BUCKET

Cloud Run sets these env vars (see terraform/cloudrun/main.tf).
Each connection is opened once, the first time it's needed, and then reused.
"""
import os

import redis
from google.cloud import storage
from psycopg_pool import ConnectionPool

from starter_menu import STARTER_MENU

_db = None
_redis = None
_bucket = None

# Tables the app needs. "IF NOT EXISTS" makes this safe to run on every start.
TABLES = [
    # Used only by the /e2e health check
    """CREATE TABLE IF NOT EXISTS visits (
           id         SERIAL PRIMARY KEY,
           created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
           client_ip  TEXT,
           revision   TEXT
       )""",
    # One row per dish
    """CREATE TABLE IF NOT EXISTS menu_items (
           id          SERIAL PRIMARY KEY,
           name        TEXT NOT NULL,
           description TEXT NOT NULL,
           category    TEXT NOT NULL,
           price       INTEGER NOT NULL,          -- in rupees
           emoji       TEXT NOT NULL,
           veg         BOOLEAN NOT NULL,
           available   BOOLEAN NOT NULL DEFAULT TRUE,
           sort        INTEGER NOT NULL DEFAULT 0
       )""",
    # One row per order
    """CREATE TABLE IF NOT EXISTS orders (
           id             SERIAL PRIMARY KEY,
           code           TEXT NOT NULL UNIQUE,   -- short code shown to the customer, e.g. 3G6XSE
           customer       TEXT NOT NULL,
           table_no       TEXT NOT NULL,
           note           TEXT NOT NULL DEFAULT '',
           status         TEXT NOT NULL DEFAULT 'received',
           subtotal       INTEGER NOT NULL,
           tax            INTEGER NOT NULL,
           total          INTEGER NOT NULL,
           receipt_object TEXT,                   -- path of the receipt file in the bucket
           created_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
           updated_at     TIMESTAMPTZ NOT NULL DEFAULT now()
       )""",
    # The dishes inside each order
    """CREATE TABLE IF NOT EXISTS order_items (
           order_id INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
           item_id  INTEGER NOT NULL,
           name     TEXT NOT NULL,
           price    INTEGER NOT NULL,
           qty      INTEGER NOT NULL
       )""",
]


def get_db() -> ConnectionPool:
    """Cloud SQL. Use it as:  with get_db().connection() as conn: conn.execute(...)"""
    global _db
    if _db is None:
        _db = ConnectionPool(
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
        with _db.connection() as conn:
            for sql in TABLES:
                conn.execute(sql)
            add_starter_menu(conn)
    return _db


def add_starter_menu(conn) -> None:
    """Fills the menu the first time the app starts (when the table is empty)."""
    conn.execute("SELECT pg_advisory_xact_lock(4242)")  # if 2 containers start together, only one adds the menu
    if conn.execute("SELECT count(*) FROM menu_items").fetchone()[0] > 0:
        return
    for position, (category, name, description, price, emoji, veg) in enumerate(STARTER_MENU):
        conn.execute(
            "INSERT INTO menu_items (category, name, description, price, emoji, veg, sort) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s)",
            (category, name, description, price, emoji, veg, position),
        )


def get_redis() -> redis.Redis:
    """Redis (Memorystore)."""
    global _redis
    if _redis is None:
        _redis = redis.Redis(
            host=os.environ["REDIS_HOST"],
            port=int(os.environ.get("REDIS_PORT", "6379")),
            socket_timeout=5,
            decode_responses=True,
        )
    return _redis


def get_bucket() -> storage.Bucket:
    """Cloud Storage bucket. Cloud Run's service account gives the permission, so no key is needed."""
    global _bucket
    if _bucket is None:
        _bucket = storage.Client().bucket(os.environ["GCS_BUCKET"])
    return _bucket
