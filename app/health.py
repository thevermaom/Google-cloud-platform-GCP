"""
health.py: health checks (not part of the website).

    GET /healthz  ->  "the app is running"
    GET /e2e      ->  writes to and reads from Cloud SQL, Redis and Cloud Storage.
                      GitHub Actions calls it after every deploy (see .github/workflows/deploy.yml).
"""
import json  # Turns Python data into text and back
import os  # Reads environment variables
import uuid  # Random IDs (for unique file names)
from datetime import datetime, timezone  # Dates and times

from fastapi import APIRouter, Request  # URL group + request info
from fastapi.responses import JSONResponse  # Sends JSON back

from connections import get_bucket, get_db, get_redis  # Bucket, database, Redis
from helpers import visitor_ip  # The caller's IP

router = APIRouter()  # The URLs in this file


@router.get("/healthz")  # Simple "are you alive?" check
def healthz():
    return {"status": "ok"}  # If this answers, the app is running


@router.get("/e2e")  # "End to end" check of all 3 data services
def end_to_end(request: Request):
    now = datetime.now(timezone.utc).isoformat()  # Current time as text
    result = {"revision": os.environ.get("K_REVISION", "local"), "time": now}  # K_REVISION = app version (set by Cloud Run)

    # ---- 1. Cloud SQL: add a row, then count the rows ----
    try:
        with get_db().connection() as conn:  # Borrow a database connection
            row_id = conn.execute(  # Add a row and get its id back
                "INSERT INTO visits (client_ip, revision) VALUES (%s, %s) RETURNING id",
                (visitor_ip(request), result["revision"]),
            ).fetchone()[0]
            total = conn.execute("SELECT count(*) FROM visits").fetchone()[0]  # How many rows now
        result["cloud_sql"] = {"ok": True, "inserted_id": row_id, "total_rows": total}  # It worked
    except Exception as e:  # It failed
        result["cloud_sql"] = {"ok": False, "error": repr(e)}  # Say why

    # ---- 2. Redis: add 1 to a counter ----
    try:
        result["redis"] = {"ok": True, "counter": get_redis().incr("visits:counter")}  # INCR = add 1, give back the new number
    except Exception as e:  # It failed
        result["redis"] = {"ok": False, "error": repr(e)}

    # ---- 3. Cloud Storage: write a small file, then read it back ----
    try:
        path = f"visits/{now}-{uuid.uuid4().hex[:8]}.json"  # A unique file name
        get_bucket().blob(path).upload_from_string(json.dumps({"time": now}), content_type="application/json")  # Write it
        read_back = json.loads(get_bucket().blob(path).download_as_text())  # Read it back
        result["gcs"] = {"ok": True, "object": f"gs://{get_bucket().name}/{path}", "read_back": read_back}  # It worked
    except Exception as e:  # It failed
        result["gcs"] = {"ok": False, "error": repr(e)}

    result["ok"] = all(result[part]["ok"] for part in ("cloud_sql", "redis", "gcs"))  # True only if all 3 worked
    return JSONResponse(result, status_code=200 if result["ok"] else 500)  # 200 = all good, 500 = something failed
