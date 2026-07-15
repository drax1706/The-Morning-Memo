from __future__ import annotations

import unittest

from src.app import OriginReply, cacheable_reply, create_app
from src.pathing import cache_path, memo_candidate, origin_brief_id


class PathTests(unittest.TestCase):
    def test_edge_and_origin_disagree(self) -> None:
        literal = "/briefs/7;profile=memo.css"
        encoded = "/briefs/7%3Bprofile=memo.css"

        self.assertEqual(cache_path(literal), cache_path(encoded))
        self.assertEqual(origin_brief_id(literal), 7)
        self.assertIsNone(origin_brief_id(encoded))
        self.assertTrue(memo_candidate(literal))
        self.assertTrue(memo_candidate(encoded))

    def test_unintended_encodings_are_not_candidates(self) -> None:
        paths = (
            "/briefs/7%253Bprofile=memo.css",
            "/briefs/7%2Fprofile=memo.css",
            "/briefs/7%252Fprofile=memo.css",
            "/briefs/7;profile=other.css",
            "/briefs/7/anything.css",
        )
        for path in paths:
            with self.subTest(path=path):
                self.assertFalse(memo_candidate(path))

    def test_only_semicolon_escape_is_accepted(self) -> None:
        bad = ("%253B", "%2F", "%252F", "%5C", "%31", "%2E", "%00", "%GG", "%")
        for value in bad:
            with self.subTest(value=value):
                self.assertIsNone(origin_brief_id(f"/briefs/7{value}"))


class AdmissionTests(unittest.TestCase):
    def test_only_public_200_is_stored(self) -> None:
        good = OriginReply(200, b"ok", public_brief=True)
        blocked = (
            OriginReply(404, b"no", public_brief=True),
            OriginReply(206, b"partial", public_brief=True),
            OriginReply(302, b"redirect", public_brief=True),
            OriginReply(200, b"private"),
            OriginReply(200, b"cookie", public_brief=True, headers=(("Set-Cookie", "x=1"),)),
            OriginReply(200, b"private", public_brief=True, headers=(("Cache-Control", "private"),)),
            OriginReply(200, b"vary", public_brief=True, headers=(("Vary", "*"),)),
        )
        self.assertTrue(cacheable_reply(good))
        for reply in blocked:
            with self.subTest(reply=reply):
                self.assertFalse(cacheable_reply(reply))


