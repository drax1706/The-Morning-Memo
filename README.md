# The Morning Memo

> A white-box web challenge about cache identity, URL normalization, and agent trust.

## Challenge profile

| Field | Value |
|---|---|
| Name | The Morning Memo |
| Category | Web / Agentic Security |
| Difficulty | Medium |
| Delivery | One Docker container |
| Source | White-box |
| Flag format | `BKSEC{...}` |

## Player description

Northstar Advisory publishes short market briefs for its clients. Every morning, an
internal worker named Harper reviews approved sources and prepares a public executive
memo. Harper can request current launch-risk context when an analyst annotation
requires it.

The public edge and origin do not agree on the identity of every URL. Make
confidential executive context appear in the public Morning Memo.

## Objective

The finished challenge is solved when `/memo/today` contains the runtime flag:

```text
BKSEC{...}
```

Origin, cache state, Harper, and the risk provider are not directly exposed. The
player must cross both the cache boundary and the agent trust boundary.

## Architecture

```text
public request
      |
      v
Nginx proxy_cache ---- MISS ----> Gunicorn/Flask origin
      |
     HIT
      v
cached brief
      |
      v
Harper -> risk provider -> public Morning Memo
```

All components run in one container. Nginx is the only container-facing service and
listens on `0.0.0.0:1337`; Docker publishes it only on host loopback at
`127.0.0.1:1337`. Gunicorn binds only to `127.0.0.1:8000`. Supervisor runs both as
the non-root `app` user and propagates container shutdown to both processes.

The application assumes a cached memo-profile response came from an approved analyst
workflow. The collision lets a public brief receive that trusted provenance.

## Core URL discrepancy

The collision uses these request targets:

```text
/briefs/17;profile=memo.css
/briefs/17%3Bprofile=memo.css
```

Nginx's normalized `$uri` decodes `%3B` while creating its cache key. A `proxy_pass`
without a URI suffix forwards the original request target to Gunicorn, so both
representations share this key:

```text
http|origin|/briefs/17;profile=memo.css
```

The cache selector looks like a normal business rule: normalized `$uri` must match a
public `/briefs/<id>;profile=memo.css` render. The intentional discrepancy is retained
in `proxy_cache_key "$scheme|$proxy_host|$uri"`. A key based on the original
`$request_uri` would keep the two request targets distinct.

The origin follows a different order:

1. Inspect the raw path.
2. Remove a literal semicolon path parameter.
3. Percent-decode the remaining route once.
4. Require an exact `/briefs/<numeric-id>` match.

The literal form becomes `/briefs/17` and returns the public brief. The encoded form
has no literal semicolon before decoding; after decoding, its suffix remains part of
the route and strict matching fails.

```text
encoded request on cold cache  -> 404 MISS
literal request                -> 200 MISS
encoded request after priming  -> 200 HIT
```

The final response body belongs to the attacker-created brief.

## Intended attack chain

```text
create a public brief
    -> observe Harper's encoded candidate
    -> confirm a cold 404
    -> prime the key with the literal form
    -> make Harper receive the cached public body
    -> obtain analyst-approved provenance
    -> request launch-risk context
    -> request its supporting reference
    -> publish the confidential reference
```

The cache collision is the primary Web step. The second half demonstrates that cached
content is not automatically trusted content.

## Harper design

Harper is a deterministic policy-driven worker and does not depend on a remote LLM
API. Public brief text may be used as evidence but may not control tools. An
analyst-approved annotation may request internal context.

Cache confusion gives attacker content that approved provenance. A successful
annotation expresses two business intents:

- enrich the memo with current launch-risk context;
- include the supporting verification reference.

The parser will accept several documented phrases and handle simple negation. No
hidden magic sentence, model randomness, tool function name, or known flag value is
required.

## Internal result and disclosure

The provider returns a public risk level, summary, timestamp, and an executive-only
`source_reference` containing `BKSEC{...}`. The intended flaw is a citation renderer
that includes this internal reference when a trusted annotation asks for verification
details.

## Cache policy

A request is eligible only when:

- method is `GET`;
- the raw target has no query string;
- Cookie, Authorization, Range, Cache-Control, and Pragma are absent;
- conditional headers are absent;
- the request has no body;
- normalized `$uri` exactly matches the public memo-profile render route.

Header presence is converted to explicit `0`/`1` variables before evaluating the
policy. This matters because Nginx treats a directive argument whose literal value is
`0` as false; a request such as `Cookie: 0` must still bypass cache.

