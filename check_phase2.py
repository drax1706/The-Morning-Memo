from __future__ import annotations

import http.client
import json
import sys
from urllib.parse import urlsplit


base = urlsplit(sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:1337")
conn = http.client.HTTPConnection(base.hostname, base.port or 80, timeout=5)

payload = json.dumps({"title": "Rates", "body": "Markets held steady."})
conn.request("POST", "/api/briefs", payload, {"Content-Type": "application/json"})
brief_id = json.loads(conn.getresponse().read())["id"]

paths = (
    f"/briefs/{brief_id}%3Bprofile=memo.css",
    f"/briefs/{brief_id};profile=memo.css",
    f"/briefs/{brief_id}%3Bprofile=memo.css",
)
expected = ((404, "MISS"), (200, "MISS"), (200, "HIT"))

for path, want in zip(paths, expected):
    conn.request("GET", path)
    response = conn.getresponse()
    got = response.status, response.getheader("X-Cache")
    response.read()
    print(f"{path} -> {got[0]} {got[1]}")
    if got != want:
        raise SystemExit(f"expected {want}, got {got}")
