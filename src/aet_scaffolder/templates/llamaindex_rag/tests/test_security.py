"""Opt-in production boundary tests, fully offline and without provider calls."""
import json

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app import foundation
from app.main import app

client = TestClient(app)
ENDPOINT = "/ask" if any(route.path == "/ask" for route in app.routes) else "/invoke"
KEY = "test-only-tenant-key-not-for-production-0123456789"


def test_hardened_requires_valid_keys(monkeypatch):
    monkeypatch.setenv("AET_SECURITY_MODE", "hardened")
    monkeypatch.delenv("AET_TENANT_KEYS_JSON", raising=False)
    assert client.get("/ready").status_code == 503
    response = client.post(ENDPOINT, json={"question": "hello"})
    assert response.status_code == 503
    assert "key" not in response.text.lower()


def test_hardened_denies_missing_and_wrong_bearer(monkeypatch):
    monkeypatch.setenv("AET_PROVIDER", "mock")
    monkeypatch.setenv("AET_SECURITY_MODE", "hardened")
    monkeypatch.setenv("AET_TENANT_KEYS_JSON", json.dumps({"alpha": KEY}))
    missing = client.post(ENDPOINT, json={"question": "hello"})
    wrong = client.post(
        ENDPOINT, json={"question": "hello"},
        headers={"Authorization": "Bearer wrong"},
    )
    assert missing.status_code == 401
    assert wrong.status_code == 401
    assert "WWW-Authenticate" in missing.headers
    assert KEY not in missing.text + wrong.text


def test_hardened_rejects_duplicate_authorization_headers(monkeypatch):
    monkeypatch.setenv("AET_PROVIDER", "mock")
    monkeypatch.setenv("AET_SECURITY_MODE", "hardened")
    monkeypatch.setenv("AET_TENANT_KEYS_JSON", json.dumps({"alpha": KEY}))
    response = client.post(
        ENDPOINT, json={"question": "hello"},
        headers=[("Authorization", "Bearer " + KEY),
                 ("Authorization", "Bearer " + KEY)],
    )
    assert response.status_code == 401
    assert KEY not in response.text


def test_hardened_rate_limit_is_per_tenant(monkeypatch, tmp_path):
    monkeypatch.setenv("AET_PROVIDER", "mock")
    monkeypatch.setenv("AET_SECURITY_MODE", "hardened")
    monkeypatch.setenv("AET_TENANT_KEYS_JSON", json.dumps({"rate_test": KEY}))
    monkeypatch.setenv("AET_TENANT_RATE_PER_MINUTE", "1")
    if ENDPOINT == "/ask":
        tenant_dir = tmp_path / "tenants" / "rate_test"
        tenant_dir.mkdir(parents=True)
        (tenant_dir / "knowledge.jsonl").write_text(
            json.dumps({"id": "rate", "text": "Returns are accepted within 30 days."}) + "\n",
            encoding="utf-8",
        )
        monkeypatch.setenv("AET_KNOWLEDGE_PATH", str(tmp_path / "knowledge.jsonl"))
    with foundation._LOCK:
        foundation._GLOBAL_REQUESTS.clear()
        foundation._TENANT_REQUESTS.clear()
        foundation._TENANT_IN_FLIGHT.clear()
        foundation._GLOBAL_DAILY_REQUESTS.clear()
        foundation._TENANT_DAILY_REQUESTS.clear()
    headers = {"Authorization": "Bearer " + KEY}
    first = client.post(ENDPOINT, json={"question": "returns"}, headers=headers)
    second = client.post(ENDPOINT, json={"question": "returns"}, headers=headers)
    assert first.status_code == 200, first.text
    assert second.status_code == 429
    assert second.headers["Retry-After"] == "60"


def test_unauthenticated_live_provider_rejects_remote_client(monkeypatch):
    from app.config import Settings
    values = Settings.model_fields["provider"].annotation.__args__
    live = "bedrock" if "bedrock" in values else "ollama"
    monkeypatch.setenv("AET_PROVIDER", live)
    monkeypatch.setenv("AET_SECURITY_MODE", "local")
    monkeypatch.setattr(foundation, "_is_loopback_client", lambda request: False)
    response = client.post(ENDPOINT, json={"question": "hello"})
    assert response.status_code == 403


def test_unknown_security_profile_fails_closed(monkeypatch):
    monkeypatch.setenv("AET_SECURITY_MODE", "unrecognised")
    monkeypatch.setenv("AET_PROVIDER", "mock")
    assert client.post(ENDPOINT, json={"question": "hello"}).status_code == 503


