"""Tiny in-memory abuse guard for a public demo. It resets when the server restarts.
Per-IP limit is approximate (the IP comes from a proxy header); the GLOBAL daily cap is the real safeguard."""
import os
import threading
import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request

PER_IP_PER_HOUR = int(os.getenv("RATE_PER_IP_PER_HOUR", "30"))
GLOBAL_PER_DAY = int(os.getenv("RATE_GLOBAL_PER_DAY", "300"))

_lock = threading.Lock()
_ip_hits: dict[str, deque] = defaultdict(deque)
_day_start = time.time()
_day_count = 0


def client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for", "")
    return forwarded.split(",")[0].strip() or (request.client.host if request.client else "unknown")


def check_quota(request: Request) -> None:
    global _day_start, _day_count
    now = time.time()
    with _lock:
        if now - _day_start > 86400:
            _day_start, _day_count = now, 0
        if _day_count >= GLOBAL_PER_DAY:
            raise HTTPException(status_code=429, detail="The demo has reached its daily limit. Please try again tomorrow.")
        hits = _ip_hits[client_ip(request)]
        while hits and now - hits[0] > 3600:
            hits.popleft()
        if len(hits) >= PER_IP_PER_HOUR:
            raise HTTPException(status_code=429, detail="You're sending messages too quickly. Please wait a while and try again.")
        hits.append(now)
        _day_count += 1
        if len(_ip_hits) > 5000:  # keep memory bounded
            for ip in [k for k, v in _ip_hits.items() if not v]:
                del _ip_hits[ip]