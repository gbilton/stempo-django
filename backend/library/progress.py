"""Per-song pipeline progress, mirrored in the cache (Redis in prod).

The original app pushed progress over a Redis pub/sub websocket; here the
frontend polls GET /api/progress/ instead, which reads these keys.
"""

from django.core.cache import cache

TTL_SECONDS = 60 * 60
_INDEX_KEY = "progress:index"


def _key(song_id: int) -> str:
    return f"progress:{song_id}"


def set_progress(song_id: int, stage: str, percent: int | None = None, detail: str = ""):
    cache.set(
        _key(song_id),
        {"song_id": song_id, "stage": stage, "percent": percent, "detail": detail},
        TTL_SECONDS,
    )
    index = cache.get(_INDEX_KEY) or set()
    index.add(song_id)
    cache.set(_INDEX_KEY, index, TTL_SECONDS)


def clear_progress(song_id: int):
    cache.delete(_key(song_id))
    index = cache.get(_INDEX_KEY) or set()
    index.discard(song_id)
    cache.set(_INDEX_KEY, index, TTL_SECONDS)


def get_progress(song_id: int) -> dict | None:
    return cache.get(_key(song_id))


def all_progress() -> list[dict]:
    index = cache.get(_INDEX_KEY) or set()
    entries = [cache.get(_key(sid)) for sid in sorted(index)]
    return [e for e in entries if e]
