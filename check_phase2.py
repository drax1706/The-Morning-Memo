from __future__ import annotations

import http.client
import json
import sys
from collections.abc import Mapping
from urllib.parse import urlsplit


base = urlsplit(sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:1337")
if (
    base.scheme != "http"
    or base.hostname not in {"127.0.0.1", "localhost", "::1"}
    or base.username is not None
    or base.password is not None
    or base.path not in {"", "/"}
    or base.query
    or base.fragment
):
    raise SystemExit("target must be an HTTP loopback origin (localhost only)")


def request(
    method: str,
    target: str,
    body: str | bytes | None = None,
    headers: Mapping[str, str] | None = None,
) -> tuple[int, str | None, bytes]:
    connection = http.client.HTTPConnection(base.hostname, base.port or 80, timeout=5)
    try:
        connection.request(method, target, body, dict(headers or {}))
        response = connection.getresponse()
        return response.status, response.getheader("X-Cache"), response.read()
    finally:
        connection.close()


def expect(
    method: str,
    target: str,
    expected: tuple[int, str],
    body: str | bytes | None = None,
    headers: Mapping[str, str] | None = None,
) -> bytes:
    status, cache, response_body = request(method, target, body, headers)
    got = status, cache
    if got != expected:
        raise SystemExit(
            f"{method} {target}: expected {expected}, got {got}; "
            f"body={response_body[:160]!r}"
        )
    return response_body


def create_brief(title: str, body: str) -> int:
    payload = json.dumps({"title": title, "body": body})
    response_body = expect(
        "POST",
        "/api/briefs",
        (201, "BYPASS"),
        payload,
        {"Content-Type": "application/json"},
    )
    return int(json.loads(response_body)["id"])


def check_collision(escape: str) -> None:
    brief_id = create_brief(f"Rates {escape}", "Markets held steady.")
    encoded = f"/briefs/{brief_id}{escape}profile=memo.css"
    literal = f"/briefs/{brief_id};profile=memo.css"

    expect("GET", encoded, (404, "MISS"))
    primed_body = expect("GET", literal, (200, "MISS"))
    hit_body = expect("GET", encoded, (200, "HIT"))

    if hit_body != primed_body:
        raise SystemExit("cached encoded response differs from the priming response")
    if json.loads(hit_body)["id"] != brief_id:
        raise SystemExit("cache hit returned a response for the wrong brief id")

    print(f"collision {escape}: 404 MISS -> 200 MISS -> 200 HIT")


for semicolon_escape in ("%3B", "%3b"):
    check_collision(semicolon_escape)

error_id = create_brief("Oil", "Supply remained stable.")
error_encoded = f"/briefs/{error_id}%3Bprofile=memo.css"
for headers in ({}, {"X-Cache": "HIT", "X-Origin-Cacheable": "1"}, {}):
    expect("GET", error_encoded, (404, "MISS"), headers=headers)

bypass_id = create_brief("FX", "Volatility remained low.")
bypass_encoded = f"/briefs/{bypass_id}%3Bprofile=memo.css"
bypass_literal = f"/briefs/{bypass_id};profile=memo.css"

for target, headers, expected_status in (
    (bypass_literal + "?preview=1", {}, 200),
    (bypass_literal, {"Cookie": "sid=x"}, 200),
    (bypass_literal, {"Cookie": "0"}, 200),
    (bypass_literal, {"Authorization": "Bearer x"}, 200),
    (bypass_literal, {"Authorization": "0"}, 200),
    (bypass_literal, {"Cache-Control": "no-cache"}, 200),
    (bypass_literal, {"Cache-Control": "0"}, 200),
    (bypass_literal, {"Pragma": "no-cache"}, 200),
    (bypass_literal, {"Range": "bytes=0-8"}, 200),
    (bypass_literal, {"If-Match": '"revision"'}, 412),
    (bypass_literal, {"If-None-Match": '"revision"'}, 200),
    (
        bypass_literal,
        {"If-Modified-Since": "Wed, 21 Oct 2015 07:28:00 GMT"},
        200,
    ),
    (
        bypass_literal,
        {"If-Unmodified-Since": "Wed, 21 Oct 2015 07:28:00 GMT"},
        412,
    ),
    (bypass_literal, {"If-Range": '"revision"'}, 200),
):
    expect("GET", target, (expected_status, "BYPASS"), headers=headers)

expect("GET", bypass_literal, (200, "BYPASS"), "x", {"Content-Type": "text/plain"})
expect("HEAD", bypass_literal, (405, "BYPASS"))
expect("POST", bypass_literal, (405, "BYPASS"))
expect("GET", bypass_encoded, (404, "MISS"))

warm_id = create_brief("Credit", "Spreads were unchanged.")
warm_encoded = f"/briefs/{warm_id}%3Bprofile=memo.css"
warm_literal = f"/briefs/{warm_id};profile=memo.css"
expect("GET", warm_literal, (200, "MISS"))
expect("GET", warm_encoded, (200, "HIT"))
expect("GET", warm_encoded, (404, "BYPASS"), headers={"Cookie": "sid=x"})
expect("GET", warm_encoded, (404, "BYPASS"), headers={"Cookie": "0"})
expect("GET", warm_encoded, (404, "BYPASS"), headers={"Cache-Control": "0"})
expect("HEAD", warm_encoded, (405, "BYPASS"))

print("cache admission/bypass matrix: pass")
