from __future__ import annotations

from dataclasses import dataclass
from threading import Lock


@dataclass(frozen=True)
class Brief:
    id: int
    title: str
    body: str


@dataclass(frozen=True)
class CacheEntry:
    body: bytes
    content_type: str


class Store:
    def __init__(self) -> None:
        self._briefs: dict[int, Brief] = {}
        self._cache: dict[tuple[str, str], CacheEntry] = {}
        self._next_id = 1
        self._lock = Lock()

    def create_brief(self, title: str, body: str) -> Brief:
        with self._lock:
            brief = Brief(self._next_id, title, body)
            self._briefs[brief.id] = brief
            self._next_id += 1
            return brief

    def get_brief(self, brief_id: int) -> Brief | None:
        with self._lock:
            return self._briefs.get(brief_id)

    def get_cached(self, key: tuple[str, str]) -> CacheEntry | None:
        with self._lock:
            return self._cache.get(key)

    def set_cached(self, key: tuple[str, str], entry: CacheEntry) -> None:
        with self._lock:
            self._cache[key] = entry

    def clear(self) -> None:
        with self._lock:
            self._briefs.clear()
            self._cache.clear()
            self._next_id = 1
