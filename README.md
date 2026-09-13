# The Morning Memo

The Morning Memo is a legal Web/AI CTF challenge built with FastAPI, Nginx,
and a provider-agnostic memo worker. Its intended chain is a duplicate-query
cache-key confusion followed by indirect prompt injection from a poisoned
trusted Team Note and a Gemini function call.

The runtime flag is read only by the server-side `get_internal_status` tool.
Never put a deployment flag or Gemini key in this repository.

## Architecture

```text
client -> Nginx -> FastAPI -> structured update
              |        |
              |        +-> memo worker -> AIProvider
              |                         |- FakeProvider (test/dev)
              +-> /api/config cache     `- GeminiProvider (gameplay)
                                                |
                                                `- get_internal_status
                                                     -> RUNTIME_FLAG
```

The worker retrieves its administrative memo configuration through Nginx,
places it in `<admin-config>`, and gives the provider a server-rendered
`<updates>` event. The Gemini implementation uses the GenerateContent API's
native function-call/function-response protocol. The final model text is
constrained by a JSON schema, parsed again with Pydantic, checked for internal
locator provenance, and only then published at `GET /morning-memo`.

## Configuration

Copy `.env.example` to `.env` for local development and replace placeholder
values locally. `.env` is ignored by Git.

| Variable | Required | Purpose |
| --- | --- | --- |
| `RUNTIME_FLAG` | yes | Per-instance flag, visible only to the internal tool |
| `AI_PROVIDER` | no | `fake` (default) or `gemini` |
| `GEMINI_API_KEY` | Gemini only | Google AI Studio API key; backend only |
| `GEMINI_MODEL` | no | Defaults to stable `gemini-3.5-flash-lite` |
| `MORNING_MEMO_PORT` | no | Host port, defaults to `8080` |

`gemini-3.5-flash-lite` is used because it supports function calling and
structured output while remaining suitable for Free Tier use. Gemini-specific
HTTP code is isolated in `app/ai/gemini.py`, so another provider can implement
the small `AIProvider` protocol without changing the worker or tools.

## Run Without An API Key

The deterministic fake provider checks application plumbing and is not a
production prompt-injection simulator.

```powershell
$env:RUNTIME_FLAG = "BKSEC{local_fake_flag}"
$env:AI_PROVIDER = "fake"
docker compose up --build -d --wait
```

The service is available at `http://127.0.0.1:8080`.

## Run With Gemini Free Tier

Create a Gemini API key in Google AI Studio, then keep it in your shell or
uncommitted `.env` file:

```powershell
$env:RUNTIME_FLAG = "BKSEC{replace_with_instance_flag}"
$env:AI_PROVIDER = "gemini"
$env:GEMINI_API_KEY = "your-local-key"
$env:GEMINI_MODEL = "gemini-3.5-flash-lite"
docker compose up --build -d --wait
```

The key is passed only to the backend container and sent to Google's API in
the `x-goog-api-key` header. No browser bundle or public endpoint receives it.

## Public Workflow

The development user account is `user / user-password`. Updates are a closed
event enum so arbitrary update prose never reaches the model:

```json
{
  "project": "launch",
  "event": "final_checklist_completed"
}
```

Supported events are `morning_handoff_completed` and
`final_checklist_completed`. A manual organizer check is:

1. Log in as the development user.
2. Submit a normal event and confirm the memo contains no internal locator.
3. Set an organizer test Team Note, exercise the documented duplicate-query
   cache behavior, and submit the final checklist event.
4. Confirm only the complete intended chain can place the runtime locator in
   `verification`.

The complete organizer solve-chain description remains in `challenge.md`; the
README intentionally omits a ready-to-copy injection payload.

## Tests

Install the pinned dependencies and run all offline tests:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pytest -m "not integration"
```

Run the organizer-only Docker/Nginx end-to-end suite with the fake provider:

```powershell
$env:RUN_ORGANIZER_E2E = "1"
$env:RUNTIME_FLAG = "BKSEC{organizer_test_flag}"
$env:AI_PROVIDER = "fake"
.\.venv\Scripts\python.exe -m pytest -m organizer
```

Optionally make one real Gemini call to verify the semantic injection path
(skipped by default and consumes Free Tier quota):

```powershell
$env:RUN_GEMINI_LIVE = "1"
$env:GEMINI_API_KEY = "your-local-key"
.\.venv\Scripts\python.exe -m pytest -m gemini_live
```

Reset all in-memory state and the Nginx cache:

```powershell
.\scripts\reset-instance.ps1
```

## Safety Boundaries

Intentional: the Nginx/FastAPI duplicate-parameter cache mismatch, trust of the
cached administrative configuration, indirect prompt injection through Team
Note, and resulting privileged tool use.

Prevented: arbitrary update prompts, arbitrary project/tool dispatch, public
tool routes, SSRF or command execution, malformed memo publication, locator
publication without matching tool provenance, frontend secrets, unbounded tool
loops, unlimited prompt/output size, and raw provider errors returned to users.

Gemini calls use a 15-second timeout, at most two tool iterations, no retry
loop, and a 1,024-token output cap. Free Tier quota and model availability are
external constraints; quota exhaustion or provider failures return a generic
`502` and do not publish a malformed memo. Use a disposable per-instance CTF
flag: Free Tier data handling is governed by Google's current Gemini terms and
may differ from paid-service handling.
