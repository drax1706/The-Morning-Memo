from __future__ import annotations

import unittest
from pathlib import Path

from src.app import create_app
from src.pathing import origin_brief_id, raw_target, safe_raw_path, split_target


ROOT = Path(__file__).resolve().parents[1]


class OriginPathTests(unittest.TestCase):
    def test_origin_distinguishes_literal_and_encoded_semicolon(self) -> None:
        self.assertEqual(origin_brief_id("/briefs/7;profile=memo.css"), 7)
        self.assertIsNone(origin_brief_id("/briefs/7%3Bprofile=memo.css"))
        self.assertIsNone(origin_brief_id("/briefs/7%3bprofile=memo.css"))

    def test_raw_target_takes_precedence_and_query_is_separate(self) -> None:
        environ = {
            "RAW_URI": "/briefs/7%3Bprofile=memo.css?preview=1",
            "REQUEST_URI": "/briefs/8;profile=memo.css",
        }
        target = raw_target(environ)

        self.assertEqual(target, environ["RAW_URI"])
        self.assertEqual(
            split_target(target), ("/briefs/7%3Bprofile=memo.css", True)
        )

    def test_raw_path_rejects_non_origin_form_and_ambiguous_syntax(self) -> None:
        bad = (
            "briefs/7",
            "//briefs/7",
            "http://origin/briefs/7",
            "/briefs/7#fragment",
            r"/briefs\7",
            "/briefs/7%",
        )
        for path in bad:
            with self.subTest(path=path):
                self.assertFalse(safe_raw_path(path))

    def test_unsafe_encodings_do_not_reach_a_brief(self) -> None:
        bad = ("%253B", "%2F", "%252F", "%5C", "%31", "%2E", "%00", "%GG", "%")
        for value in bad:
            with self.subTest(value=value):
                self.assertIsNone(origin_brief_id(f"/briefs/7{value}"))

    def test_suffix_routes_do_not_reach_a_brief(self) -> None:
        bad = (
            "/briefs/7/extra",
            "/briefs/7;profile=memo.css/extra",
            "/briefs/7%3Bprofile=memo.css/extra",
        )
        for path in bad:
            with self.subTest(path=path):
                self.assertIsNone(origin_brief_id(path))


class OriginAppTests(unittest.TestCase):
    def setUp(self) -> None:
        app = create_app()
        app.testing = True
        self.client = app.test_client(use_cookies=False)
        response = self.client.post(
            "/api/briefs", json={"title": "Rates", "body": "Markets held steady."}
        )
        self.brief_id = response.get_json()["id"]

    def raw_get(self, target: str):
        return self.client.get(target, environ_overrides={"RAW_URI": target})

    def test_raw_request_target_controls_origin_routing(self) -> None:
        literal = self.raw_get(f"/briefs/{self.brief_id};profile=memo.css")
        encoded = self.raw_get(f"/briefs/{self.brief_id}%3Bprofile=memo.css")

        self.assertEqual(literal.status_code, 200)
        self.assertEqual(encoded.status_code, 404)
        self.assertEqual(literal.headers["X-Origin-Cacheable"], "1")
        self.assertNotIn("X-Origin-Cacheable", encoded.headers)
        self.assertNotIn("X-Cache", literal.headers)

    def test_origin_rejects_non_get_methods(self) -> None:
        target = f"/briefs/{self.brief_id};profile=memo.css"
        for method in ("HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"):
            with self.subTest(method=method):
                response = self.client.open(
                    target,
                    method=method,
                    environ_overrides={"RAW_URI": target},
                )
                self.assertEqual(response.status_code, 405)
                self.assertNotIn("X-Origin-Cacheable", response.headers)

    def test_missing_raw_target_fails_closed(self) -> None:
        response = self.client.get(
            f"/briefs/{self.brief_id};profile=memo.css",
            environ_overrides={"RAW_URI": "", "REQUEST_URI": ""},
        )

        self.assertEqual(response.status_code, 405)
        self.assertNotIn("X-Origin-Cacheable", response.headers)


class NginxConfigTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.config = (ROOT / "nginx.conf").read_text(encoding="utf-8")

    def test_real_normalized_cache_key_is_used(self) -> None:
        self.assertIn('proxy_cache_key "$scheme|$proxy_host|$uri";', self.config)
        self.assertNotRegex(self.config, r"proxy_cache_key[^;]*\$request_uri")

    def test_cache_admission_uses_the_normalized_business_route(self) -> None:
        self.assertIn("map $uri $is_public_brief_render", self.config)
        self.assertIn(
            '"~^/briefs/[1-9][0-9]*;profile=memo[.]css$" 1;',
            self.config,
        )
        self.assertNotIn("%3[bB]", self.config)
        self.assertIn("map $request_uri $request_has_query", self.config)
        self.assertIn('"GET|1|0|0|0|0|0" 0;', self.config)

    def test_header_presence_is_boolean_before_cache_bypass(self) -> None:
        self.assertIn(
            'map "$http_cookie|$http_authorization" $request_has_private_context',
            self.config,
        )
        self.assertIn("$request_has_range_or_condition", self.config)
        self.assertIn("$request_has_cache_directive", self.config)
        self.assertIn("proxy_cache_bypass $skip_request_cache;", self.config)
        self.assertNotRegex(
            self.config, r"(?m)^\s*proxy_cache_bypass[^;]*\$http_"
        )

    def test_original_target_is_forwarded_without_uri_replacement(self) -> None:
        self.assertRegex(self.config, r"proxy_pass\s+http://origin;")
        self.assertNotRegex(self.config, r"\b(?:rewrite|try_files)\b")

    def test_only_origin_marked_200_responses_can_be_stored(self) -> None:
        self.assertIn("proxy_cache_valid 200 10m;", self.config)
        self.assertIn("$skip_response_cache", self.config)
        self.assertIn("proxy_hide_header X-Origin-Cacheable;", self.config)

    def test_cache_has_bounded_production_controls(self) -> None:
        self.assertIn("keys_zone=public_briefs:16m", self.config)
        self.assertIn("max_size=128m inactive=30m", self.config)
        self.assertIn("proxy_cache_lock on;", self.config)
        self.assertIn("proxy_cache_lock_timeout 5s;", self.config)
        self.assertIn("proxy_cache_lock_age 5s;", self.config)
        self.assertIn("proxy_connect_timeout 3s;", self.config)

    def test_head_conversion_is_disabled(self) -> None:
        self.assertIn("proxy_cache_methods GET;", self.config)
        self.assertIn("proxy_cache_convert_head off;", self.config)

    def test_internal_request_headers_are_cleared(self) -> None:
        for name in (
            "X-Cache",
            "X-Edge-Trusted",
            "X-Harper-Profile",
            "X-Original-URL",
            "X-Origin-Cacheable",
            "X-Rewrite-URL",
        ):
            with self.subTest(name=name):
                self.assertIn(f'proxy_set_header {name} "";', self.config)

    def test_public_and_origin_bindings_are_separated(self) -> None:
        self.assertIn("listen 0.0.0.0:1337;", self.config)
        self.assertIn("server 127.0.0.1:8000;", self.config)
        supervisor = (ROOT / "supervisord.conf").read_text(encoding="utf-8")
        self.assertIn("--bind 127.0.0.1:8000", supervisor)
        compose = (ROOT / "docker-compose.yml").read_text(encoding="utf-8")
        self.assertIn('"127.0.0.1:1337:1337"', compose)

    def test_application_has_no_custom_cache(self) -> None:
        sources = "\n".join(
            path.read_text(encoding="utf-8") for path in (ROOT / "src").glob("*.py")
        )
        self.assertNotIn("cache_path", sources)
        self.assertNotIn("get_cached", sources)
        self.assertNotIn("set_cached", sources)


if __name__ == "__main__":
    unittest.main()
