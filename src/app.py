from __future__ import annotations

import json
import os
from dataclasses import dataclass
from threading import Lock

from flask import Flask, Response, jsonify, request

from .pathing import (
    cache_path,
    memo_candidate,
    origin_brief_id,
    raw_target,
    safe_raw_path,
    split_target,
)
from .store import CacheEntry, Store


@dataclass(frozen=True)
class OriginReply:
    status: int
    body: bytes
    content_type: str = "application/json"
    public_brief: bool = False
    headers: tuple[tuple[str, str], ...] = ()


def compact_json(value: object) -> bytes:
    return json.dumps(value, separators=(",", ":"), ensure_ascii=False).encode()


def cacheable_reply(reply: OriginReply) -> bool:
    headers = {name.lower(): value.lower() for name, value in reply.headers}
    cache_control = headers.get("cache-control", "")
    return (
        reply.status == 200
        and reply.public_brief
        and "set-cookie" not in headers
        and "private" not in cache_control
        and "no-store" not in cache_control
        and headers.get("vary") != "*"
    )


def create_app() -> Flask:
    app = Flask(__name__)
    store = Store()
    fill_lock = Lock()
    namespace = os.getenv("INSTANCE_NAMESPACE", "local")
    app.extensions["memo_store"] = store

    def origin_get(path: str) -> OriginReply:
        if not safe_raw_path(path):
            return OriginReply(400, compact_json({"error": "bad request target"}))

        brief_id = origin_brief_id(path)
        brief = store.get_brief(brief_id) if brief_id is not None else None
        if brief is None:
            return OriginReply(404, compact_json({"error": "brief not found"}))

        body = compact_json({"id": brief.id, "title": brief.title, "body": brief.body})
        return OriginReply(200, body, public_brief=True)

    def cache_allowed(path: str, has_query: bool) -> bool:
        blocked = ("Cookie", "Authorization", "Range")
        conditional = any(name.startswith("If-") for name in request.headers.keys())
        return (
            request.method == "GET"
            and not has_query
            and not any(name in request.headers for name in blocked)
            and not conditional
            and not request.content_length
            and memo_candidate(path)
        )

    def edge_response(**_: str) -> Response:
        target = raw_target(request.environ)
        raw_available = target is not None
        if target is None:
            target = request.environ.get("PATH_INFO") or "/"
            query = request.environ.get("QUERY_STRING", "")
            target += f"?{query}" if query else ""

        path, has_query = split_target(target)
        allowed = raw_available and safe_raw_path(path) and cache_allowed(path, has_query)
        key = (namespace, cache_path(path))

        if allowed:
            with fill_lock:
                entry = store.get_cached(key)
                if entry is not None:
                    response = Response(entry.body, 200, content_type=entry.content_type)
                    response.headers["X-Cache"] = "HIT"
                    return response

                reply = origin_get(path)
                response = Response(reply.body, reply.status, content_type=reply.content_type)
                for name, value in reply.headers:
                    response.headers[name] = value
                response.headers["X-Cache"] = "MISS"
                if cacheable_reply(reply):
                    store.set_cached(key, CacheEntry(reply.body, reply.content_type))
                return response

        if request.method != "GET":
            reply = OriginReply(405, compact_json({"error": "method not allowed"}))
        else:
            reply = origin_get(path)

        response = Response(reply.body, reply.status, content_type=reply.content_type)
        for name, value in reply.headers:
            response.headers[name] = value
        response.headers["X-Cache"] = "BYPASS"

        return response

    @app.get("/healthz")
    def healthz() -> Response:
        return jsonify(status="ok")

    @app.post("/api/briefs")
    def create_brief() -> tuple[Response, int] | Response:
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict):
            return jsonify(error="expected JSON object"), 400

        title = payload.get("title")
        body = payload.get("body")
        if not isinstance(title, str) or not isinstance(body, str):
            return jsonify(error="title and body must be strings"), 400

        title, body = title.strip(), body.strip()
        if not title or not body or len(title) > 120 or len(body) > 8000:
            return jsonify(error="invalid title or body"), 400

        brief = store.create_brief(title, body)
        return jsonify(
            id=brief.id,
            public_path=f"/briefs/{brief.id}",
            harper_candidate=f"/briefs/{brief.id}%3Bprofile=memo.css",
        ), 201

    methods = ["GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"]
    app.add_url_rule("/", "edge_root", edge_response, methods=methods)
    app.add_url_rule("/<path:_path>", "edge", edge_response, methods=methods)

    return app


app = create_app()
