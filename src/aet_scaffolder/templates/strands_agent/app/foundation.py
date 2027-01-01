"""Optional production security controls for the generated HTTP application.

Local mode preserves the offline demo. Hardened mode requires per-tenant bearer
keys and applies process-local request and concurrency limits. A trusted ingress
must still enforce TLS, distributed quotas and network isolation.

Requests are classified with the router's own matching, so a root path or a parent
mount cannot separate a request from its checks. Inference handlers additionally
depend on ``require_security_decision`` and refuse to run without one.
"""
import hmac
import ipaddress
import json
import logging
import os
import re
import traceback
from collections import deque
from dataclasses import dataclass
from pathlib import Path
from threading import Lock
from time import monotonic, perf_counter
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic_settings import DotEnvSettingsSource
from starlette.datastructures import Headers
from starlette.routing import Match
from starlette.types import ASGIApp, Message, Receive, Scope, Send

_LOGGER = logging.getLogger("aet.request")
if not _LOGGER.handlers:
    _handler = logging.StreamHandler()
    _handler.setFormatter(logging.Formatter("%(message)s"))
    _LOGGER.addHandler(_handler)
_LOGGER.propagate = False

_KNOWN_PATHS = frozenset({"/invoke", "/ask", "/health", "/ready", "/provider-status"})
_PROTECTED_PATHS = frozenset({"/invoke", "/ask"})
# Read from the process environment only; see _reject_unapplied_settings.
_SECURITY_SETTINGS = (
    "AET_SECURITY_MODE", "AET_TENANT_KEYS_JSON",
    "AET_TENANT_RATE_PER_MINUTE", "AET_GLOBAL_RATE_PER_MINUTE",
    "AET_MAX_CONCURRENT", "AET_MAX_TENANT_CONCURRENT",
    "AET_TENANT_DAILY_REQUEST_LIMIT", "AET_GLOBAL_DAILY_REQUEST_LIMIT",
)
# The longest permitted question (4000 characters) needs up to 48,000 bytes when
# every character is JSON-escaped. Raise this if you accept longer questions.
_MAX_BODY_BYTES = 64 * 1024
_BODY_TOO_LARGE = "Request body too large"
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
_TENANT_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")
_LOCK = Lock()
_GLOBAL_REQUESTS: deque[float] = deque()
_TENANT_REQUESTS: dict[str, deque[float]] = {}
_GLOBAL_DAILY_REQUESTS: deque[float] = deque()
_TENANT_DAILY_REQUESTS: dict[str, deque[float]] = {}
_TENANT_IN_FLIGHT: dict[str, int] = {}
_IN_FLIGHT = 0


@dataclass(frozen=True)
class _SecurityDecision:
    """Proof that the middleware admitted a request; no tenant in local mode."""

    tenant_id: str | None


def _positive_limit(name: str, default: int) -> int:
    try:
        value = int(os.environ.get(name, str(default)))
    except ValueError as exc:
        raise ValueError("Invalid security limit") from exc
    if not 1 <= value <= 100_000:
        raise ValueError("Invalid security limit")
    return value


def security_mode() -> str:
    mode = os.environ.get("AET_SECURITY_MODE", "local")
    if mode not in {"local", "hardened"}:
        raise ValueError("Invalid security mode")
    return mode


def _unapplied_security_settings(env_file: str | Path) -> set[str]:
    """Name security settings that a dotenv file sets but this process ignores."""
    from .config import Settings
    # The same parser as Settings, so both agree on what the file contains.
    values = DotEnvSettingsSource(Settings, env_file=env_file).env_vars
    return {
        name for name in _SECURITY_SETTINGS
        if name.lower() in values and name not in os.environ
        # An explicit local mode is already the default, so nothing is lost.
        and not (name == "AET_SECURITY_MODE" and values[name.lower()] == "local")
    }


