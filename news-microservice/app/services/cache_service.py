"""Simple in-memory async cache with TTL suitable for demo / Killercoda.
Not intended for production scale. Thread-safe via asyncio.Lock.
"""
from __future__ import annotations
import asyncio
import time
from typing import Any, Dict, Optional, Tuple
from dataclasses import dataclass
from ..config import settings

@dataclass
class CacheEntry:
    value: Any
    expires_at: float

class InMemoryCache:
    def __init__(self, default_ttl: int = settings.cache_ttl_seconds):
        self._store: Dict[str, CacheEntry] = {}
        self._lock = asyncio.Lock()
        self.default_ttl = default_ttl
        self.hits = 0
        self.misses = 0
        self.sets = 0
        self.evictions = 0

    async def get(self, key: str) -> Any:
        async with self._lock:
            entry = self._store.get(key)
            now = time.time()
            if not entry:
                self.misses += 1
                return None
            if entry.expires_at < now:
                self.evictions += 1
                self._store.pop(key, None)
                self.misses += 1
                return None
            self.hits += 1
            return entry.value

    async def set(self, key: str, value: Any, ttl: Optional[int] = None):
        async with self._lock:
            expire = time.time() + (ttl or self.default_ttl)
            self._store[key] = CacheEntry(value=value, expires_at=expire)
            self.sets += 1

    async def invalidate(self, key: str):
        async with self._lock:
            self._store.pop(key, None)

    async def clear(self):
        async with self._lock:
            self._store.clear()

    def stats(self) -> Dict[str, Any]:
        total = self.hits + self.misses
        hit_rate = (self.hits / total) if total else 0
        return {
            "entries": len(self._store),
            "hits": self.hits,
            "misses": self.misses,
            "hit_rate": round(hit_rate, 3),
            "sets": self.sets,
            "evictions": self.evictions,
            "default_ttl": self.default_ttl,
        }

cache = InMemoryCache()
