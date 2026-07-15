from __future__ import annotations

import re
from urllib.parse import unquote


_BAD_ESCAPE = re.compile(r"%(?![0-9a-fA-F]{2})")
_ESCAPE = re.compile(r"%([0-9a-fA-F]{2})")
_ENCODED_SEMICOLON = re.compile(r"%3b", re.I)
_MEMO_PATH = re.compile(r"/briefs/([1-9][0-9]*);profile=memo\.css")
_BRIEF_PATH = re.compile(r"/briefs/([1-9][0-9]*)")
_RAW_CHARS = re.compile(r"[A-Za-z0-9/;=._~%+-]+")


def raw_target(environ: dict[str, str]) -> str | None:
    target = environ.get("RAW_URI") or environ.get("REQUEST_URI")
    return target if target else None


def split_target(target: str) -> tuple[str, bool]:
    path, mark, _ = target.partition("?")
    return path, bool(mark)


def safe_raw_path(path: str) -> bool:
    return (
        path.startswith("/")
        and not path.startswith("//")
        and "#" not in path
        and "\\" not in path
        and _RAW_CHARS.fullmatch(path) is not None
        and _BAD_ESCAPE.search(path) is None
        and all(match.group(1).lower() == "3b" for match in _ESCAPE.finditer(path))
    )


def cache_path(path: str) -> str:
    return _ENCODED_SEMICOLON.sub(";", path)


def memo_candidate(path: str) -> bool:
    return _MEMO_PATH.fullmatch(cache_path(path)) is not None


def origin_brief_id(path: str) -> int | None:
    if not safe_raw_path(path):
        return None

    route, mark, parameters = path.partition(";")
    if mark and "/" in parameters:
        return None

    try:
        decoded = unquote(route, encoding="utf-8", errors="strict")
    except UnicodeDecodeError:
        return None

    match = _BRIEF_PATH.fullmatch(decoded)
    return int(match.group(1)) if match else None
