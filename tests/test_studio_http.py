import http.client
import json
import threading
import time

from aet_scaffolder.lifecycle import Workspace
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
