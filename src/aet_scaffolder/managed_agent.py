"""Bounded, authenticated mock-agent session using the generated project's venv."""
from __future__ import annotations

import http.client
import json
import os
import secrets
import tempfile
import threading
import time
from pathlib import Path

from .lifecycle import Workspace, _child_environment, _custom_rag_environment
from .processes import StageCancelled, run_owned
from .registry import get_template
from .validator import validate_project


# The child binds its own port before publishing readiness, eliminating a
# port reservation race. All HTTP paths require a session-specific bearer key.
_CHILD = r"""
import hmac
import os
import socket
import sys
from pathlib import Path
import uvicorn
from app.main import app

token = ("Bearer " + os.environ.pop("AET_STUDIO_AGENT_TOKEN")).encode()
async def protected(scope, receive, send):
    if scope["type"] == "http":
        auth = [v for k,v in scope["headers"] if k == b"authorization"]
        if len(auth) != 1 or not hmac.compare_digest(auth[0], token):
            await send({"type":"http.response.start","status":401,"headers":[]})
            await send({"type":"http.response.body","body":b""})
            return
    await app(scope, receive, send)

sock = socket.socket()
sock.bind(("127.0.0.1", 0))
sock.listen(16)
port_file = Path(sys.argv[1])
ready_file = port_file.with_suffix(".tmp")
ready_file.write_text(str(sock.getsockname()[1]), encoding="ascii")
os.replace(ready_file, port_file)
uvicorn.Server(uvicorn.Config(protected, log_level="error", access_log=False,
                              proxy_headers=False, lifespan="on")).run(sockets=[sock])
"""


class ManagedAgent:
    def __init__(self, workspace: Workspace, plan: dict, identity: tuple):
        workspace.check()
        config = plan["config"]
        if config["provider"] != "mock" or not config["provision"]:
            raise ValueError("A verified mock project is required")
        project = workspace.root / config["name"]
        stat = project.stat()
        if (str(project) != plan["destination"] or project.resolve() != project
                or (stat.st_dev, stat.st_ino) != identity or not validate_project(project).ok):
            raise ValueError("Generated project changed; build a fresh project")
        interpreter = project / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        if not interpreter.is_file() or (project / ".venv").is_symlink():
            raise ValueError("Project environment is unavailable")
        self.project = project
        self.rag_environment = _custom_rag_environment(config)
        self.endpoint = get_template(config["template"]).endpoint
        self.limit = 1000 if config["template"] == "strands-agent" else 2000
        self.token = secrets.token_urlsafe(32)
        self.cancel = threading.Event()
        self.ready = threading.Event()
        self.ended = threading.Event()
        self.query_lock = threading.Lock()
        self.port = None
        self.error = None
        self.thread = threading.Thread(target=self._run, args=(interpreter,), daemon=False)
        self.thread.start()

    def _run(self, interpreter: Path) -> None:
        try:
            with tempfile.TemporaryDirectory(prefix="aet-session-") as directory:
                port_file = Path(directory) / "port"
                env = {**_child_environment(), **self.rag_environment}
                env["AET_STUDIO_AGENT_TOKEN"] = self.token
                def stopping():
                    if not self.ready.is_set() and port_file.is_file():
                        try:
                            port = int(port_file.read_text(encoding="ascii"))
                            if 1 <= port <= 65535:
                                self.port = port
                                self.ready.set()
                        except (OSError, ValueError):
                            pass
                    return self.cancel.is_set()
                code = run_owned([str(interpreter), "-c", _CHILD, str(port_file)],
                                 cwd=self.project, env=env, timeout=1800, cancelled=stopping)
                if code != 0:
                    self.error = "Agent process exited unexpectedly"
        except StageCancelled:
            pass
        except Exception:
            self.error = "Agent process failed or reached its session limit"
        finally:
            self.ended.set()

    def _request(self, endpoint: str, question: str | None = None) -> dict:
        if not self.port or self.ended.is_set():
            raise ValueError("Agent is not running")
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        try:
            headers = {"Authorization": "Bearer " + self.token}
            body = None
            if question is not None:
                headers["Content-Type"] = "application/json"
                body = json.dumps({"question": question})
            connection.request("GET" if body is None else "POST", endpoint, body, headers)
            response = connection.getresponse()
            payload = response.read(65537)
            if response.status != 200 or len(payload) > 65536:
                raise ValueError("Agent request failed")
            result = json.loads(payload)
            if not isinstance(result, dict):
                raise ValueError("Invalid agent response")
            return result
        finally:
            connection.close()

    def await_ready(self) -> None:
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline and not self.ended.is_set() and not self.cancel.is_set():
            if self.ready.wait(.1):
                try:
                    if (self._request("/health").get("status") == "ok"
                            and self._request("/ready").get("status") == "ready"
                            and self._request("/provider-status").get("provider") == "mock"):
                        return
                except (OSError, ValueError, http.client.HTTPException):
                    pass
            time.sleep(.1)
        raise ValueError("Mock agent did not become ready")

    def ask(self, question: str) -> dict:
        if not isinstance(question, str) or not question.strip() or len(question) > self.limit:
            raise ValueError("Question is empty or too long")
        if not self.query_lock.acquire(blocking=False):
            raise ValueError("Another question is running")
        try:
            result = self._request(self.endpoint, question)
            if not isinstance(result.get("answer"), str):
                raise ValueError("Invalid agent answer")
            # Do not persist user questions or raw logs.
            return {k: result[k] for k in ("answer", "tool_used", "source_ids", "provider") if k in result}
        except (OSError, http.client.HTTPException) as exc:
            raise ValueError("Agent request failed; stop and restart the session") from exc
        finally:
            self.query_lock.release()

    def stop(self) -> None:
        self.cancel.set()
        self.thread.join(15)
        if self.thread.is_alive():
            raise RuntimeError("Agent shutdown not confirmed")
