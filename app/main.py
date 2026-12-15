"""Backoffice app: DNS -> Load Balancer -> Cloud Run -> Cloud SQL + Redis + GCS.

  /          guestbook website (web.py)
  /api       JSON index
  /e2e       write to Cloud SQL, Redis and GCS, read back (used by the CI smoke test)
  /visits    current state of all three as JSON
  /healthz   liveness
"""
import json
import uuid
from datetime import datetime, timezone

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

import web
from services import bucket, db_pool, redis_client, revision

app = FastAPI(title="backoffice")
app.include_router(web.router)


@app.get("/api")
def api_index():
    return {
        "service": "backoffice",
        "revision": revision(),
        "endpoints": {
            "/": "interactive website",
            "/api/hello, /api/messages, /api/photos, /api/whoami": "website API (each response includes a timed trace)",
            "/healthz": "liveness",
            "/e2e": "write to Cloud SQL, Redis and GCS, read back",
            "/visits": "read current state from all three",
        },
    }


@app.get("/healthz")
def healthz():
    return {"status": "ok"}


@app.get("/e2e")
def e2e(request: Request):
    client_ip = request.headers.get("x-forwarded-for", request.client.host if request.client else "")
    now = datetime.now(timezone.utc).isoformat()
    result = {"revision": revision(), "time": now}

    # 1. Cloud SQL
    try:
        with db_pool().connection() as conn:
            row = conn.execute(
                "INSERT INTO visits (client_ip, revision) VALUES (%s, %s) RETURNING id",
                (client_ip, revision()),
            ).fetchone()
            total = conn.execute("SELECT count(*) FROM visits").fetchone()[0]
        visit_id = row[0]
        result["cloud_sql"] = {"ok": True, "inserted_id": visit_id, "total_rows": total}
    except Exception as e:  # noqa: BLE001
        visit_id = None
        result["cloud_sql"] = {"ok": False, "error": repr(e)}

    # 2. Redis
    try:
        r = redis_client()
        counter = r.incr("visits:counter")
        r.set("visits:last", json.dumps({"id": visit_id, "time": now}))
        result["redis"] = {"ok": True, "counter": counter, "last": json.loads(r.get("visits:last"))}
    except Exception as e:  # noqa: BLE001
        result["redis"] = {"ok": False, "error": repr(e)}

    # 3. GCS
    try:
        name = f"visits/{now}-{uuid.uuid4().hex[:8]}.json"
        payload = json.dumps({"visit_id": visit_id, "client_ip": client_ip, "time": now})
        blob = bucket().blob(name)
        blob.upload_from_string(payload, content_type="application/json")
        read_back = json.loads(bucket().blob(name).download_as_text())
        result["gcs"] = {"ok": True, "object": f"gs://{bucket().name}/{name}", "read_back": read_back}
    except Exception as e:  # noqa: BLE001
        result["gcs"] = {"ok": False, "error": repr(e)}

    result["ok"] = all(result[k]["ok"] for k in ("cloud_sql", "redis", "gcs"))
    return JSONResponse(result, status_code=200 if result["ok"] else 500)


@app.get("/visits")
def visits():
    out = {}
    try:
        with db_pool().connection() as conn:
            rows = conn.execute(
                "SELECT id, created_at, client_ip, revision FROM visits ORDER BY id DESC LIMIT 10"
            ).fetchall()
        out["cloud_sql_last_10"] = [
            {"id": r[0], "created_at": r[1].isoformat(), "client_ip": r[2], "revision": r[3]} for r in rows
        ]
    except Exception as e:  # noqa: BLE001
        out["cloud_sql_error"] = repr(e)
    try:
        out["redis_counter"] = redis_client().get("visits:counter")
    except Exception as e:  # noqa: BLE001
        out["redis_error"] = repr(e)
    try:
        out["gcs_objects"] = [b.name for b in bucket().list_blobs(prefix="visits/", max_results=10)]
    except Exception as e:  # noqa: BLE001
        out["gcs_error"] = repr(e)
    return out