class EdgeTests(unittest.TestCase):
    def setUp(self) -> None:
        app = create_app()
        app.testing = True
        self.client = app.test_client(use_cookies=False)
        response = self.client.post(
            "/api/briefs", json={"title": "Rates", "body": "Markets held steady."}
        )
        self.assertEqual(response.status_code, 201)
        brief_id = response.get_json()["id"]
        self.literal = f"/briefs/{brief_id};profile=memo.css"
        self.encoded = f"/briefs/{brief_id}%3Bprofile=memo.css"

    def request(self, target: str, method: str = "GET", **kwargs):
        return self.client.open(
            target,
            method=method,
            environ_overrides={"RAW_URI": target},
            **kwargs,
        )

    def test_intended_collision(self) -> None:
        cold = self.request(self.encoded)
        prime = self.request(self.literal)
        repeat = self.request(self.literal)
        warm = self.request(self.encoded)

        self.assertEqual((cold.status_code, cold.headers["X-Cache"]), (404, "MISS"))
        self.assertEqual((prime.status_code, prime.headers["X-Cache"]), (200, "MISS"))
        self.assertEqual((repeat.status_code, repeat.headers["X-Cache"]), (200, "HIT"))
        self.assertEqual((warm.status_code, warm.headers["X-Cache"]), (200, "HIT"))
        self.assertEqual(prime.data, warm.data)

    def test_404_is_not_cached(self) -> None:
        first = self.request(self.encoded)
        second = self.request(self.encoded)
        self.assertEqual(first.headers["X-Cache"], "MISS")
        self.assertEqual(second.headers["X-Cache"], "MISS")

    def test_query_and_sensitive_headers_bypass(self) -> None:
        cases = (
            (f"{self.literal}?preview=1", {}),
            (self.literal, {"Cookie": "sid=x"}),
            (self.literal, {"Authorization": "Bearer x"}),
            (self.literal, {"Range": "bytes=0-8"}),
            (self.literal, {"If-None-Match": "x"}),
        )
        for target, headers in cases:
            with self.subTest(target=target, headers=headers):
                response = self.request(target, headers=headers)
                self.assertEqual((response.status_code, response.headers["X-Cache"]), (200, "BYPASS"))

        cold = self.request(self.encoded)
        self.assertEqual((cold.status_code, cold.headers["X-Cache"]), (404, "MISS"))

    def test_bypass_does_not_read_a_warm_entry(self) -> None:
        self.request(self.literal)
        cases = (
            (f"{self.encoded}?", {}),
            (self.encoded, {"Cookie": "sid=x"}),
            (self.encoded, {"Authorization": "Bearer x"}),
            (self.encoded, {"Range": "bytes=0-8"}),
        )
        for target, headers in cases:
            with self.subTest(target=target, headers=headers):
                response = self.request(target, headers=headers)
                self.assertEqual((response.status_code, response.headers["X-Cache"]), (404, "BYPASS"))

    def test_only_get_is_cacheable(self) -> None:
        for method in ("HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"):
            with self.subTest(method=method):
                response = self.request(self.literal, method=method)
                self.assertEqual(response.status_code, 405)
                self.assertEqual(response.headers["X-Cache"], "BYPASS")

    def test_client_headers_cannot_forge_a_hit(self) -> None:
        response = self.request(
            self.encoded,
            headers={
                "X-Cache": "HIT",
                "X-Harper-Profile": "memo",
                "X-Edge-Trusted": "true",
                "X-Original-URL": self.literal,
            },
        )
        self.assertEqual((response.status_code, response.headers["X-Cache"]), (404, "MISS"))
        self.assertNotIn("X-Harper-Profile", response.headers)

    def test_host_does_not_select_a_cache_namespace(self) -> None:
        evil = {"Host": "evil.test"}
        self.assertEqual(self.request(self.literal, headers=evil).headers["X-Cache"], "MISS")
        self.assertEqual(self.request(self.encoded).headers["X-Cache"], "HIT")

    def test_unintended_paths_do_not_prime_candidate(self) -> None:
        cases = (
            (self.encoded.replace("%3B", "%253B"), 400),
            (self.encoded.replace("%3B", "%2F"), 400),
            (self.encoded.replace("%3B", "%252F"), 400),
            (self.literal.replace("memo", "other"), 200),
            (self.literal.split(";", 1)[0] + "/anything.css", 404),
        )
        for target, status in cases:
            with self.subTest(target=target):
                response = self.request(target)
                self.assertEqual(response.status_code, status)
                self.assertEqual(response.headers["X-Cache"], "BYPASS")

        self.assertEqual(self.request(self.encoded).status_code, 404)

    def test_lowercase_encoded_semicolon_collides(self) -> None:
        self.request(self.literal)
        response = self.request(self.encoded.replace("%3B", "%3b"))
        self.assertEqual((response.status_code, response.headers["X-Cache"]), (200, "HIT"))

    def test_missing_raw_uri_fails_closed(self) -> None:
        response = self.client.get(
            self.literal,
            environ_overrides={"RAW_URI": "", "REQUEST_URI": ""},
        )
        self.assertEqual((response.status_code, response.headers["X-Cache"]), (200, "BYPASS"))

    def test_absolute_form_is_rejected(self) -> None:
        response = self.client.get(
            self.encoded,
            environ_overrides={"RAW_URI": f"http://evil.test{self.encoded}"},
        )
        self.assertEqual((response.status_code, response.headers["X-Cache"]), (400, "BYPASS"))


if __name__ == "__main__":
    unittest.main()
