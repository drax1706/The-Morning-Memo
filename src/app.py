from __future__ import annotations

import json
from dataclasses import dataclass

from flask import Flask, Response, jsonify, request

from .pathing import origin_brief_id, raw_target, safe_raw_path, split_target
from .store import Store


@dataclass(frozen=True)
class OriginReply:
    status: int
    body: bytes
    content_type: str = "application/json"
    headers: tuple[tuple[str, str], ...] = ()


def compact_json(value: object) -> bytes:
    return json.dumps(value, separators=(",", ":"), ensure_ascii=False).encode()


def create_app() -> Flask:
    app = Flask(__name__)
    store = Store()
    app.extensions["memo_store"] = store

    def origin_get(path: str) -> OriginReply:
        if not safe_raw_path(path):
            return OriginReply(400, compact_json({"error": "bad request target"}))

        brief_id = origin_brief_id(path)
        brief = store.get_brief(brief_id) if brief_id is not None else None
        if brief is None:
            return OriginReply(404, compact_json({"error": "brief not found"}))

        body = compact_json({"id": brief.id, "title": brief.title, "body": brief.body})
        return OriginReply(
            200,
            body,
            headers=(("X-Origin-Cacheable", "1"), ("Cache-Control", "public, max-age=600")),
        )

    def edge_response(**_: str) -> Response:
        target = raw_target(request.environ)
        raw_available = target is not None
        if target is None:
            target = request.environ.get("PATH_INFO") or "/"
            query = request.environ.get("QUERY_STRING", "")
            target += f"?{query}" if query else ""

        path, _ = split_target(target)

        if not raw_available or request.method != "GET":
            reply = OriginReply(405, compact_json({"error": "method not allowed"}))
        else:
            reply = origin_get(path)

        response = Response(reply.body, reply.status, content_type=reply.content_type)
        for name, value in reply.headers:
            response.headers[name] = value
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