def _reject_unapplied_settings() -> None:
    """Refuse service instead of silently ignoring security settings in a file."""
    from .config import Settings
    configured = Settings.model_config.get("env_file")
    if configured is None:
        return
    env_files = [configured] if isinstance(configured, (str, Path)) else configured
    names: set[str] = set()
    for env_file in env_files:
        # The project's own file still counts when started from another directory.
        for candidate in (Path(env_file), _PROJECT_ROOT / env_file):
            names |= _unapplied_security_settings(candidate)
    if names:
        _LOGGER.error(json.dumps({
            "event": "security_settings_not_applied",
            "settings": sorted(names),
            "action": "Set these in the process environment; the dotenv file is not used for them",
        }, separators=(",", ":")))
        raise ValueError("Security settings are not in the process environment")


def check_security_ready() -> dict[str, str]:
    """Validate production keys and limits without contacting a paid provider."""
    _reject_unapplied_settings()
    if security_mode() == "local":
        return {}
    try:
        keys = json.loads(os.environ.get("AET_TENANT_KEYS_JSON", ""))
    except (ValueError, TypeError) as exc:
        raise ValueError("Invalid tenant credentials") from exc
    if (
        not isinstance(keys, dict) or not 1 <= len(keys) <= 100
        or any(
            not isinstance(tenant, str) or not _TENANT_ID.fullmatch(tenant)
            or not isinstance(secret, str) or len(secret) < 32
            or len(secret) > 512 or not secret.isascii()
            for tenant, secret in keys.items()
        )
        or len(set(keys.values())) != len(keys)
    ):
        raise ValueError("Invalid tenant credentials")
    _positive_limit("AET_TENANT_RATE_PER_MINUTE", 30)
    _positive_limit("AET_GLOBAL_RATE_PER_MINUTE", 300)
    _positive_limit("AET_MAX_CONCURRENT", 20)
    _positive_limit("AET_MAX_TENANT_CONCURRENT", 5)
    _positive_limit("AET_GLOBAL_DAILY_REQUEST_LIMIT", 1000)
    _positive_limit("AET_TENANT_DAILY_REQUEST_LIMIT", 100)
    return keys


def tenant_knowledge_path(default_path: str, tenant: str | None) -> str:
    """Isolate RAG data by authenticated tenant; never fall back to shared data."""
    if tenant is None:
        if security_mode() != "local":
            raise ValueError("Tenant required")
        return default_path
    if not _TENANT_ID.fullmatch(tenant):
        raise ValueError("Invalid tenant")
    source = Path(default_path).expanduser()
    if not source.is_absolute():
        source = _PROJECT_ROOT / source
    root = source.parent / "tenants"
    tenant_dir = root / tenant
    target = tenant_dir / source.name
    if root.is_symlink() or tenant_dir.is_symlink() or target.is_symlink():
        raise ValueError("Unsafe tenant corpus")
    if not target.resolve().is_relative_to(root.resolve()):
        raise ValueError("Unsafe tenant corpus")
    return str(target)


def _is_loopback_client(request: Request) -> bool:
    host = request.client.host if request.client else ""
    # Starlette's in-process TestClient does not have a network peer.
    if host == "testclient" and "PYTEST_CURRENT_TEST" in os.environ:
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def _authenticate(request: Request, keys: dict[str, str]) -> str | None:
    headers = request.headers.getlist("authorization")
    # Reject duplicate credentials: intermediaries may interpret them differently.
    if len(headers) != 1:
        return None
    header = headers[0]
    if not header.startswith("Bearer ") or len(header) > 520:
        return None
    token = header[7:].encode("utf-8")
    matched = None
    for tenant, secret in keys.items():
        if hmac.compare_digest(token, secret.encode("ascii")):
            matched = tenant
    return matched


