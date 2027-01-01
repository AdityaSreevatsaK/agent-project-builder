"""Generated-app foundation tests: readiness, request IDs, and log privacy."""
import asyncio
import json
import logging
import re
from importlib import import_module
from pathlib import Path
from types import SimpleNamespace

import pytest
import uvicorn
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)
ENDPOINT = "/ask" if any(route.path == "/ask" for route in app.routes) else "/invoke"
# Lower-case letters and digits only, so tokenised or lower-cased text still matches.
CANARY = "aetcanary5e1d9c"


class _OutputAudit:
    """Keep request events and leak locations; never keep or display leaked text."""

    def __init__(self, capfd):
        self.events = []
        self._capfd = capfd
        self._log_leaks = []

    def inspect(self, record):
        try:
            text = logging.Formatter().format(record)  # Includes chained exceptions.
        except Exception:
            text = ""  # Malformed arguments; the raw fields below still reveal them.
        text += repr(vars(record))
        if record.name in ("httpx", "httpx2") and "http://testserver" in text:
            return  # The test client logs the URLs that it requests itself.
        if CANARY in text:
            self._log_leaks.append(f"{record.levelname} record from logger {record.name}")
        if record.name == "aet.request":
            self.events.append(record.getMessage())

    def assert_no_leaks(self):
        """Call before other checks on events, so a failure shows only locations."""
        output = self._capfd.readouterr()
        streams = {"stdout": output.out, "stderr": output.err}
        leaks = self._log_leaks + [name for name, text in streams.items() if CANARY in text]
        if leaks:
            pytest.fail("canary found in: " + ", ".join(leaks), pytrace=False)


@pytest.fixture
def audit(monkeypatch, capfd):
    """Inspect records from every logger and level, even ones that are not emitted."""
    output = _OutputAudit(capfd)
    monkeypatch.setattr(logging.Logger, "isEnabledFor", lambda logger, level: True)
    monkeypatch.setattr(
        logging.Logger, "callHandlers", lambda logger, record: output.inspect(record)
    )
    return output


def _break_provider(monkeypatch):
    """Make this template's model call fail with a message that repeats the prompt."""
    calls = []

    def fail(*args, **kwargs):
        calls.append(True)
        raise OSError(f"provider rejected the prompt: {CANARY}")

    monkeypatch.setenv("AET_PROVIDER", "ollama")
    # Look beside the tested package: with several generated apps installed in one
    # environment, the import system can supply another project's app.providers.
    package = Path(import_module("app").__file__).parent
    has_providers = (package / "providers.py").is_file()
    providers = import_module("app.providers") if has_providers else None
    if providers is None:  # Strands: fail inside the real agent loop.
        monkeypatch.setenv("AET_PROVIDER", "mock")
        monkeypatch.setattr("app.offline_model.OfflineModel.stream", fail)
    elif hasattr(providers, "create_llm"):  # LlamaIndex
        monkeypatch.setattr(
            providers, "create_llm", lambda settings: SimpleNamespace(complete=fail)
        )
    else:
        monkeypatch.setattr("urllib.request.urlopen", fail)
    return calls


def test_health_is_liveness_only():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_offline_provider_is_ready(monkeypatch):
    monkeypatch.setenv("AET_PROVIDER", "mock")
    result = client.get("/ready")
    assert result.status_code == 200
    assert result.json() == {"status": "ready"}


def test_invalid_provider_configuration_is_not_disclosed(monkeypatch):
    monkeypatch.setenv("AET_PROVIDER", "not-a-real-provider")
    result = client.get("/ready")
    assert result.status_code == 503
    assert "not-a-real-provider" not in result.text


def test_server_issued_request_id_and_redacted_structured_log(monkeypatch, audit):
    monkeypatch.setenv("AET_LOG_LEVEL", "INFO")
    response = client.get(
        f"/health?token={CANARY}",
        headers={"X-Request-ID": "client-controlled-id",
                 "Authorization": f"Bearer {CANARY}"},
    )
    assert response.status_code == 200
    audit.assert_no_leaks()
    identifier = response.headers["X-Request-ID"]
    assert re.fullmatch(r"[a-f0-9]{32}", identifier)
    assert identifier != "client-controlled-id"
    assert len(audit.events) == 1
    payload = json.loads(audit.events[0])
    assert payload["event"] == "request_completed"
    assert payload["request_id"] == identifier
    assert payload["route"] == "/health"
    assert payload["status_code"] == 200
    assert payload["duration_ms"] >= 0
    assert "Authorization" not in audit.events[0]


