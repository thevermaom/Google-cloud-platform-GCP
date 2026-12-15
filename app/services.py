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
    """CREATE TABLE IF NOT EXISTS notes (
           id          SERIAL PRIMARY KEY,
           author      TEXT NOT NULL,
           message     TEXT NOT NULL,
           file_name   TEXT,
           file_object TEXT,
           created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
       )""",
]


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
