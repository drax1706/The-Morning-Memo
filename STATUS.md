# Development status

The cache/origin phase is complete. The challenge itself is not release-ready until
Harper, the risk provider, final memo route and solver are added.

## Done

- Replaced the in-process response cache with Nginx `proxy_cache`.
- Preserved the raw request-target through Nginx and Gunicorn.
- Implemented the collision at the real `$uri`/`$request_uri` boundary.
- Added strict origin routing and one-time percent decoding.
- Limited cache admission to public `GET 200` brief responses.
- Added query, Cookie, Authorization, Range, conditional and method bypasses.
- Converted header presence to booleans so values such as `Cookie: 0` still bypass.
- Selected cache candidates through the normalized public-render business route.
- Disabled Nginx's implicit HEAD-to-GET conversion so HEAD reaches the origin unchanged.
- Blocked forged internal headers, unsafe encodings, suffix routes and Host tricks.
- Added bounded cache storage, locking, timeouts and upstream namespacing.
- Expanded origin/config tests and the raw HTTP admission/read/write transport matrix.
- Nginx and Gunicorn run non-root under Supervisor; host port 1337 is loopback-only.

## Next

1. Add immutable brief revisions and a `Request review` action.
2. Implement Harper's public trust policy and deterministic intent planner.
3. Add the internal launch-risk provider and runtime `BKSEC{...}` secret.
4. Add the vulnerable citation renderer and public `/memo/today` route.
5. Write the full solver and end-to-end fresh-instance test.
6. Build the frontend only after the backend chain is stable.

## Run

```bash
docker compose up --build
```

Service: `http://127.0.0.1:1337`

Run unit/regression tests:

```bash
docker compose exec morning-memo python -m unittest -v tests.test_phase2
```

Check the critical behavior through real HTTP:

```bash
python check_phase2.py http://127.0.0.1:1337
```

Expected result:

```text
collision %3B: 404 MISS -> 200 MISS -> 200 HIT
collision %3b: 404 MISS -> 200 MISS -> 200 HIT
cache admission/bypass matrix: pass
```

## Last verification

- Docker build: pass
- Nginx syntax check: pass
- Regression suite: `18/18` pass
- Raw Nginx-to-Gunicorn collision and cache-policy matrix: pass
- Non-root UID, public/private bindings, writable disk cache: pass
- SIGTERM shutdown for Supervisor, Nginx and Gunicorn: pass
- Frontend: intentionally not started
- Overall challenge status: backend Phase 2 complete
