"""Local browser interface; standard library only, no frontend build required."""
from __future__ import annotations

import hmac
import json
import secrets
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib.resources import files
from urllib.parse import urlsplit

from .lifecycle import Workspace, execute, make_plan
from .registry import capabilities
from .job_store import JobStore
from .managed_agent import ManagedAgent
from .rag_corpus import MAX_REQUEST_BYTES, RagCorpus, RagCorpusError, ingest_documents
from pathlib import Path


_MAX_BODY_BYTES = 8192


def _describe_documents(corpus: RagCorpus | None) -> dict:
    """Summarise documents for the private browser session: names, but no text."""
    if corpus is None:
        return {"sha256": None, "passages": 0, "bytes": 0, "files": []}
    return {"sha256": corpus.sha256, "passages": corpus.passages, "bytes": corpus.bytes,
            "files": [{"name": item.name, "bytes": item.bytes} for item in corpus.files]}


class StudioState:
    def __init__(self, workspace: Workspace):
        self.workspace = workspace
        self.token = secrets.token_urlsafe(32)
        self.lock = threading.Lock()
        self.pending = None
        self.corpus = None
        self.store = JobStore(workspace.root)
        try:
            self.job = self.store.load()
        except BaseException:
            self.store.close()
            raise
        self.cancel = threading.Event()
        self.worker = None
        self.closed = False
        self.agent = None
        self.agent_ready = False
        self.verified_identity = None

    def _require_idle(self) -> None:
        if self.closed or self.agent is not None or (self.job and self.job["status"] == "running"):
            raise ValueError("Studio is closing or a job is already running")

    def set_documents(self, documents: object) -> dict:
        """Hold one corpus in memory only; an empty list clears it."""
        with self.lock:
            self._require_idle()
        corpus = None if documents == [] else ingest_documents(documents)
        with self.lock:
            # Ingestion ran unlocked, so a job may have started meanwhile.
            self._require_idle()
            self.corpus = corpus
            self.pending = None
        return _describe_documents(corpus)

    def documents(self) -> dict:
        """Describe the held documents, so that a reloaded page can show them."""
        with self.lock:
            corpus = self.corpus
        return _describe_documents(corpus)

    def preview(self, config: dict) -> dict:
        with self.lock:
            self._require_idle()
            # A held corpus is used only by a configuration that names it.
            corpus = self.corpus if isinstance(config, dict) and "documents" in config else None
            plan = make_plan(self.workspace, config, corpus=corpus)
            key = secrets.token_urlsafe(24)
            self.pending = (key, plan, corpus, time.monotonic() + 600)
            return {"approval": key, "plan": plan}

    def start(self, approval: str) -> dict:
        with self.lock:
            self._require_idle()
            if not self.pending or not isinstance(approval, str):
                raise ValueError("Review a fresh plan")
            key, plan, corpus, expiry = self.pending
            if approval != key or time.monotonic() > expiry:
                raise ValueError("Plan approval is invalid or expired")
            if make_plan(self.workspace, plan["config"], corpus=corpus) != plan:
                raise ValueError("Plan changed; review again")
            self.pending = None
            self.verified_identity = None
            self.cancel.clear()
            self.job = {"id": secrets.token_hex(12), "status": "running", "events": [],
                        "destination": plan["destination"], "plan": plan}
            try:
                self.store.save(self.job)
            except (ValueError, OSError):
                self.job["status"] = "failed"
                raise
            self.worker = threading.Thread(target=self._worker, args=(plan, corpus), daemon=False)
            self.worker.start()
            return self.snapshot_locked()

    def snapshot_locked(self) -> dict:
        return json.loads(json.dumps(self.job or {"status": "idle", "events": []}))

    def snapshot(self) -> dict:
        with self.lock:
            return self.snapshot_locked()

    def _worker(self, plan: dict, corpus: RagCorpus | None) -> None:
        def emit(event: dict) -> None:
            with self.lock:
                self.job["events"].append({**event, "sequence": len(self.job["events"]) + 1})
                self.store.save(self.job)
        try:
            status = execute(self.workspace, plan, emit, self.cancel.is_set, corpus=corpus)
        except (ValueError, OSError, RuntimeError) as exc:
            status = "failed"
            # No raw exceptions, child logs, credentials or filesystem details in API errors.
            message = str(exc) if isinstance(exc, RuntimeError) else "Validation or filesystem operation failed"
            with self.lock:
                self.job["error"] = message
        except Exception:
            status = "failed"
            with self.lock:
                self.job["error"] = "Unexpected execution failure"
        with self.lock:
            if status == "passed" and plan["config"]["provision"]:
                try:
                    stat = Path(plan["destination"]).stat()
                    self.verified_identity = (stat.st_dev, stat.st_ino)
                except OSError:
                    status = "failed"
            self.job["status"] = status
            try:
                self.store.save(self.job)
            except (ValueError, OSError):
                self.job["status"] = "failed"
                self.job["error"] = "Could not persist final job status"
                self.verified_identity = None

    def agent_status(self) -> dict:
        with self.lock:
            return self._agent_status()

    def _agent_status(self) -> dict:
        if self.agent is None:
            return {"status": "stopped", "can_start": not self.closed and self.verified_identity is not None}
        status = "ended" if self.agent.ended.is_set() else ("running" if self.agent_ready else "starting")
        return {"status": status, "can_start": False, "endpoint": self.agent.endpoint,
                "max_question_length": self.agent.limit}

    def launch_agent(self) -> dict:
        with self.lock:
            if self.closed or self.agent is not None or self.verified_identity is None or self.job["status"] != "passed":
                raise ValueError("Build and verify a new mock project in this session first")
            agent = self.agent = ManagedAgent(self.workspace, self.job["plan"], self.verified_identity)
            self.agent_ready = False
            self.pending = None
        try:
            agent.await_ready()
            with self.lock:
                if self.agent is not agent or self.closed or agent.cancel.is_set():
                    raise ValueError("Agent startup cancelled")
                self.agent_ready = True
                return self._agent_status()
        except (ValueError, OSError, RuntimeError):
            agent.stop()
            with self.lock:
                if self.agent is agent:
                    self.agent = None
                    self.agent_ready = False
            raise

    def ask_agent(self, question: str) -> dict:
        with self.lock:
            if not self.agent_ready or self.agent is None or self.closed:
                raise ValueError("Start a verified mock agent first")
            agent = self.agent
        return agent.ask(question)

    def stop_agent(self) -> dict:
        with self.lock:
            agent = self.agent
            self.agent_ready = False
        if agent is not None:
            agent.stop()
        with self.lock:
            if self.agent is agent:
                self.agent = None
            return self._agent_status()

    def close(self) -> None:
        with self.lock:
            self.closed = True
            self.cancel.set()
            worker = self.worker
        if worker is not None:
            worker.join()
        try:
            self.stop_agent()
        finally:
            self.store.close()

    def request_cancel(self) -> dict:
        with self.lock:
            if not self.closed and self.job and self.job["status"] == "running":
                self.cancel.set()
                self.job["cancel_requested"] = True
                self.store.save(self.job)
            return self.snapshot_locked()


