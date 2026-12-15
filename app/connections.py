"""
connections.py: connections to the 3 places where the app keeps data.

    Cloud SQL (PostgreSQL)  ->  menu and orders           env: DB_HOST, DB_NAME, DB_USER, DB_PASS
    Redis                   ->  fast cache and counters   env: REDIS_HOST, REDIS_PORT
    Cloud Storage bucket    ->  receipt files             env: GCS_BUCKET

Cloud Run sets these env vars (see terraform/cloudrun/main.tf).
Each connection is opened once, the first time it's needed, and then reused.
"""
import os  # Reads environment variables (os.environ)

import redis  # Redis library
from google.cloud import storage  # Cloud Storage library
from psycopg_pool import ConnectionPool  # Keeps a few PostgreSQL connections open for reuse

from starter_menu import STARTER_MENU  # The dishes to add on first start

_db = None  # The database connection pool (created on first use)
_redis = None  # The Redis connection (created on first use)
_bucket = None  # The bucket (created on first use)

# The tables the app needs. "IF NOT EXISTS" means: only create it if it isn't there yet,
# so this is safe to run every time the app starts.
TABLES = [
    # visits: used only by the /e2e health check
    """CREATE TABLE IF NOT EXISTS visits (
           id         SERIAL PRIMARY KEY,                  -- 1, 2, 3... added automatically
           created_at TIMESTAMPTZ NOT NULL DEFAULT now(),  -- when the row was added
           client_ip  TEXT,                                -- who called /e2e
           revision   TEXT                                 -- which app version answered
       )""",
    # menu_items: one row per dish
    """CREATE TABLE IF NOT EXISTS menu_items (
           id          SERIAL PRIMARY KEY,                 -- dish number
           name        TEXT NOT NULL,                      -- e.g. Butter Chicken
           description TEXT NOT NULL,                      -- short description
           category    TEXT NOT NULL,                      -- e.g. Mains
           price       INTEGER NOT NULL,                   -- in rupees
           emoji       TEXT NOT NULL,                      -- picture shown on the page
           veg         BOOLEAN NOT NULL,                   -- vegetarian? true/false
           available   BOOLEAN NOT NULL DEFAULT TRUE,      -- false = sold out
           sort        INTEGER NOT NULL DEFAULT 0          -- position on the menu
       )""",
    # orders: one row per order
    """CREATE TABLE IF NOT EXISTS orders (
           id             SERIAL PRIMARY KEY,              -- order number (internal)
           code           TEXT NOT NULL UNIQUE,            -- short code shown to the customer, e.g. 3G6XSE
           customer       TEXT NOT NULL,                   -- customer's name
           table_no       TEXT NOT NULL,                   -- e.g. Table 4, or Takeaway
           note           TEXT NOT NULL DEFAULT '',        -- note for the kitchen
           status         TEXT NOT NULL DEFAULT 'received',-- received / preparing / ready / served
           subtotal       INTEGER NOT NULL,                -- food total, in rupees
           tax            INTEGER NOT NULL,                -- GST, in rupees
           total          INTEGER NOT NULL,                -- subtotal + tax
           receipt_object TEXT,                            -- path of the receipt file in the bucket
           created_at     TIMESTAMPTZ NOT NULL DEFAULT now(), -- when it was ordered
           updated_at     TIMESTAMPTZ NOT NULL DEFAULT now()  -- when the status last changed
       )""",
    # order_items: the dishes inside each order
    """CREATE TABLE IF NOT EXISTS order_items (
           order_id INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE, -- which order (deleted with it)
           item_id  INTEGER NOT NULL,                      -- which dish
           name     TEXT NOT NULL,                         -- dish name at the time of ordering
           price    INTEGER NOT NULL,                      -- dish price at the time of ordering
           qty      INTEGER NOT NULL                       -- how many
       )""",
]


def get_db() -> ConnectionPool:
    """Cloud SQL. Use it like:  with get_db().connection() as conn: conn.execute(...)"""
    global _db  # We change the _db variable defined at the top of the file
    if _db is None:  # Only the first time
        _db = ConnectionPool(  # Open a pool of database connections
            conninfo="",  # Connection details are given in kwargs below instead
            kwargs={
                "host": os.environ["DB_HOST"],  # Database private IP
                "dbname": os.environ.get("DB_NAME", "appdb"),  # Database name
                "user": os.environ.get("DB_USER", "app"),  # User name
                "password": os.environ["DB_PASS"],  # Password (from Secret Manager)
                "connect_timeout": 5,  # Give up after 5 seconds if the database doesn't answer
            },
            min_size=1,  # Keep at least 1 connection open
            max_size=5,  # Open at most 5 at the same time
            open=True,  # Connect now
        )
        with _db.connection() as conn:  # Borrow one connection
            for sql in TABLES:  # For each table above...
                conn.execute(sql)  # ...create it if it doesn't exist
            add_starter_menu(conn)  # Add the dishes if the menu is empty
    return _db  # Give back the pool


def add_starter_menu(conn) -> None:
    """Fills the menu the first time the app starts (when the menu table is empty)."""
    conn.execute("SELECT pg_advisory_xact_lock(4242)")  # A lock: if 2 copies of the app start together, only one adds the menu
    if conn.execute("SELECT count(*) FROM menu_items").fetchone()[0] > 0:  # Are there dishes already?
        return  # Yes: nothing to do
    for position, (category, name, description, price, emoji, veg) in enumerate(STARTER_MENU):  # For each dish (position = 0, 1, 2...)
        conn.execute(  # Add it to the table
            "INSERT INTO menu_items (category, name, description, price, emoji, veg, sort) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s)",  # %s = a value filled in safely below
            (category, name, description, price, emoji, veg, position),  # The values
        )


def get_redis() -> redis.Redis:
    """Redis (Memorystore)."""
    global _redis  # We change the _redis variable defined at the top of the file
    if _redis is None:  # Only the first time
        _redis = redis.Redis(  # Connect to Redis
            host=os.environ["REDIS_HOST"],  # Redis private IP
            port=int(os.environ.get("REDIS_PORT", "6379")),  # Redis port (6379 is the normal one)
            socket_timeout=5,  # Give up after 5 seconds if Redis doesn't answer
            decode_responses=True,  # Give back text instead of raw bytes
        )
    return _redis  # Give back the connection


def get_bucket() -> storage.Bucket:
    """Cloud Storage bucket. Cloud Run's service account has permission, so no key is needed."""
    global _bucket  # We change the _bucket variable defined at the top of the file
    if _bucket is None:  # Only the first time
        _bucket = storage.Client().bucket(os.environ["GCS_BUCKET"])  # Connect to the bucket named in GCS_BUCKET
    return _bucket  # Give back the bucket
