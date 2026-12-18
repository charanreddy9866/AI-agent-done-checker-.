import threading
import time
from collections import OrderedDict, deque

from fastapi import HTTPException

_MAX_KEYS = 20_000


class RateLimiter:
    """Sliding-window limiter in memory. Each server process counts on its own."""

    def __init__(self) -> None:
        self._hits: OrderedDict[str, deque[float]] = OrderedDict()
        self._lock = threading.Lock()

    def hit(self, key: str, limit: int, window_seconds: float) -> None:
        now = time.monotonic()
        with self._lock:
            hits = self._hits.setdefault(key, deque())
            self._hits.move_to_end(key)
            while hits and hits[0] <= now - window_seconds:
                hits.popleft()
            if len(hits) >= limit:
                wait = int(hits[0] + window_seconds - now) + 1
                raise HTTPException(429, "Too many requests. Try again later.", {"Retry-After": str(wait)})
            hits.append(now)
            while len(self._hits) > _MAX_KEYS:
                self._hits.popitem(last=False)

    def clear(self) -> None:
        with self._lock:
            self._hits.clear()


limiter = RateLimiter()