def make_server(workspace: Workspace, port: int = 8765) -> ThreadingHTTPServer:
    state = StudioState(workspace)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            # Request headers/paths are deliberately not logged.
            pass

        def _reply(self, status: int, content: bytes, kind: str = "application/json") -> None:
            self.send_response(status)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(content)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Content-Security-Policy",
                             "default-src 'none'; script-src 'self'; style-src 'self'; "
                             "connect-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'")
            self.end_headers()
            self.wfile.write(content)

        def _json(self, status: int, data: dict) -> None:
            self._reply(status, json.dumps(data).encode())

        def _origin(self) -> str:
            return f"http://127.0.0.1:{self.server.server_port}"

        def _host(self) -> bool:
            return self.headers.get_all("Host") == [self._origin().removeprefix("http://")]

        def _authenticated(self) -> bool:
            values = self.headers.get_all("Authorization") or []
            return len(values) == 1 and hmac.compare_digest(
                values[0].encode("utf-8"), ("Bearer " + state.token).encode("utf-8"))

        def do_GET(self) -> None:
            if not self._host():
                self._json(403, {"error": "Invalid host"})
                return
            path = urlsplit(self.path).path
            assets = {"/": ("studio.html", "text/html; charset=utf-8"),
                      "/studio.js": ("studio.js", "text/javascript; charset=utf-8"),
                      "/studio.css": ("studio.css", "text/css; charset=utf-8")}
            if path in assets:
                filename, kind = assets[path]
                self._reply(200, files("aet_scaffolder").joinpath("studio_assets", filename).read_bytes(), kind)
                return
            if not self._authenticated():
                self._json(401, {"error": "Studio session required"})
                return
            if path == "/api/capabilities":
                self._json(200, {"templates": capabilities(), "workspace": str(state.workspace.root),
                                 "interpreters": state.workspace.interpreters.public(),
                                 "default_interpreter": state.workspace.interpreters.default,
                                 "rejected_interpreters": state.workspace.interpreters.rejected})
            elif path == "/api/job":
                self._json(200, state.snapshot())
            elif path == "/api/agent":
                self._json(200, state.agent_status())
            elif path == "/api/documents":
                self._json(200, state.documents())
            else:
                self._json(404, {"error": "Unknown endpoint"})

        def do_POST(self) -> None:
            if (not self._host() or self.headers.get_all("Origin") != [self._origin()]
                    or not self._authenticated()):
                self._json(403, {"error": "Invalid Studio session or origin"})
                return
            if (self.headers.get_all("Content-Type") != ["application/json"]
                    or self.headers.get_all("Transfer-Encoding")):
                self._json(415, {"error": "JSON request required"})
                return
            try:
                path = urlsplit(self.path).path
                limit = MAX_REQUEST_BYTES if path == "/api/documents" else _MAX_BODY_BYTES
                lengths = self.headers.get_all("Content-Length") or []
                if len(lengths) != 1 or not 0 < int(lengths[0]) <= limit:
                    raise ValueError("Invalid request length")
                data = json.loads(self.rfile.read(int(lengths[0])))
                if path == "/api/plan":
                    result = state.preview(data)
                elif path == "/api/documents" and isinstance(data, dict) and set(data) == {"documents"}:
                    result = state.set_documents(data["documents"])
                elif path == "/api/execute" and isinstance(data, dict) and set(data) == {"approval"}:
                    result = state.start(data["approval"])
                elif path == "/api/cancel" and data == {}:
                    result = state.request_cancel()
                elif path == "/api/agent/start" and data == {}:
                    result = state.launch_agent()
                elif path == "/api/agent/stop" and data == {}:
                    result = state.stop_agent()
                elif path == "/api/agent/ask" and isinstance(data, dict) and set(data) == {"question"}:
                    result = state.ask_agent(data["question"])
                else:
                    raise ValueError("Unknown operation or invalid request")
                self._json(200, result)
            except RagCorpusError as exc:
                self._json(400, {"error": str(exc)})
            except (ValueError, OSError, TypeError, RuntimeError):
                self._json(400, {"error": "Invalid configuration, destination, or approval; review a fresh plan"})

    class Server(ThreadingHTTPServer):
        daemon_threads = True

        def get_request(self):
            connection, address = super().get_request()
            connection.settimeout(10)
            return connection, address

        def server_close(self):
            super().server_close()
            state.close()

    try:
        server = Server(("127.0.0.1", port), Handler)
    except BaseException:
        state.close()
        raise
    server.studio_state = state
    return server


def serve(workspace: str, port: int = 8765, *, open_browser: bool = True,
          python_paths: tuple[str, ...] = (), discover_python: bool = False) -> None:
    if not 0 <= port <= 65535:
        raise ValueError("Invalid port")
    with make_server(Workspace(workspace, python_paths=python_paths,
                               discover_python=discover_python), port) as server:
        url = f"http://127.0.0.1:{server.server_port}/#{server.studio_state.token}"
        print("Open this private Studio URL in your browser:", url, flush=True)
        if open_browser:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            server.studio_state.request_cancel()
            print("Studio closing; cancelling owned subprocesses and retaining project files.", flush=True)
