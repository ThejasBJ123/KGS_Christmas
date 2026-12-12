"""Sliding-window rate limiter backed by Django cache."""
import time
from django.core.cache import cache


def get_client_ip(request) -> str:
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR", "local")


def check_rate_limit(key: str, limit: int, window_seconds: int) -> dict:
    now = time.time()
    cutoff = now - window_seconds
    timestamps = [t for t in cache.get(key, []) if t > cutoff]

    if len(timestamps) >= limit:
        retry_after = max(1, int(timestamps[0] + window_seconds - now))
        cache.set(key, timestamps, timeout=window_seconds)
        return {"allowed": False, "retry_after_seconds": retry_after}

    timestamps.append(now)
    cache.set(key, timestamps, timeout=window_seconds)
    return {"allowed": True, "retry_after_seconds": 0}
