"""Guestbook website: a teaching page that shows what each GCP service does.

  Cloud SQL      -> stores every note (table: notes)
  Redis          -> caches the note list for 60 s (key: notes:list) and counts page views (key: site:views)
  Cloud Storage  -> stores optional attachments (objects: uploads/...)
"""
import html
import json
import os
import re
import uuid
from datetime import timezone
from urllib.parse import urlencode

from fastapi import APIRouter, File, Form, Request, UploadFile
from fastapi.responses import HTMLResponse, RedirectResponse, Response

from services import bucket, db_pool, redis_client, revision

router = APIRouter()

CACHE_KEY = "notes:list"
CACHE_TTL = 60
VIEWS_KEY = "site:views"
MAX_FILE_BYTES = 5 * 1024 * 1024
INLINE_TYPES = {"image/png", "image/jpeg", "image/gif", "image/webp"}


def esc(value) -> str:
    return html.escape(str(value), quote=True)


def back_home(**params) -> RedirectResponse:
    query = urlencode({k: v for k, v in params.items() if v not in (None, "")})
    return RedirectResponse("/" + (f"?{query}" if query else ""), status_code=303)


def load_notes():
    """Cache-aside: try Redis first, fall back to Cloud SQL and fill the cache."""
    try:
        cached = redis_client().get(CACHE_KEY)
    except Exception:  # noqa: BLE001
        cached = None
    if cached:
        return json.loads(cached), "redis"

    with db_pool().connection() as conn:
        rows = conn.execute(
            "SELECT id, author, message, file_name, created_at FROM notes ORDER BY id DESC LIMIT 50"
        ).fetchall()
    notes = [
        {
            "id": r[0],
            "author": r[1],
            "message": r[2],
            "file_name": r[3],
            "created_at": r[4].astimezone(timezone.utc).strftime("%d %b %Y, %H:%M UTC"),
        }
        for r in rows
    ]
    try:
        redis_client().set(CACHE_KEY, json.dumps(notes), ex=CACHE_TTL)
    except Exception:  # noqa: BLE001
        pass
    return notes, "sql"


# ---------------------------------------------------------------- pages


