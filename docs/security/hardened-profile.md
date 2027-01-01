# Hardened deployment profile (opt-in)

**Default:** local/reference. **Alternative:** `AET_SECURITY_MODE=hardened` with explicitly provisioned tenant credentials. This profile is a security extension, not production certification.

## Required operator setup

1. Generate independent random bearer tokens with at least 32 ASCII characters and store them in a secret manager. Inject `AET_TENANT_KEYS_JSON` as a process environment variable, e.g. a JSON mapping from tenant ID to token. Never commit or print tokens, or put them in `.env`.
   - `AET_SECURITY_MODE`, `AET_TENANT_KEYS_JSON` and the limits in step 4 are read from the **process environment only**, never from `.env`. If one is present in the project's `.env` and missing from the process environment, `POST /invoke`, `POST /ask` and `GET /ready` return 503, and a `security_settings_not_applied` log event names the setting without its value. The exception is an explicit `AET_SECURITY_MODE=local`, which is already the default. When both are set, the process environment wins.
2. Set `AET_SECURITY_MODE=hardened`. Every `POST /invoke` and `POST /ask` requires a matching `Authorization: Bearer <token>` header. No token or an invalid token returns 401. Invalid server-side key configuration returns 503.
3. For RAG, create one directory and corpus file per tenant: `data/tenants/<tenant>/knowledge.jsonl` by default, or `documents.jsonl` in that directory for a project built with your own documents. The application does not create them. If `AET_KNOWLEDGE_PATH` is changed, put the `tenants` directory beside the configured file and give each tenant's corpus the same filename. For example, `AET_KNOWLEDGE_PATH=corpora/policies.jsonl` requires `corpora/tenants/<tenant>/policies.jsonl`. Tenant IDs are validated; symlinks and paths escaping the tenant root are rejected. Missing tenant corpus returns 503, never shared documents.
4. Configure `AET_TENANT_RATE_PER_MINUTE` (default 30), `AET_GLOBAL_RATE_PER_MINUTE` (300), `AET_MAX_CONCURRENT` (20), `AET_MAX_TENANT_CONCURRENT` (5). Add `AET_TENANT_DAILY_REQUEST_LIMIT` (default 100) and `AET_GLOBAL_DAILY_REQUEST_LIMIT` (1000) to cap request attempts during any rolling 24-hour period. These limits are process-local and return 429 when exceeded.
5. Put the service behind a reviewed TLS ingress with trusted proxy configuration, a distributed gateway rate limiter, network egress restrictions, cloud-provider quotas/billing alerts, secret rotation and operational monitoring. Do not use the local-profile IP guard as a substitute for these controls.

## Health and diagnostics

`GET /health` is liveness. `GET /ready` validates local configuration and, for RAG, the tenant corpora. A 200 response does **not** mean the cloud provider can be reached. `GET /provider-status` reports `{"provider":"...","connectivity":"not_checked"}`; it makes no paid inference request. Provider availability requires separately authorised tests.

Request logs contain server-generated IDs, fixed route names, status and duration, but no bodies, credentials, query strings, client addresses, exception messages or arbitrary paths. Uvicorn's own access log is switched off, because it records client addresses and query strings; if you need those, collect them at the ingress. Set `AET_OPERATOR_STACK_FRAMES=1` only on a protected operator log channel to include sanitised frame metadata without SDK exception messages.

## Enforcement and existing projects

Requests are classified by the route that the application's router selects, not by the URL text. The same authentication, limits and local-profile remote-client check therefore apply with no prefix, with an ASGI root path and when the app is mounted in a parent application. Inference handlers also depend on `require_security_decision` and return 503 if no decision was recorded for the request. Add that dependency to any inference route you create, and add the route's path to `_PROTECTED_PATHS`.

Generated projects are standalone copies and do not update themselves. Projects generated before this change should adopt the current `app/foundation.py`, and add the `require_security_decision` dependency to their `/invoke` or `/ask` handler in `app/main.py`.

Request bodies over 64 KiB are rejected with 413. This happens after authentication, so a request without a valid token gets 401, and a rejected request counts towards the tenant's limits.

## Limits and threat model

- Bearer keys are a simple tenant authentication boundary, not an SSO or fine-grained authorisation system. Do not assign one key to multiple tenants.
- Per-process request counters (including daily ceilings) are **not** distributed quotas, cost budgets or token-based limits. They reset on process restart. Enforce monetary budgets and provider-side quotas outside AET. Use a central gateway and provider-side quotas for multi-worker or multi-replica deployments.
- Local-profile remote-client rejection is based on the ASGI peer address. A reverse proxy can make remote callers appear local. Never expose live inference through an untrusted loopback proxy.
- Retrieved text remains untrusted, including fake system prompts and exfiltration instructions. These starters do not give retrieved text privileged tools, but cannot guarantee model compliance. Human review and model-level adversarial testing remain necessary.
- Use immutable dependency locks and digest-pinned production images before deploying. The default Dockerfile remains a localhost development reference.
