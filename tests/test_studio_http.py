import http.client
import json
import threading
import time

import pytest

from aet_scaffolder.lifecycle import Workspace
from aet_scaffolder.rag_corpus import RagCorpusError
from aet_scaffolder.studio import make_server


def test_studio_session_and_real_generation(tmp_path):
    server = make_server(Workspace(tmp_path), 0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    origin = f"http://127.0.0.1:{server.server_port}"
    auth = {"Authorization": "Bearer " + server.studio_state.token}
    post = {**auth, "Origin": origin, "Content-Type": "application/json"}

    def request(method, path, headers=None, data=None):
        connection = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=5)
        try:
            connection.request(method, path, body=json.dumps(data) if data is not None else None,
                               headers=headers or {})
            response = connection.getresponse()
            return response.status, response.read()
        finally:
            connection.close()

    try:
        assert request("GET", "/")[0] == 200
        assert request("GET", "/studio.js")[0] == 200
        assert request("GET", "/api/job")[0] == 401
        assert request("GET", "/api/job", {**auth, "Host": "evil.example"})[0] == 403
        assert request("GET", "/api/capabilities", auth)[0] == 200
        config = {"name": "browser-agent", "template": "tool-agent", "provider": "mock", "provision": False}
        assert request("POST", "/api/plan", {**post, "Origin": "http://evil.example"}, config)[0] == 403
        assert request("POST", "/api/execute", post, {"approval": "fake"})[0] == 400
        status, payload = request("POST", "/api/plan", post, config)
        assert status == 200
        approval = json.loads(payload)["approval"]
        assert not (tmp_path / "browser-agent").exists()
        assert request("POST", "/api/execute", post, {"approval": approval})[0] == 200
        assert request("POST", "/api/execute", post, {"approval": approval})[0] == 400
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            status, payload = request("GET", "/api/job", auth)
            assert status == 200
            job = json.loads(payload)
            if job["status"] != "running":
                break
            time.sleep(.05)
        assert job["status"] == "passed"
        assert (tmp_path / "browser-agent" / "app" / "main.py").exists()
        assert request("POST", "/api/plan", post, config)[0] == 400
    finally:
        server.shutdown()
        server.server_close()
        thread.join(5)


def test_documents_endpoint_requires_session_and_bounds_body(tmp_path):
    server = make_server(Workspace(tmp_path), 0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    origin = f"http://127.0.0.1:{server.server_port}"
    post = {"Authorization": "Bearer " + server.studio_state.token, "Origin": origin,
            "Content-Type": "application/json"}

    def request(headers, body=b"", *, path="/api/documents", length=None):
        connection = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=5)
        try:
            connection.request("POST", path, body=body,
                               headers={**headers, "Content-Length": str(length or len(body))})
            response = connection.getresponse()
            return response.status, json.loads(response.read())
        finally:
            connection.close()

    try:
        # The body is announced but never sent, so a reply proves it was not awaited.
        assert request({**post, "Authorization": "Bearer wrong"}, length=1000)[0] == 403
        assert request({**post, "Origin": "http://evil.example"}, length=1000)[0] == 403
        assert request({**post, "Content-Type": "text/plain"}, length=1000)[0] == 415
        assert request(post, length=2_000_001)[0] == 400
        assert request(post, length=8193, path="/api/plan")[0] == 400

        body = json.dumps({"documents": [{"name": "guide.md", "text": "hello " * 2000}]}).encode()
        status, result = request(post, body)
        assert status == 200 and len(body) > 8192
        assert result["files"] == [{"name": "guide.md", "bytes": 12000}]
        assert result["sha256"] == server.studio_state.corpus.sha256

        status, result = request(post, json.dumps({"documents": [{"name": "x.pdf", "text": "t"}]}).encode())
        assert (status, result) == (400, {"error": "Only .md and .txt documents are supported"})
        assert "review a fresh plan" in request(post, b'{"documents": [], "extra": 1}')[1]["error"]
        assert request(post, b'{"documents": []}') == (
            200, {"sha256": None, "passages": 0, "bytes": 0, "files": []})
        assert server.studio_state.corpus is None
    finally:
        server.shutdown()
        server.server_close()
        thread.join(5)


def test_reloaded_page_can_read_the_held_documents(tmp_path):
    server = make_server(Workspace(tmp_path), 0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    state = server.studio_state

    def read(headers):
        connection = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=5)
        try:
            connection.request("GET", "/api/documents", headers=headers)
            response = connection.getresponse()
            return response.status, json.loads(response.read())
        finally:
            connection.close()

    auth = {"Authorization": "Bearer " + state.token}
    try:
        assert read(auth) == (200, {"sha256": None, "passages": 0, "bytes": 0, "files": []})
        held = state.set_documents([{"name": "guide.md", "text": "lantern"}])
        with pytest.raises(RagCorpusError):
            state.set_documents([{"name": "guide.pdf", "text": "rejected"}])
        plan = state.preview({"name": "rag-demo", "template": "langgraph-rag", "provider": "mock",
                              "provision": False, "documents": held["sha256"]})
        state.start(plan["approval"])
        state.worker.join(10)
        assert state.snapshot()["status"] == "passed"
        # A rejected upload and a finished job both leave the documents in place.
        assert read(auth) == (200, held)
        assert read({})[0] == 401
        assert read({**auth, "Host": "evil.example"})[0] == 403
    finally:
        server.shutdown()
        server.server_close()
        thread.join(5)