@router.get("/", response_class=HTMLResponse)
def home(request: Request, done: str = "", id: str = "", obj: str = "", err: str = ""):
    xff = [p.strip() for p in request.headers.get("x-forwarded-for", "").split(",") if p.strip()]
    client_ip = xff[0] if xff else (request.client.host if request.client else "?")
    lb_ip = xff[-1] if len(xff) > 1 else "?"
    host = request.headers.get("host", "?")

    try:
        views = redis_client().incr(VIEWS_KEY)
    except Exception:  # noqa: BLE001
        views = "error"

    notes, source, load_error = [], None, ""
    try:
        notes, source = load_notes()
    except Exception as ex:  # noqa: BLE001
        load_error = repr(ex)

    ttl = None
    if source == "redis":
        try:
            ttl = redis_client().ttl(CACHE_KEY)
        except Exception:  # noqa: BLE001
            pass

    flow = f"""
    <div class="flow">
      <div class="hop" style="--c:#98a1ad"><b>Your browser</b><span>{esc(client_ip)}</span></div>
      <div class="arrow">→</div>
      <div class="hop" style="--c:#98a1ad"><b>DNS</b><span>{esc(host)}</span></div>
      <div class="arrow">→</div>
      <div class="hop" style="--c:#e8a317"><b>Load balancer</b><span>{esc(lb_ip)}</span></div>
      <div class="arrow">→</div>
      <div class="hop" style="--c:var(--run)"><b>Cloud Run</b><span>{esc(revision())}</span></div>
      <div class="arrow">→</div>
      <div class="backends">
        <div class="hop" style="--c:var(--sql)"><b>Cloud SQL</b><span>{esc(os.environ.get("DB_HOST", "?"))} · notes table</span></div>
        <div class="hop" style="--c:var(--redis)"><b>Redis</b><span>{esc(os.environ.get("REDIS_HOST", "?"))} · {esc(views)} page views</span></div>
        <div class="hop" style="--c:var(--gcs)"><b>Cloud Storage</b><span>gs://{esc(os.environ.get("GCS_BUCKET", "?"))}</span></div>
      </div>
    </div>"""

    happened = ""
    if err:
        happened = f'<div class="card err"><b>Something went wrong</b><p>{esc(err)}</p></div>'
    elif done == "added":
        steps = [
            f'<li><span class="tag sql">Cloud SQL</span> <code>INSERT INTO notes (author, message, …) RETURNING id</code> → new row <b>id {esc(id)}</b></li>'
        ]
        if obj:
            steps.append(
                f'<li><span class="tag gcs">Cloud Storage</span> uploaded your file to <code>gs://{esc(os.environ.get("GCS_BUCKET", ""))}/{esc(obj)}</code>. Its path is saved in the SQL row.</li>'
            )
        steps.append(
            f'<li><span class="tag redis">Redis</span> <code>DEL {CACHE_KEY}</code>: cleared the cached list so nobody sees stale data</li>'
        )
        steps.append(
            '<li><span class="tag run">Cloud Run</span> redirected your browser back to <code>/</code>. That page load found the cache empty, read the list from '
            f'Cloud SQL and saved it in Redis for {CACHE_TTL} s. <b>Refresh the page</b> and the list will come from Redis instead.</li>'
        )
        happened = f'<div class="card happened"><b>What just happened</b><ol>{"".join(steps)}</ol></div>'
    elif done == "deleted":
        steps = [f'<li><span class="tag sql">Cloud SQL</span> <code>DELETE FROM notes WHERE id = {esc(id)}</code></li>']
        if obj:
            steps.append(f'<li><span class="tag gcs">Cloud Storage</span> deleted <code>{esc(obj)}</code></li>')
        steps.append(f'<li><span class="tag redis">Redis</span> <code>DEL {CACHE_KEY}</code>: cache cleared</li>')
        happened = f'<div class="card happened"><b>What just happened</b><ol>{"".join(steps)}</ol></div>'

    if load_error:
        source_tag = f'<p class="meta">Could not load notes: {esc(load_error)}</p>'
    elif source == "redis":
        source_tag = (
            f'<span class="tag redis">from Redis cache</span> '
            f'<span class="meta">key <code>{CACHE_KEY}</code>, expires in {esc(ttl)} s. Then the next load reads Cloud SQL again.</span>'
        )
    else:
        source_tag = (
            '<span class="tag sql">from Cloud SQL</span> '
            f'<span class="meta">cache was empty, so this list was read with <code>SELECT … FROM notes</code> and saved to Redis for {CACHE_TTL} s</span>'
        )

    if notes:
        items = []
        for n in notes:
            attach = ""
            if n["file_name"]:
                attach = f'<div class="meta">📎 <a href="/files/{n["id"]}">{esc(n["file_name"])}</a> <span class="tag gcs small">Cloud Storage</span></div>'
            items.append(
                f"""<div class="note">
                  <div class="meta"><b>{esc(n["author"])}</b> · {esc(n["created_at"])} · row id {n["id"]}</div>
                  <div class="msg">{esc(n["message"])}</div>
                  {attach}
                  <form method="post" action="/notes/{n["id"]}/delete"><button class="del" type="submit">delete</button></form>
                </div>"""
            )
        notes_html = "".join(items)
    else:
        notes_html = '<p class="meta">No notes yet. Write the first one.</p>'

    body = f"""
    <main>
      <h1>GCP Guestbook</h1>
      <p class="sub">Every request travels the path below. The boxes show live values from this request.</p>
      {flow}
      {happened}
      <div class="grid">
        <div class="card">
          <b>Write a note</b>
          <form method="post" action="/notes" enctype="multipart/form-data">
            <label for="author">Your name</label>
            <input type="text" id="author" name="author" maxlength="60" placeholder="Om">
            <label for="message">Message <span class="meta">(saved in Cloud SQL)</span></label>
            <textarea id="message" name="message" maxlength="500" required placeholder="Hello from Cloud Run!"></textarea>
            <label for="file">Attachment, optional <span class="meta">(saved in Cloud Storage, max 5 MB)</span></label>
            <input type="file" id="file" name="file">
            <button type="submit">Post note</button>
          </form>
        </div>
        <div class="card">
          <div class="notes-head"><b>Notes</b> {source_tag}</div>
          {notes_html}
        </div>
      </div>

      <h2>What each service does here</h2>
      <div class="explain">
        <div class="card" style="border-top:3px solid var(--sql)"><b>Cloud SQL (Postgres) ≈ RDS</b>
          <p>The source of truth. Each note is one row in the <code>notes</code> table. It has no public IP, so only Cloud Run can reach it, through the VPC.</p></div>
        <div class="card" style="border-top:3px solid var(--redis)"><b>Memorystore Redis ≈ ElastiCache</b>
          <p>Fast, in-memory, temporary. It keeps a copy of the note list for {CACHE_TTL} s so most page loads skip the database, and it counts page views with <code>INCR</code>.</p></div>
        <div class="card" style="border-top:3px solid var(--gcs)"><b>Cloud Storage ≈ S3</b>
          <p>Holds files. The bucket is private. Cloud Run reads it as its service account and streams the file to you at <code>/files/&lt;id&gt;</code>.</p></div>
      </div>
      <div class="card"><b>Try this</b>
        <ol>
          <li>Post a note. The list shows <span class="tag sql">from Cloud SQL</span>.</li>
          <li>Refresh. Now it shows <span class="tag redis">from Redis cache</span>, and the database wasn't touched.</li>
          <li>Wait {CACHE_TTL} s and refresh. The cache has expired, so it reads Cloud SQL again.</li>
          <li>Attach an image and click it. Cloud Run fetches it from the private bucket.</li>
        </ol>
        <p class="meta">JSON endpoints: <a href="/api">/api</a> · <a href="/e2e">/e2e</a> · <a href="/visits">/visits</a> · <a href="/healthz">/healthz</a></p>
      </div>
    </main>"""
    return HTMLResponse(PAGE.replace("{{BODY}}", body))