def _reserve(tenant: str) -> int:
    """Reserve one request; return retry delay in seconds (zero means accepted).

    Daily counters impose a conservative process-local ceiling on calls that
    may incur model charges. They are not token or currency budgets.
    """
    global _IN_FLIGHT
    now = monotonic()
    with _LOCK:
        while _GLOBAL_REQUESTS and _GLOBAL_REQUESTS[0] <= now - 60:
            _GLOBAL_REQUESTS.popleft()
        requests = _TENANT_REQUESTS.setdefault(tenant, deque())
        while requests and requests[0] <= now - 60:
            requests.popleft()
        while _GLOBAL_DAILY_REQUESTS and _GLOBAL_DAILY_REQUESTS[0] <= now - 86_400:
            _GLOBAL_DAILY_REQUESTS.popleft()
        daily = _TENANT_DAILY_REQUESTS.setdefault(tenant, deque())
        while daily and daily[0] <= now - 86_400:
            daily.popleft()
        if (
            len(_GLOBAL_DAILY_REQUESTS) >= _positive_limit("AET_GLOBAL_DAILY_REQUEST_LIMIT", 1000)
            or len(daily) >= _positive_limit("AET_TENANT_DAILY_REQUEST_LIMIT", 100)
        ):
            return 86_400
        if (
            len(_GLOBAL_REQUESTS) >= _positive_limit("AET_GLOBAL_RATE_PER_MINUTE", 300)
            or len(requests) >= _positive_limit("AET_TENANT_RATE_PER_MINUTE", 30)
            or _IN_FLIGHT >= _positive_limit("AET_MAX_CONCURRENT", 20)
            or _TENANT_IN_FLIGHT.get(tenant, 0)
            >= _positive_limit("AET_MAX_TENANT_CONCURRENT", 5)
        ):
            return 60
        _GLOBAL_REQUESTS.append(now)
        requests.append(now)
        _GLOBAL_DAILY_REQUESTS.append(now)
        daily.append(now)
        _IN_FLIGHT += 1
        _TENANT_IN_FLIGHT[tenant] = _TENANT_IN_FLIGHT.get(tenant, 0) + 1
        return 0


def _release(tenant: str) -> None:
    global _IN_FLIGHT
    with _LOCK:
        _IN_FLIGHT -= 1
        remaining = _TENANT_IN_FLIGHT[tenant] - 1
        if remaining:
            _TENANT_IN_FLIGHT[tenant] = remaining
        else:
            del _TENANT_IN_FLIGHT[tenant]


def _matched_route_path(app: FastAPI, request: Request) -> str | None:
    """Return the declared path of the route that the router will select.

    Comparing the raw URL path instead would miss root paths and parent mounts.
    """
    partial = None
    for route in app.routes:
        match, _ = route.matches(request.scope)
        if match is Match.FULL:
            return getattr(route, "path", None)
        if match is Match.PARTIAL and partial is None:
            partial = getattr(route, "path", None)
    return partial


async def require_security_decision(request: Request) -> str | None:
    """Return the admitted tenant, or refuse if no security decision was made.

    Every inference handler must depend on this, so that a request the middleware
    did not recognise as protected is refused instead of served.
    """
    decision = getattr(request.state, "aet_security_decision", None)
    if not isinstance(decision, _SecurityDecision):
        raise HTTPException(status_code=503, detail="Invalid service configuration")
    return decision.tenant_id


def _omits_client_details(record: logging.LogRecord) -> bool:
    """Drop uvicorn records that hold client addresses or full URLs.

    These are its access log, its WebSocket request lines and its debug output.
    """
    return not (
        record.name == "uvicorn.access" or record.levelno <= logging.DEBUG
        or str(record.msg).startswith('%s - "WebSocket')
    )


def _silence_server_request_lines() -> None:
    # Filters, unlike levels and handlers, survive uvicorn's own logging setup,
    # so this holds for every start command, with or without --no-access-log.
    for name in ("uvicorn.access", "uvicorn.error", "uvicorn.asgi"):
        logging.getLogger(name).addFilter(_omits_client_details)


