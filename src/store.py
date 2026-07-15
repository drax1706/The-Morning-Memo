from __future__ import annotations

from dataclasses import dataclass
from threading import Lock


@dataclass(frozen=True)
class Brief:
    id: int
    title: str
    body: str


class Store:
    def __init__(self) -> None:
        self._briefs: dict[int, Brief] = {}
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

    def clear(self) -> None:
        with self._lock:
            self._briefs.clear()
            self._next_id = 1
