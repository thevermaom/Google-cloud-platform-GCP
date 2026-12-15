"""
Masala Corner: the restaurant website. This file starts the app and connects all the pieces.

    main.py           <- you are here: creates the app
    connections.py    Cloud SQL, Redis and Cloud Storage connections + database tables
    starter_menu.py   the dishes added on first start
    menu.py           GET  /api/menu
    orders.py         POST /api/orders, GET /api/orders/{code}, GET /receipts/{code}
    kitchen.py        staff-only endpoints (PIN)
    health.py         GET  /healthz, GET /e2e
    helpers.py        small shared helpers
    static/           the web page: index.html, style.css, app.js

Run by Cloud Run with: uvicorn main:app   (see Dockerfile)
"""
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

import health
import kitchen
import menu
import orders

STATIC = Path(__file__).parent / "static"

app = FastAPI(title="Masala Corner", docs_url=None, redoc_url=None, openapi_url=None)

# The API
app.include_router(menu.router)
app.include_router(orders.router)
app.include_router(kitchen.router)
app.include_router(health.router)

# The web page and its CSS / JS files
app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.get("/", include_in_schema=False)
def home():
    return FileResponse(STATIC / "index.html")


@app.middleware("http")
async def always_fresh(request, call_next):
    """Browsers check for a new version of the page, CSS and JS on every visit, so a deploy shows up at once."""
    response = await call_next(request)
    if request.url.path == "/" or request.url.path.startswith("/static/"):
        response.headers["Cache-Control"] = "no-cache"
    return response