@pytest.mark.parametrize("provider_fails", [False, True])
def test_question_and_credentials_are_never_logged(monkeypatch, audit, provider_fails):
    monkeypatch.setenv("AET_PROVIDER", "mock")
    calls = _break_provider(monkeypatch) if provider_fails else []
    response = client.post(
        ENDPOINT, json={"question": f"What is the return policy? {CANARY}"},
        headers={"Authorization": f"Bearer {CANARY}", "X-Request-ID": CANARY},
    )
    assert response.status_code == (503 if provider_fails else 200)
    assert bool(calls) == provider_fails
    audit.assert_no_leaks()


def test_unknown_path_is_not_logged_verbatim(audit):
    response = client.get(f"/{CANARY}")
    assert response.status_code == 404
    audit.assert_no_leaks()
    assert json.loads(audit.events[0])["route"] == "<unmatched>"


def test_live_provider_is_locally_ready_without_paid_probe(monkeypatch):
    from app.config import Settings
    values = Settings.model_fields["provider"].annotation.__args__
    live = "bedrock" if "bedrock" in values else "ollama"
    monkeypatch.setenv("AET_PROVIDER", live)
    response = client.get("/ready")
    assert response.status_code == 200
    assert response.json() == {"status": "ready"}
    diagnostic = client.get("/provider-status")
    assert diagnostic.json() == {"provider": live, "connectivity": "not_checked"}


def test_unexpected_exception_is_sanitised(audit):
    @app.get("/__internal_test_failure")
    def crash_for_test():
        raise RuntimeError(CANARY)

    response = client.get("/__internal_test_failure")
    assert response.status_code == 500
    assert response.json() == {"detail": "Internal server error"}
    audit.assert_no_leaks()
    event = json.loads(audit.events[-1])
    assert event["event"] == "request_failed"
    assert event["exception_type"] == "RuntimeError"
    assert event["route"] == "<unmatched>"


@pytest.mark.parametrize("body", [
    '{"question":NaN}',
    '{"question":"aetcanary5e1d9c","aetcanary5e1d9c":NaN}',
    '{"question":"aetcanary5e1d9c\\ud800"}',
    '{"question":"' + "\\ud800" * 4001 + '"}',
    '{"question":["aetcanary5e1d9c"]}',
    '{"question":"aetcanary5e1d9c',
], ids=["nan", "extra_nan", "lone_surrogate", "long_surrogates", "wrong_type", "truncated"])
def test_invalid_input_is_refused_without_echoing_it(body):
    response = client.post(
        ENDPOINT, content=body, headers={"Content-Type": "application/json"}
    )
    assert response.status_code == 422
    assert CANARY not in response.text
    for error in response.json()["detail"]:
        assert set(error) == {"type", "loc", "msg"}


@pytest.mark.parametrize("length, most_chunks", [
    (None, 65), (b"1", 65), (b"invalid", 65), (b"1024000", 0),
])
def test_oversized_body_is_refused_before_it_is_read_in_full(length, most_chunks):
    chunks, sent = [], []

    async def receive():
        chunks.append(None)
        return {"type": "http.request", "body": b" " * 1024, "more_body": len(chunks) < 1000}

    async def send(message):
        sent.append(message)

    scope = {
        "type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1",
        "method": "POST", "scheme": "http", "path": ENDPOINT, "query_string": b"",
        "headers": [] if length is None else [(b"content-length", length)],
        "client": ("127.0.0.1", 50000), "server": ("127.0.0.1", 8000),
    }
    asyncio.run(app(scope, receive, send))
    assert sent[0]["status"] == 413
    assert b"".join(m.get("body", b"") for m in sent) == b'{"detail":"Request body too large"}'
    assert len(chunks) <= most_chunks


def test_uvicorn_request_lines_stay_off_after_its_logging_setup():
    uvicorn.Config(app)  # Replaces the handlers and levels of uvicorn's loggers.
    for name, level, message in (
        ("uvicorn.access", logging.INFO, '%s - "GET %s HTTP/1.1" 200'),
        ("uvicorn.error", logging.INFO, '%s - "WebSocket %s" 403'),
        ("uvicorn.error", logging.DEBUG, "%s requested %s"),
    ):
        values = ("203.0.113.9:1", "/health?token=secret")
        record = logging.LogRecord(name, level, "", 0, message, values, None)
        assert not logging.getLogger(name).filter(record)
    startup = logging.LogRecord(
        "uvicorn.error", logging.INFO, "", 0, "Application startup complete.", (), None
    )
    assert logging.getLogger("uvicorn.error").filter(startup)
