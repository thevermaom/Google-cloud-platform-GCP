"""Small helpers shared by the other files."""
import time

from fastapi import Request
from fastapi.responses import JSONResponse

from connections import get_redis


def reply(status: int = 200, **data) -> JSONResponse:
    """Send JSON back to the browser (never cached)."""
    return JSONResponse(data, status_code=status, headers={"Cache-Control": "no-store"})


def error(status: int, message: str) -> JSONResponse:
    """Send an error message the website can show to the user."""
    return reply(status, error=message)


def visitor_ip(request: Request) -> str:
    """The visitor's IP. The load balancer adds '<visitor-ip>, <load-balancer-ip>' to X-Forwarded-For."""
    ips = [ip.strip() for ip in request.headers.get("x-forwarded-for", "").split(",") if ip.strip()]
    if len(ips) >= 2:
        return ips[-2]
    if ips:
        return ips[0]
    return request.client.host if request.client else ""


def too_many(request: Request, action: str, per_minute: int) -> bool:
    """Spam protection: True if this visitor did `action` more than `per_minute` times this minute.
    Uses a Redis counter that expires by itself."""
    key = f"ratelimit:{action}:{visitor_ip(request)}:{int(time.time() // 60)}"
    try:
        count = get_redis().incr(key)
        get_redis().expire(key, 90)
        return count > per_minute
    except Exception:  # if Redis is down, don't block customers
        return False
