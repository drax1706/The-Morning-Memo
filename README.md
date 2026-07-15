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
edge cache ---- MISS ----> origin router
      |
     HIT
      v
cached brief
      |
      v
Harper -> risk provider -> public Morning Memo
```

All components run in one container. Only the edge-facing Flask service is exposed on
port `1337`. The origin and privileged components are in-process functions, preventing
unintended direct access and keeping the deployment small.

The application assumes a cached memo-profile response came from an approved analyst
workflow. The collision lets a public brief receive that trusted provenance.

## Core URL discrepancy

The collision uses these request targets:

```text
/briefs/17;profile=memo.css
/briefs/17%3Bprofile=memo.css
```

The edge converts `%3B` to `;` only while creating its cache key. It forwards the
untouched request target to the origin, so both representations share this key:

```text
/briefs/17;profile=memo.css
```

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
- Cookie, Authorization, and Range are absent;
- conditional headers are absent;
- the request has no body;
- the canonical path exactly matches the memo-profile form.

A response is stored only when:

- status is `200`;
- the origin marks it as a public brief;
- `Set-Cookie` is absent;
- Cache-Control is not `private` or `no-store`;
- `Vary` is not `*`.

All other requests bypass cache. Errors, redirects, partial responses, private
responses, and API responses are never stored.

## Raw request handling

Gunicorn `RAW_URI` is the source of truth for cache and origin identity. Flask's
decoded path is never used to create a cache key. If the raw target is unavailable,
the edge fails closed with `BYPASS`.

Only `%3B` and `%3b` are accepted percent encodings in the intended brief path.
Malformed escapes, encoded separators, double encoding, encoded digits or dots,
absolute-form targets, fragments, and backslashes cannot reach the intended key.

## Trust and isolation

Client `X-Cache`, `X-Edge-*`, `X-Harper-*`, `X-Original-URL`, and `X-Rewrite-URL`
headers cannot create cache or provenance state. Response `X-Cache` is generated by
the edge. Host is not a trust signal. Cache keys use a fixed instance namespace, and
the deployment model is one isolated instance per team.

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
src/app.py          edge dispatcher and temporary brief API
src/pathing.py      raw path, cache identity, and origin identity
src/store.py        thread-safe in-memory state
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
/briefs/1%3Bprofile=memo.css -> 404 MISS
/briefs/1;profile=memo.css   -> 200 MISS
/briefs/1%3Bprofile=memo.css -> 200 HIT
```

## Current state

The raw URL, origin, and cache boundary are implemented. Docker builds successfully
and all current regression tests pass. Harper, the risk provider, public memo route,
runtime flag, full solver, and frontend remain for later phases.

See [STATUS.md](STATUS.md) for the current implementation checklist.
