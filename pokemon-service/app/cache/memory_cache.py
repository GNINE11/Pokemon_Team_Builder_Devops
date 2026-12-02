from collections import OrderedDict
from time import monotonic


class MemoryCache[Value]:
    def __init__(self, ttl_seconds: int = 21_600, max_entries: int = 500) -> None:
        if ttl_seconds <= 0 or max_entries <= 0:
            raise ValueError("Cache TTL and capacity must be positive")

        self._ttl_seconds = ttl_seconds
        self._max_entries = max_entries
        self._entries: OrderedDict[str, tuple[float, Value]] = OrderedDict()

    def get(self, key: str) -> Value | None:
        entry = self._entries.get(key)
        if entry is None:
            return None

        expires_at, value = entry
        if expires_at <= monotonic():
            del self._entries[key]
            return None

        self._entries.move_to_end(key)
        return value

    def set(self, key: str, value: Value) -> None:
        now = monotonic()
        self._entries[key] = (now + self._ttl_seconds, value)
        self._entries.move_to_end(key)
        if len(self._entries) > self._max_entries:
            expired = [
                cached_key
                for cached_key, (expires_at, _) in self._entries.items()
                if expires_at <= now
            ]
            for cached_key in expired:
                del self._entries[cached_key]
            if len(self._entries) > self._max_entries:
                self._entries.popitem(last=False)
