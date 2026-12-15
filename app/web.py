"""Interactive website for non-technical visitors.

The page (static/index.html) calls the JSON API below. Every API response
contains a "trace": the list of real calls this request made to Cloud SQL,
Redis and Cloud Storage, each timed on the server. The page animates that
trace on the architecture diagram and explains it in plain words.

  Cloud SQL      -> guestbook messages and photo records   (table: notes)
  Redis          -> visitor counter, 30 s cache of messages, write rate limit
  Cloud Storage  -> photo files                            (objects: uploads/...)
"""
import json
import re
import time
import urllib.request
import uuid
from contextlib import contextmanager
from datetime import timezone
from pathlib import Path

from fastapi import APIRouter, File, Form, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse, Response
from pydantic import BaseModel

from services import bucket, db_pool, redis_client, revision

router = APIRouter()

STATIC = Path(__file__).parent / "static"
STARTED = time.time()

MSG_CACHE = "guestbook:messages"
CACHE_TTL = 30
VISITORS = "site:visitors"
WRITES_PER_MINUTE = 10
MAX_PHOTO_BYTES = 3 * 1024 * 1024
IMAGE_TYPES = {"image/png", "image/jpeg", "image/gif", "image/webp"}


# ---------------------------------------------------------------- helpers

_meta: dict[str, str] = {}


def metadata(path: str) -> str:
    """Read from the Cloud Run metadata server (which container / region am I?)."""
    if path not in _meta:
        try:
            req = urllib.request.Request(
                f"http://metadata.google.internal/computeMetadata/v1/{path}",
                headers={"Metadata-Flavor": "Google"},
            )
            _meta[path] = urllib.request.urlopen(req, timeout=1).read().decode()
        except Exception:  # noqa: BLE001
            _meta[path] = ""
    return _meta[path]


def served_by() -> dict:
    instance = metadata("instance/id")
    region = metadata("instance/region").rsplit("/", 1)[-1]
    return {
        "revision": revision(),
        "container": instance[-8:] if instance else "local",
        "region": region or "local",
        "uptime_s": int(time.time() - STARTED),
    }


def client_ip(request: Request) -> str:
    # The Google load balancer appends "<client-ip>, <lb-ip>" to X-Forwarded-For.
    xff = [p.strip() for p in request.headers.get("x-forwarded-for", "").split(",") if p.strip()]
    if len(xff) >= 2:
        return xff[-2]
    return xff[0] if xff else (request.client.host if request.client else "")


def edge(request: Request) -> dict:
    xff = [p.strip() for p in request.headers.get("x-forwarded-for", "").split(",") if p.strip()]
    return {
        "host": request.headers.get("host", ""),
        "client_ip": client_ip(request),
        "lb_ip": xff[-1] if len(xff) >= 2 else "",
    }


class Trace:
    """Records every backend call made while handling one request."""

    def __init__(self, request: Request):
        self.request = request
        self.steps: list[dict] = []
        self.t0 = time.perf_counter()

    @contextmanager
    def step(self, node: str, title: str, detail: str = ""):
        rec = {"node": node, "title": title, "detail": detail}
        t = time.perf_counter()
        try:
            yield rec
        except Exception as ex:
            rec["error"] = f"{type(ex).__name__}: {str(ex)[:200]}"
            raise
        finally:
            rec["ms"] = round((time.perf_counter() - t) * 1000, 1)
            self.steps.append(rec)

    def reply(self, status: int = 200, **data) -> JSONResponse:
        body = {
            "ok": status < 400,
            "steps": self.steps,
            "server_ms": round((time.perf_counter() - self.t0) * 1000, 1),
            "served_by": served_by(),
            "edge": edge(self.request),
            **data,
        }
        return JSONResponse(body, status_code=status, headers={"Cache-Control": "no-store"})

    def fail(self, ex: Exception) -> JSONResponse:
        return self.reply(500, error=f"{type(ex).__name__}: {str(ex)[:200]}")


