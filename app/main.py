"""
main.py: starts the app and connects all the pieces. (Cloud Run runs: uvicorn main:app)

    main.py           <- you are here: creates the app
    connections.py    Cloud SQL, Redis and Cloud Storage connections + the database tables
    starter_menu.py   the dishes added on first start
    menu.py           GET  /api/menu
    orders.py         POST /api/orders, GET /api/orders/{code}, GET /receipts/{code}
    kitchen.py        staff-only pages (need the PIN)
    health.py         GET  /healthz, GET /e2e
    helpers.py        small shared helpers
    static/           the web page: index.html, style.css, app.js
"""
from pathlib import Path  # Pathlib: work with file and folder paths

from fastapi import FastAPI  # FastAPI: the web framework
from fastapi.responses import FileResponse  # Sends a file (our index.html) to the browser
from fastapi.staticfiles import StaticFiles  # Serves a whole folder of files (CSS, JS)

import health  # /healthz and /e2e
import kitchen  # Staff pages
import menu  # The menu
import orders  # Customer orders

STATIC = Path(__file__).parent / "static"  # The static/ folder, next to this file

# Create the app. docs_url etc. = None switches off FastAPI's automatic /docs pages.
app = FastAPI(title="Masala Corner", docs_url=None, redoc_url=None, openapi_url=None)

# Add the URLs from each file to the app
app.include_router(menu.router)  # /api/menu
app.include_router(orders.router)  # /api/orders..., /receipts/...
app.include_router(kitchen.router)  # /api/kitchen/...
app.include_router(health.router)  # /healthz, /e2e

# Files in static/ are served at /static/..., e.g. /static/style.css
app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.get("/", include_in_schema=False)  # When someone opens the home page "/"...
def home():
    return FileResponse(STATIC / "index.html")  # ...send them index.html


@app.middleware("http")  # Runs on every request, before and after the page is made
async def always_fresh(request, call_next):
    """Tell browsers to check for a new version of the page, CSS and JS on every visit,
    so a new deploy shows up immediately."""
    response = await call_next(request)  # Let the app make the normal response first
    if request.url.path == "/" or request.url.path.startswith("/static/"):  # Only for the page and its files
        response.headers["Cache-Control"] = "no-cache"  # "Always ask the server if this changed"
    return response  # Send the response to the browser
