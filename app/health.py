"""
Health checks (not part of the website).

    GET /healthz  ->  "the app is running"
    GET /e2e      ->  writes to and reads from Cloud SQL, Redis and Cloud Storage.
                      GitHub Actions calls it after every deploy (see .github/workflows/deploy.yml).
"""
import json
import os
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from connections import get_bucket, get_db, get_redis
from helpers import visitor_ip

router = APIRouter()


@router.get("/healthz")
def healthz():
    return {"status": "ok"}


@router.get("/e2e")
def end_to_end(request: Request):
    now = datetime.now(timezone.utc).isoformat()
    result = {"revision": os.environ.get("K_REVISION", "local"), "time": now}

    # 1. Cloud SQL: add a row, count the rows
    try:
        with get_db().connection() as conn:
            row_id = conn.execute(
                "INSERT INTO visits (client_ip, revision) VALUES (%s, %s) RETURNING id",
                (visitor_ip(request), result["revision"]),
            ).fetchone()[0]
            total = conn.execute("SELECT count(*) FROM visits").fetchone()[0]
        result["cloud_sql"] = {"ok": True, "inserted_id": row_id, "total_rows": total}
    except Exception as e:
        result["cloud_sql"] = {"ok": False, "error": repr(e)}

    # 2. Redis: add 1 to a counter
    try:
        result["redis"] = {"ok": True, "counter": get_redis().incr("visits:counter")}
    except Exception as e:
        result["redis"] = {"ok": False, "error": repr(e)}

    # 3. Cloud Storage: write a small file and read it back
    try:
        path = f"visits/{now}-{uuid.uuid4().hex[:8]}.json"
        get_bucket().blob(path).upload_from_string(json.dumps({"time": now}), content_type="application/json")
        read_back = json.loads(get_bucket().blob(path).download_as_text())
        result["gcs"] = {"ok": True, "object": f"gs://{get_bucket().name}/{path}", "read_back": read_back}
    except Exception as e:
        result["gcs"] = {"ok": False, "error": repr(e)}

    result["ok"] = all(result[part]["ok"] for part in ("cloud_sql", "redis", "gcs"))
    return JSONResponse(result, status_code=200 if result["ok"] else 500)