def allowed_to_write(tr: Trace) -> bool:
    """Simple per-visitor rate limit, kept in Redis."""
    ip = client_ip(tr.request)
    key = f"ratelimit:{ip}:{int(time.time() // 60)}"
    with tr.step("redis", "Checked you aren't sending too much", f"INCR {key}") as s:
        r = redis_client()
        n = r.incr(key)
        r.expire(key, 90)
        s["result"] = f"{n} of {WRITES_PER_MINUTE} allowed this minute"
    return n <= WRITES_PER_MINUTE


def iso(ts) -> str:
    return ts.astimezone(timezone.utc).isoformat()


def sniff_image(data: bytes) -> str | None:
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data[:6] in (b"GIF87a", b"GIF89a"):
        return "image/gif"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return None


# ---------------------------------------------------------------- page


@router.get("/", include_in_schema=False)
def home():
    return FileResponse(STATIC / "index.html", headers={"Cache-Control": "no-cache"})


# ---------------------------------------------------------------- API


@router.get("/api/hello")
def hello(request: Request):
    tr = Trace(request)
    try:
        with tr.step("redis", "Counted you as a visitor", f"INCR {VISITORS}") as s:
            visitors = redis_client().incr(VISITORS)
            s["result"] = f"You are visitor number {visitors}"
        with tr.step(
            "sql",
            "Counted what's in the guestbook",
            "SELECT count(*) … FROM notes",
        ) as s:
            with db_pool().connection() as conn:
                messages, photos = conn.execute(
                    "SELECT count(*) FILTER (WHERE file_object IS NULL), count(*) FILTER (WHERE file_object IS NOT NULL) FROM notes"
                ).fetchone()
            s["result"] = f"{messages} messages and {photos} photos"
    except Exception as ex:  # noqa: BLE001
        return tr.fail(ex)
    return tr.reply(stats={"visitors": visitors, "messages": messages, "photos": photos})


@router.get("/api/messages")
def read_messages(request: Request):
    tr = Trace(request)
    try:
        r = redis_client()
        with tr.step("redis", "Looked in fast memory first", f"GET {MSG_CACHE}") as s:
            cached = r.get(MSG_CACHE)
            s["result"] = "Found a saved copy, no need to ask the database" if cached else "Nothing saved yet (or it expired)"
        if cached:
            messages, source = json.loads(cached), "redis"
        else:
            with tr.step(
                "sql",
                "Read the messages from the database",
                "SELECT … FROM notes WHERE file_object IS NULL ORDER BY id DESC LIMIT 30",
            ) as s:
                with db_pool().connection() as conn:
                    rows = conn.execute(
                        "SELECT id, author, message, created_at FROM notes "
                        "WHERE file_object IS NULL ORDER BY id DESC LIMIT 30"
                    ).fetchall()
                messages = [{"id": a, "name": b, "text": c, "at": iso(d)} for a, b, c, d in rows]
                s["result"] = f"Got {len(messages)} messages"
            with tr.step("redis", "Saved a copy in fast memory", f"SET {MSG_CACHE} EX {CACHE_TTL}") as s:
                r.set(MSG_CACHE, json.dumps(messages), ex=CACHE_TTL)
                s["result"] = f"The next {CACHE_TTL} seconds of visitors get it instantly"
            source = "sql"
    except Exception as ex:  # noqa: BLE001
        return tr.fail(ex)
    return tr.reply(messages=messages, source=source)


class NewMessage(BaseModel):
    name: str = ""
    text: str = ""


@router.post("/api/messages")
def write_message(request: Request, body: NewMessage):
    tr = Trace(request)
    name = body.name.strip()[:40] or "Anonymous"
    text = body.text.strip()[:280]
    if not text:
        return tr.reply(400, error="Please write a message first.")
    try:
        if not allowed_to_write(tr):
            return tr.reply(429, error="Slow down a little: try again in a minute.")
        with tr.step(
            "sql",
            "Saved your message permanently",
            "INSERT INTO notes (author, message) VALUES (…) RETURNING id",
        ) as s:
            with db_pool().connection() as conn:
                new_id, created = conn.execute(
                    "INSERT INTO notes (author, message) VALUES (%s, %s) RETURNING id, created_at",
                    (name, text),
                ).fetchone()
            s["result"] = f"Stored as entry #{new_id}"
        with tr.step("redis", "Threw away the old saved copy", f"DEL {MSG_CACHE}") as s:
            redis_client().delete(MSG_CACHE)
            s["result"] = "So the next reader sees your message, not an old list"
    except Exception as ex:  # noqa: BLE001
        return tr.fail(ex)
    return tr.reply(message={"id": new_id, "name": name, "text": text, "at": iso(created)})


