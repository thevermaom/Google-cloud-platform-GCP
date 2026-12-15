"""helpers.py: small helpers shared by the other files."""
import time  # Current time (for the per-minute spam counter)

from fastapi import Request  # Information about the visitor's request
from fastapi.responses import JSONResponse  # Sends JSON back to the browser

from connections import get_redis  # Redis connection


def reply(status: int = 200, **data) -> JSONResponse:
    """Send JSON back to the browser. 200 = OK."""
    return JSONResponse(data, status_code=status, headers={"Cache-Control": "no-store"})  # no-store = browser must not keep a copy


def error(status: int, message: str) -> JSONResponse:
    """Send an error message the website can show to the user, e.g. 400 = bad input."""
    return reply(status, error=message)  # Looks like: {"error": "Please enter your name."}


def visitor_ip(request: Request) -> str:
    """The visitor's IP address.
    The load balancer adds '<visitor-ip>, <load-balancer-ip>' to the X-Forwarded-For header."""
    ips = [ip.strip() for ip in request.headers.get("x-forwarded-for", "").split(",") if ip.strip()]  # Split the header into a list of IPs
    if len(ips) >= 2:  # Normal case behind the load balancer...
        return ips[-2]  # ...the visitor is the second-to-last one
    if ips:  # Only one IP in the header
        return ips[0]  # Use it
    return request.client.host if request.client else ""  # No header (e.g. local testing): use the direct connection


def too_many(request: Request, action: str, per_minute: int) -> bool:
    """Spam protection: True if this visitor did `action` more than `per_minute` times this minute.
    Uses a Redis counter that deletes itself after 90 seconds."""
    key = f"ratelimit:{action}:{visitor_ip(request)}:{int(time.time() // 60)}"  # e.g. ratelimit:order:1.2.3.4:29955533 (number changes every minute)
    try:
        count = get_redis().incr(key)  # Add 1 to the counter (starts at 0 if new)
        get_redis().expire(key, 90)  # Delete the counter after 90 seconds
        return count > per_minute  # Too many?
    except Exception:  # If Redis is down...
        return False  # ...don't block customers