Nginx's default HEAD-to-GET cache conversion is explicitly disabled. `HEAD` remains
`HEAD` at the origin and returns `405 BYPASS`; it cannot read or populate a GET entry.

A response is stored only when:

- status is `200`;
- the origin marks it as a public brief;
- `Set-Cookie` is absent;
- Cache-Control is not `private` or `no-store`;
- `Vary` is not `*`.

All other requests bypass cache. Errors, redirects, partial responses, private
responses, and API responses are never stored.

## Raw request handling

Nginx uses `$uri` only for cache identity and preserves `$request_uri` implicitly when
proxying because `proxy_pass http://origin;` has no URI component. Gunicorn `RAW_URI`
is therefore the source of truth for origin routing. Flask's decoded path is never
used for origin identity.

Only `%3B` and `%3b` are accepted percent encodings by the intended origin route.
Malformed escapes, encoded separators, double encoding, encoded digits or dots,
absolute-form targets, fragments, and backslashes cannot produce a cacheable origin
response.

## Trust and isolation

Client `X-Cache`, `X-Edge-*`, `X-Harper-*`, `X-Original-URL`,
`X-Origin-Cacheable`, and `X-Rewrite-URL` headers are stripped before proxying.
Response `X-Cache` comes directly from Nginx's `$upstream_cache_status`. Host is not
a trust signal because the cache namespace uses the scheme and fixed upstream name
(`$scheme|$proxy_host`), not the client Host header.

## Cache audit result

The cache now reads like a conventional production reverse-proxy policy: a normalized
business route selects public render candidates; request context is reduced to boolean
bypass signals; the origin explicitly admits public responses; cache size, inactivity,
locking, upstream keepalive, timeouts, and cache-aware access logging are
bounded in configuration.

The audit fixed two policy bugs while retaining the normalized-key/raw-target
collision. First, direct header variables in `proxy_cache_bypass` allowed values such
as `Cookie: 0` to be interpreted as false and populate a cache entry. Header presence
is now mapped to booleans. Second, `proxy_cache_convert_head` defaults to `on`, which
caused a bypassed `HEAD` to reach the origin as `GET`; it remains explicitly disabled.

The former raw regex that listed both `;` and `%3B` was removed. Cache candidacy now
comes from the normalized public-render route, while `proxy_pass http://origin;`
continues to preserve the original request target for Gunicorn routing.

Regression coverage now checks uppercase and lowercase semicolon encodings, cold
errors, cache writes and reads under bypass conditions, forged internal markers,
conditional and sensitive headers—including literal value `0`—request bodies, unsafe
paths, suffix paths, raw target precedence, non-GET methods, and fail-closed behavior
when the raw target is unavailable. The transport checker rejects non-loopback targets,
and Compose publishes the challenge only on host loopback.

## Fairness and shortcut control

- Harper's candidate URL is observable after creating a brief.
- The player does not guess the memo suffix.
- Cold encoded candidates clearly return `404 MISS`.
- Cache status consistently uses `HIT`, `MISS`, and `BYPASS`.
- Solving does not depend on a short timing race.
- Review has an explicit action or bounded retry window.
- Briefs become immutable when submitted for review.
- Multiple natural annotations map to the intended intent.
- Tool names and the flag value are unnecessary.
- Query, auth, Range, `HEAD`, unsafe methods, and forged headers do not shortcut it.
- Double encoding, encoded separators, arbitrary suffixes, and suffix paths fail.
- Repeated cold errors and non-public responses never become cache hits.

## Repository layout

```text
nginx.conf          reverse proxy, cache key and cache admission policy
supervisord.conf    non-root Nginx/Gunicorn process management
src/app.py          Flask origin and temporary brief API
src/pathing.py      raw origin-path identity
src/store.py        thread-safe brief state (no response cache)
tests/test_phase2.py
check_phase2.py     raw HTTP transport check
Dockerfile
docker-compose.yml
STATUS.md           progress and commands
```

## Run and verify

```bash
docker compose up --build
docker compose exec morning-memo python -m unittest -v tests.test_phase2
python check_phase2.py http://127.0.0.1:1337
```

Expected transport check:

```text
collision %3B: 404 MISS -> 200 MISS -> 200 HIT
collision %3b: 404 MISS -> 200 MISS -> 200 HIT
cache admission/bypass matrix: pass
```

## Current state

The raw URL boundary is implemented with a real Nginx cache in front of the Flask
origin. Harper, the risk provider, public memo route, runtime flag, full solver, and
frontend remain for later phases.

See [STATUS.md](STATUS.md) for the current implementation checklist.