# ---------------------------------------------------------------- actions


@router.post("/notes")
def add_note(author: str = Form(""), message: str = Form(""), file: UploadFile | None = File(None)):
    author = author.strip()[:60] or "anonymous"
    message = message.strip()[:500]
    if not message:
        return back_home(err="Message can't be empty.")

    file_name, obj = None, None
    if file is not None and file.filename:
        data = file.file.read(MAX_FILE_BYTES + 1)
        if len(data) > MAX_FILE_BYTES:
            return back_home(err="File is larger than 5 MB.")
        file_name = file.filename[-120:]
        safe = re.sub(r"[^A-Za-z0-9._-]", "_", file_name)[-80:]
        obj = f"uploads/{uuid.uuid4().hex[:12]}-{safe}"
        try:
            bucket().blob(obj).upload_from_string(data, content_type=file.content_type or "application/octet-stream")
        except Exception as ex:  # noqa: BLE001
            return back_home(err=f"Cloud Storage upload failed: {ex!r}")

    try:
        with db_pool().connection() as conn:
            new_id = conn.execute(
                "INSERT INTO notes (author, message, file_name, file_object) VALUES (%s, %s, %s, %s) RETURNING id",
                (author, message, file_name, obj),
            ).fetchone()[0]
    except Exception as ex:  # noqa: BLE001
        return back_home(err=f"Cloud SQL insert failed: {ex!r}")

    try:
        redis_client().delete(CACHE_KEY)
    except Exception:  # noqa: BLE001
        pass
    return back_home(done="added", id=new_id, obj=obj)


@router.post("/notes/{note_id}/delete")
def delete_note(note_id: int):
    try:
        with db_pool().connection() as conn:
            row = conn.execute("DELETE FROM notes WHERE id = %s RETURNING file_object", (note_id,)).fetchone()
    except Exception as ex:  # noqa: BLE001
        return back_home(err=f"Cloud SQL delete failed: {ex!r}")
    if row is None:
        return back_home(err=f"Note {note_id} not found.")

    obj = row[0]
    if obj:
        try:
            bucket().blob(obj).delete()
        except Exception:  # noqa: BLE001
            pass
    try:
        redis_client().delete(CACHE_KEY)
    except Exception:  # noqa: BLE001
        pass
    return back_home(done="deleted", id=note_id, obj=obj)