@router.get("/api/photos")
def list_photos(request: Request):
    tr = Trace(request)
    try:
        with tr.step(
            "sql",
            "Looked up the photo list",
            "SELECT … FROM notes WHERE file_object IS NOT NULL ORDER BY id DESC LIMIT 12",
        ) as s:
            with db_pool().connection() as conn:
                rows = conn.execute(
                    "SELECT id, author, message, created_at FROM notes "
                    "WHERE file_object IS NOT NULL ORDER BY id DESC LIMIT 12"
                ).fetchall()
            s["result"] = f"{len(rows)} photos"
    except Exception as ex:  # noqa: BLE001
        return tr.fail(ex)
    photos = [{"id": a, "name": b, "caption": c, "at": iso(d), "url": f"/files/{a}"} for a, b, c, d in rows]
    return tr.reply(photos=photos)


@router.post("/api/photos")
def upload_photo(
    request: Request,
    file: UploadFile = File(...),
    name: str = Form(""),
    caption: str = Form(""),
):
    tr = Trace(request)
    name = name.strip()[:40] or "Anonymous"
    caption = caption.strip()[:140] or "(no caption)"
    data = file.file.read(MAX_PHOTO_BYTES + 1)
    if len(data) > MAX_PHOTO_BYTES:
        return tr.reply(400, error="That photo is bigger than 3 MB. Please pick a smaller one.")
    ctype = sniff_image(data)
    if ctype is None:
        return tr.reply(400, error="Only PNG, JPEG, GIF or WebP pictures, please.")
    try:
        if not allowed_to_write(tr):
            return tr.reply(429, error="Slow down a little: try again in a minute.")
        ext = ctype.split("/")[1].replace("jpeg", "jpg")
        obj = f"uploads/{uuid.uuid4().hex[:12]}.{ext}"
        with tr.step(
            "gcs",
            "Stored your photo in file storage",
            f"upload gs://{bucket().name}/{obj}",
        ) as s:
            bucket().blob(obj).upload_from_string(data, content_type=ctype)
            s["result"] = f"{len(data) / 1024:.0f} KB saved"
        with tr.step(
            "sql",
            "Recorded the photo in the database",
            "INSERT INTO notes (author, message, file_object) VALUES (…)",
        ) as s:
            with db_pool().connection() as conn:
                new_id, created = conn.execute(
                    "INSERT INTO notes (author, message, file_name, file_object) VALUES (%s, %s, %s, %s) "
                    "RETURNING id, created_at",
                    (name, caption, f"photo.{ext}", obj),
                ).fetchone()
            s["result"] = f"Entry #{new_id} points to the file"
    except Exception as ex:  # noqa: BLE001
        return tr.fail(ex)
    photo = {"id": new_id, "name": name, "caption": caption, "at": iso(created), "url": f"/files/{new_id}"}
    return tr.reply(photo=photo)


@router.get("/api/whoami")
def whoami(request: Request):
    return Trace(request).reply()


@router.get("/files/{note_id}")
def download(note_id: int):
    """Photos live in a private bucket; the app server fetches them for you."""
    with db_pool().connection() as conn:
        row = conn.execute("SELECT file_object FROM notes WHERE id = %s", (note_id,)).fetchone()
    if not row or not row[0]:
        return Response("Not found", status_code=404)
    blob = bucket().get_blob(row[0])
    if blob is None:
        return Response("File missing", status_code=404)
    data = blob.download_as_bytes()
    ctype = blob.content_type if blob.content_type in IMAGE_TYPES else "application/octet-stream"
    disposition = "inline" if ctype in IMAGE_TYPES else "attachment"
    return Response(
        data,
        media_type=ctype,
        headers={
            "Content-Disposition": disposition,
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "public, max-age=3600",
        },
    )