class _BodyLimit:
    """Refuse an oversized body before it is held in memory.

    Bytes are counted as they arrive, because Content-Length can be absent or wrong.
    This runs inside ``request_foundation``, so refusals are authenticated, logged
    and release their concurrency slot like any other response.
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        try:
            declared = int(Headers(scope=scope).get("content-length", "0"))
        except ValueError:
            declared = 0
        if declared > _MAX_BODY_BYTES:
            refusal = JSONResponse(status_code=413, content={"detail": _BODY_TOO_LARGE})
            await refusal(scope, receive, send)
            return
        received = 0

        async def limited_receive() -> Message:
            nonlocal received
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > _MAX_BODY_BYTES:
                    # FastAPI re-raises this while reading a body, and replies with 413.
                    raise HTTPException(status_code=413, detail=_BODY_TOO_LARGE)
            return message

        await self.app(scope, limited_receive, send)


async def _invalid_request(request: Request, exc: RequestValidationError) -> JSONResponse:
    """Name the invalid field without repeating anything that the client sent.

    FastAPI's default reply echoes the input, and cannot encode NaN or lone surrogates.
    """
    details = []
    for error in exc.errors():
        location = tuple(error["loc"])
        if error["type"] == "extra_forbidden":
            location = location[:-1]  # The client chose this name.
        # Anything deeper than a top-level field can be a key that the client chose.
        detail = {"type": error["type"], "loc": location[:2], "msg": error["msg"]}
        if detail not in details:  # Many unknown fields must not make a large reply.
            details.append(detail)
    return JSONResponse(status_code=422, content={"detail": details})


def install_foundations(app: FastAPI) -> None:
    """Add sanitised logs and errors, a body limit, local-only live access and tenant controls."""
    _silence_server_request_lines()
    app.exception_handler(RequestValidationError)(_invalid_request)
    # Added first, so that it runs inside the request_foundation middleware.
    app.add_middleware(_BodyLimit)

    @app.middleware("http")
    async def request_foundation(request: Request, call_next):
        request_id = uuid4().hex
        started = perf_counter()
        exception_type = None
        stack = None
        reserved_tenant = None
        route_path = None
        # A parent application shares this state; never inherit a decision from it.
        request.state.aet_security_decision = None
        try:
            route_path = _matched_route_path(app, request)
            if route_path in _PROTECTED_PATHS:
                keys = check_security_ready()
                if security_mode() == "hardened":
                    tenant = _authenticate(request, keys)
                    if tenant is None:
                        response = JSONResponse(status_code=401, content={"detail": "Authentication required"})
                        response.headers["WWW-Authenticate"] = "Bearer"
                    else:
                        retry_after = _reserve(tenant)
                        if retry_after:
                            response = JSONResponse(status_code=429, content={"detail": "Request limit exceeded"})
                            response.headers["Retry-After"] = str(retry_after)
                        else:
                            reserved_tenant = tenant
                            request.state.tenant_id = tenant
                            request.state.aet_security_decision = _SecurityDecision(tenant)
                            response = await call_next(request)
                else:
                    # Never permit remote clients to spend live-provider capacity
                    # with the unauthenticated reference profile.
                    from .config import get_settings
                    if get_settings().provider != "mock" and not _is_loopback_client(request):
                        response = JSONResponse(status_code=403, content={"detail": "Hardened security mode required"}
                        )
                    else:
                        request.state.tenant_id = None
                        request.state.aet_security_decision = _SecurityDecision(None)
                        response = await call_next(request)
            else:
                response = await call_next(request)
        except ValueError:
            response = JSONResponse(status_code=503, content={"detail": "Invalid service configuration"})
        except Exception as exc:
            exception_type = type(exc).__name__
            if os.environ.get("AET_OPERATOR_STACK_FRAMES") == "1":
                # Frame metadata only: no SDK exception strings or source lines.
                stack = [
                    {"file": Path(frame.filename).name, "function": frame.name,
                     "line": frame.lineno}
                    for frame in traceback.extract_tb(exc.__traceback__)[-8:]
                ]
            response = JSONResponse(status_code=500, content={"detail": "Internal server error"})
        finally:
            if reserved_tenant is not None:
                _release(reserved_tenant)
        response.headers["X-Request-ID"] = request_id
        # Only fixed route names are logged, never the requested path.
        path = route_path if route_path in _KNOWN_PATHS else "<unmatched>"
        log_level = os.environ.get("AET_LOG_LEVEL", "INFO").upper()
        _LOGGER.setLevel(log_level if log_level in
                         {"DEBUG", "INFO", "WARNING", "ERROR"} else "INFO")
        event = {
            "event": "request_failed" if response.status_code >= 500 else "request_completed",
            "request_id": request_id,
            "method": request.method,
            "route": path,
            "status_code": response.status_code,
            "duration_ms": round((perf_counter() - started) * 1000, 2),
        }
        if exception_type is not None:
            event["exception_type"] = exception_type
        if stack is not None:
            event["stack_frames"] = stack
        _LOGGER.info(json.dumps(event, separators=(",", ":")))
        return response
