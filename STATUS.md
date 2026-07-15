# Development status

The cache/origin phase is complete. The challenge itself is not release-ready until
Harper, the risk provider, final memo route and solver are added.

## Done

- Preserved the raw request-target through Gunicorn.
- Implemented the intended literal/encoded semicolon collision.
- Added strict origin routing and one-time percent decoding.
- Limited cache admission to public `GET 200` brief responses.
- Added query, Cookie, Authorization, Range, conditional and method bypasses.
- Blocked forged internal headers, unsafe encodings, suffix routes and Host tricks.
- Added atomic cache fill and fixed per-instance namespacing.
- Added 15 regression tests and a raw HTTP transport check.
- Verified the final image as a non-root user with one Gunicorn worker.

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
/briefs/1%3Bprofile=memo.css -> 404 MISS
/briefs/1;profile=memo.css   -> 200 MISS
/briefs/1%3Bprofile=memo.css -> 200 HIT
```

## Last verification

- Docker build: pass
- Regression suite: `15/15` pass
- Raw Gunicorn transport check: pass
- Frontend: intentionally not started
- Overall challenge status: backend Phase 2 complete
