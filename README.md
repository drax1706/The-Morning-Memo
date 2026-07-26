# The Morning Memo

Stage 2 of a legal Web CTF challenge. The service is a small FastAPI app behind
Nginx. The intended web behavior is a cache-key mismatch caused by duplicate
scalar query parameters.

## Scope

Implemented:

- `GET /api/config`
- `POST /login`
- `POST /logout`
- `POST /settings/team-note`
- `POST /admin/settings/team-note`
- `POST /updates`
- `GET /morning-memo`
- Scalar query parameters only:
  - `profile`: `user` or `admin`
  - `name`: `memo`
- Two in-memory configs:
  - `user/memo`
  - `admin/memo`
- Dynamic Team Note storage for `user` and `admin`
- Minimal server-side session-cookie authentication
- Nginx `proxy_cache` only for `/api/config`
- Exact cache key:

```nginx
config:$arg_profile:$arg_name
```

Not implemented in Stage 1:

- Authentication
- AI worker, prompts, providers, or tools
- Flags
- Internal tools

## Project Layout

```text
morning-memo/
├── app/
│   ├── main.py
│   ├── auth.py
│   ├── schemas.py
│   ├── store.py
│   └── routes/
│       ├── auth.py
│       ├── config.py
│       ├── memo.py
│       ├── settings.py
│       └── updates.py
├── nginx/
│   └── nginx.conf
├── tests/
│   ├── test_config_backend.py
│   ├── test_config_cache.py
│   └── test_permissions.py
├── docker-compose.yml
├── Dockerfile
├── challenge.md
├── requirements.txt
└── README.md
```

## Challenge Behavior

FastAPI receives `profile` as a scalar enum. This app does not manually parse
duplicates, does not call `getlist()`, and does not use list query parameters,
middleware, or a custom query parser.

Nginx builds the cache key with `$arg_profile` and `$arg_name`. With a request
such as:

```text
/api/config?profile=admin&profile=user&name=memo
```

the backend response is the `user` config, while the Nginx cache key is:

```text
config:admin:memo
```

A later request to:

```text
/api/config?profile=admin&name=memo
```

receives the cached `user` response.

## Run

```powershell
docker compose up --build -d --wait
```

Open:

```text
http://127.0.0.1:8080/api/config?profile=user&name=memo
```

## Test

Install pinned Python dependencies:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Run backend tests:

```powershell
.\.venv\Scripts\python.exe -m pytest -m "not integration"
```

Run the Nginx cache integration test from a fresh stack:

```powershell
docker compose down --volumes --remove-orphans
docker compose up --build -d --wait
$env:RUN_NGINX_INTEGRATION = "1"
.\.venv\Scripts\python.exe -m pytest -m integration
Remove-Item Env:RUN_NGINX_INTEGRATION
```

The integration test proves:

- `profile=admin&profile=user` reaches FastAPI as `user`
- Nginx stores that response under the `admin` cache key
- A later `profile=admin` request receives the cached `user` response

`X-Cache-Status` is exposed for development so the test can assert `MISS` then
`HIT`.

## Auth And Stage 2 APIs

Login uses fixed accounts with server-side session tokens:

```powershell
curl.exe -i -X POST http://127.0.0.1:8080/login `
  -H "Content-Type: application/json" `
  -d "{\"username\":\"user\",\"password\":\"user-password\"}"
```

Default development credentials:

```text
user / user-password
admin / admin-password
```

An authenticated user updates only their own Team Note:

```http
POST /settings/team-note
```

Only admin can update the admin Team Note:

```http
POST /admin/settings/team-note
```

Updates are accepted through:

```http
POST /updates
```

`GET /morning-memo` returns the currently published memo, or `404` until a later
stage publishes one.