def test_daily_provider_request_ceiling_is_enforced(monkeypatch, tmp_path):
    monkeypatch.setenv("AET_PROVIDER", "mock")
    monkeypatch.setenv("AET_SECURITY_MODE", "hardened")
    monkeypatch.setenv("AET_TENANT_KEYS_JSON", json.dumps({"daily_test": KEY}))
    monkeypatch.setenv("AET_TENANT_DAILY_REQUEST_LIMIT", "1")
    monkeypatch.setenv("AET_TENANT_RATE_PER_MINUTE", "100")
    if ENDPOINT == "/ask":
        tenant_dir = tmp_path / "tenants" / "daily_test"
        tenant_dir.mkdir(parents=True)
        (tenant_dir / "knowledge.jsonl").write_text(
            json.dumps({"id": "daily", "text": "Returns are accepted within 30 days."}) + "\n",
            encoding="utf-8",
        )
        monkeypatch.setenv("AET_KNOWLEDGE_PATH", str(tmp_path / "knowledge.jsonl"))
    with foundation._LOCK:
        foundation._GLOBAL_REQUESTS.clear()
        foundation._TENANT_REQUESTS.clear()
        foundation._TENANT_IN_FLIGHT.clear()
        foundation._GLOBAL_DAILY_REQUESTS.clear()
        foundation._TENANT_DAILY_REQUESTS.clear()
    headers = {"Authorization": "Bearer " + KEY}
    first = client.post(ENDPOINT, json={"question": "returns"}, headers=headers)
    second = client.post(ENDPOINT, json={"question": "returns"}, headers=headers)
    assert first.status_code == 200, first.text
    assert second.status_code == 429
    assert second.headers["Retry-After"] == "86400"


@pytest.mark.parametrize("deployment", ["root_path", "mounted"])
def test_protection_does_not_depend_on_deployment_path(monkeypatch, tmp_path, deployment):
    if deployment == "root_path":
        prefixed = TestClient(app, root_path="/prefix")
    else:
        parent = FastAPI()
        parent.mount("/prefix", app)
        prefixed = TestClient(parent)
    events = []
    monkeypatch.setattr(foundation._LOGGER, "info", events.append)
    monkeypatch.setenv("AET_PROVIDER", "mock")
    monkeypatch.setenv("AET_SECURITY_MODE", "hardened")
    monkeypatch.setenv("AET_TENANT_KEYS_JSON", json.dumps({deployment: KEY}))
    monkeypatch.setenv("AET_TENANT_RATE_PER_MINUTE", "1")
    if ENDPOINT == "/ask":
        tenant_dir = tmp_path / "tenants" / deployment
        tenant_dir.mkdir(parents=True)
        (tenant_dir / "knowledge.jsonl").write_text(
            json.dumps({"id": "own", "text": "Returns are accepted within 30 days."}) + "\n",
            encoding="utf-8",
        )
        monkeypatch.setenv("AET_KNOWLEDGE_PATH", str(tmp_path / "knowledge.jsonl"))

    def post(**kwargs):
        return prefixed.post("/prefix" + ENDPOINT, json={"question": "returns"}, **kwargs)

    headers = {"Authorization": "Bearer " + KEY}
    assert post().status_code == 401
    assert post(headers=headers).status_code == 200
    assert post(headers=headers).status_code == 429

    from app.config import Settings
    values = Settings.model_fields["provider"].annotation.__args__
    monkeypatch.setenv("AET_PROVIDER", "bedrock" if "bedrock" in values else "ollama")
    monkeypatch.setenv("AET_SECURITY_MODE", "local")
    monkeypatch.setattr(foundation, "_is_loopback_client", lambda request: False)
    assert post().status_code == 403
    assert {json.loads(event)["route"] for event in events} == {ENDPOINT}


@pytest.mark.parametrize("mode", ["local", "hardened"])
def test_inference_is_refused_without_a_security_decision(monkeypatch, mode):
    monkeypatch.setenv("AET_PROVIDER", "mock")
    monkeypatch.setenv("AET_SECURITY_MODE", mode)
    monkeypatch.setenv("AET_TENANT_KEYS_JSON", json.dumps({"alpha": KEY}))
    # Simulate the middleware failing to recognise an inference request.
    monkeypatch.setattr(foundation, "_PROTECTED_PATHS", frozenset())
    assert client.post(ENDPOINT, json={"question": "returns"}).status_code == 503


def test_security_settings_only_in_a_dotenv_file_are_refused(monkeypatch, tmp_path):
    from app.config import Settings
    settings_file = tmp_path / "settings-sample.txt"
    monkeypatch.setitem(Settings.model_config, "env_file", str(settings_file))
    monkeypatch.setenv("AET_PROVIDER", "mock")
    for name in ("AET_SECURITY_MODE", "AET_TENANT_KEYS_JSON"):
        monkeypatch.delenv(name, raising=False)
    errors = []
    monkeypatch.setattr(foundation._LOGGER, "error", errors.append)

    settings_file.write_text("AET_SECURITY_MODE=local\n", encoding="utf-8")
    assert client.post(ENDPOINT, json={"question": "returns"}).status_code == 200
    assert not errors

    settings_file.write_text(
        f"AET_SECURITY_MODE=hardened\nAET_TENANT_KEYS_JSON={json.dumps({'alpha': KEY})}\n",
        encoding="utf-8",
    )
    assert client.post(ENDPOINT, json={"question": "returns"}).status_code == 503
    assert client.get("/ready").status_code == 503
    assert json.loads(errors[0])["settings"] == ["AET_SECURITY_MODE", "AET_TENANT_KEYS_JSON"]
    assert "hardened" not in "".join(errors) and KEY not in "".join(errors)

    # The process environment is authoritative once it carries the settings.
    monkeypatch.setenv("AET_SECURITY_MODE", "hardened")
    monkeypatch.setenv("AET_TENANT_KEYS_JSON", json.dumps({"alpha": KEY}))
    assert client.post(ENDPOINT, json={"question": "returns"}).status_code == 401