@router.get("/files/{note_id}")
def download(note_id: int):
    with db_pool().connection() as conn:
        row = conn.execute("SELECT file_name, file_object FROM notes WHERE id = %s", (note_id,)).fetchone()
    if not row or not row[1]:
        return Response("Not found", status_code=404)
    blob = bucket().get_blob(row[1])
    if blob is None:
        return Response("File missing in bucket", status_code=404)

    data = blob.download_as_bytes()
    ctype = blob.content_type or "application/octet-stream"
    safe_name = re.sub(r"[^A-Za-z0-9._-]", "_", row[0] or "file")
    headers = {"X-Content-Type-Options": "nosniff", "Cache-Control": "private, max-age=60"}
    if ctype in INLINE_TYPES:
        headers["Content-Disposition"] = f'inline; filename="{safe_name}"'
    else:
        # Anything that isn't a plain image is downloaded, never rendered (prevents HTML/JS uploads running on our domain).
        ctype = "application/octet-stream"
        headers["Content-Disposition"] = f'attachment; filename="{safe_name}"'
    return Response(data, media_type=ctype, headers=headers)


PAGE = """<!DOCTYPE html>
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>GCP Guestbook</title>
<style>
:root{--bg:#f6f7f9;--card:#fff;--ink:#1d2330;--muted:#5d6675;--line:#e3e6ea;
      --sql:#2f6fde;--redis:#d6453d;--gcs:#1e8e5a;--run:#7a4fd1}
*{box-sizing:border-box}
body{margin:0;font:15px/1.55 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif;background:var(--bg);color:var(--ink)}
main{max-width:1000px;margin:0 auto;padding:32px 20px 64px}
h1{font-size:26px;margin:0 0 4px}
h2{font-size:18px;margin:32px 0 12px}
a{color:var(--sql)}
.sub{color:var(--muted);margin:0 0 20px}
.flow{display:flex;gap:6px;align-items:center;overflow-x:auto;padding-bottom:6px;margin-bottom:20px}
.hop{flex:1 0 120px;background:var(--card);border:1px solid var(--line);border-top:3px solid var(--c);border-radius:8px;padding:8px 10px}
.hop b{display:block;font-size:13px}
.hop span{display:block;font-size:12px;color:var(--muted);word-break:break-all}
.arrow{color:#98a1ad;font-size:18px}
.backends{display:flex;flex-direction:column;gap:6px;flex:1.4 0 190px}
.card{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:18px 20px;margin-bottom:20px}
.card p{margin:8px 0 0}
.grid{display:grid;grid-template-columns:1fr 1.4fr;gap:20px}
.explain{display:grid;grid-template-columns:repeat(3,1fr);gap:20px}
@media(max-width:780px){.grid,.explain{grid-template-columns:1fr}}
label{display:block;font-size:13px;font-weight:600;margin:14px 0 4px}
input[type=text],textarea{width:100%;padding:9px 10px;border:1px solid var(--line);border-radius:6px;font:inherit;background:#fff}
textarea{min-height:96px;resize:vertical}
button{background:var(--ink);color:#fff;border:0;border-radius:6px;padding:9px 16px;font:inherit;font-weight:600;cursor:pointer;margin-top:16px}
.notes-head{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin-bottom:6px}
.note{border-top:1px solid var(--line);padding:12px 0 6px}
.msg{margin:4px 0;white-space:pre-wrap;word-break:break-word}
.meta{font-size:12.5px;color:var(--muted)}
.del{background:none;color:var(--muted);padding:0;margin:4px 0 0;font-size:12px;font-weight:400;text-decoration:underline}
.tag{display:inline-block;font-size:11.5px;font-weight:600;padding:1px 8px;border-radius:999px;color:#fff;white-space:nowrap}
.tag.sql{background:var(--sql)}.tag.redis{background:var(--redis)}.tag.gcs{background:var(--gcs)}.tag.run{background:var(--run)}
.tag.small{font-size:10.5px;padding:0 6px}
.happened{border-left:4px solid var(--run)}
.err{border-left:4px solid var(--redis)}
ol{margin:8px 0 0;padding-left:20px} li{margin:6px 0}
code{font:12.5px ui-monospace,SFMono-Regular,Menlo,monospace;background:#f0f2f5;padding:1px 5px;border-radius:4px}
</style></head>
<body>{{BODY}}</body></html>"""
