"""Shared, bounded local project lifecycle for CLI and Studio.

Only newly generated trusted templates are executed. Existing projects are never
modified or deleted by this service. A workspace must be trusted by its owner.
"""
from __future__ import annotations

import os
import platform
import subprocess
import sys
import tomllib
from importlib.resources import files
from pathlib import Path
from typing import Callable

from .generator import generate, validate_name, MODEL_PATTERN
from .interpreters import InterpreterCatalogue
from .registry import get_template
from .provider_settings import validate_settings
from .processes import StageCancelled, run_owned
from .rag_corpus import DEFAULT_TOP_K, RagCorpus, rag_environment, validate_rag_settings
from .validator import validate_project

STAGES = ("generate", "doctor", "environment", "install", "pip-check", "tests", "http-smoke")


class Workspace:
    def __init__(self, path: str | Path, *, python_paths: tuple[str, ...] = (),
                 discover_python: bool = False):
        self.root = Path(path).expanduser().resolve(strict=True)
        if not self.root.is_dir():
            raise ValueError("Workspace must be an existing directory")
        stat = self.root.stat()
        self.identity = (stat.st_dev, stat.st_ino)
        self.interpreters = InterpreterCatalogue(python_paths, discover=discover_python)

    def check(self) -> None:
        stat = self.root.stat()
        if (self.root.resolve() != self.root or not self.root.is_dir()
                or (stat.st_dev, stat.st_ino) != self.identity):
            raise ValueError("Workspace changed; restart Studio with a trusted directory")

    def target(self, name: str) -> Path:
        self.check()
        validate_name(name)
        path = self.root / name
        if path.exists() or path.is_symlink():
            raise ValueError("Destination already exists; choose a new project name")
        return path


def _plan_rag(kind: str, config: dict, corpus: RagCorpus | None) -> dict | None:
    """Validate the RAG inputs. The digest binds an approval to one exact corpus."""
    if kind != "rag":
        if "rag_settings" in config or "documents" in config or corpus is not None:
            raise ValueError("RAG settings and documents require a RAG template")
        return None
    top_k = validate_rag_settings(config["rag_settings"]) if "rag_settings" in config else DEFAULT_TOP_K
    if "documents" in config or corpus is not None:
        if corpus is None or config.get("documents") != corpus.sha256:
            raise ValueError("Documents do not match the prepared corpus; prepare them again")
    return {"top_k": top_k, "corpus": corpus.summary() if corpus is not None else None}


def make_plan(workspace: Workspace, config: dict, *, corpus: RagCorpus | None = None) -> dict:
    required = {"name", "template", "provider", "provision"}
    if not isinstance(config, dict) or not required <= set(config) or set(config) - required - {
            "interpreter_id", "model", "provider_settings", "rag_settings", "documents"}:
        raise ValueError("Expected name, template, provider and provision")
    name, template, provider, provision = (config[k] for k in ("name", "template", "provider", "provision"))
    if not all(isinstance(x, str) for x in (name, template, provider)) or type(provision) is not bool:
        raise ValueError("Invalid project configuration types")
    model = config.get("model")
    if model is not None and (provider != "ollama" or not isinstance(model, str) or not MODEL_PATTERN.fullmatch(model)):
        raise ValueError("Custom model is supported only for Ollama; use a valid model identifier")
    settings = validate_settings(template, provider, config.get("provider_settings"))
    selected = workspace.interpreters.select(config.get("interpreter_id"))
    target = workspace.target(name)
    spec = get_template(template)
    if provider not in spec.providers:
        raise ValueError("Provider is unsupported by this template")
    rag = _plan_rag(spec.kind, config, corpus)
    if platform.system() not in {"Linux", "Windows"} or sys.version_info[:2] not in {(3, 11), (3, 12)}:
        raise ValueError("Studio currently requires Windows/Linux and Python 3.11 or 3.12")
    if provision and provider != "mock":
        raise ValueError("Provisioning currently supports mock projects only; other providers are generation-only")
    manifest = tomllib.loads(files("aet_scaffolder").joinpath(
        "templates", spec.directory, "pyproject.toml").read_text(encoding="utf-8"))
    requirements = manifest["project"]
    return {
        "schema_version": 1, "config": dict(config), "destination": str(target),
        "provider_example_settings": settings,
        "rag": rag,
        "interpreter": selected["path"], "python": selected["version"],
        "interpreter_id": selected["id"],
        "security": "local", "stages": list(STAGES if provision else STAGES[:2]),
        "required_dependencies": sorted(spec.required_dependencies),
        "declared_runtime_requirements": requirements["dependencies"],
        "declared_dev_requirements": requirements.get("optional-dependencies", {}).get("dev", []),
        "expected_minimum_files": sorted(set(spec.required_files) | {".aet-template.json", "LICENSE", "NOTICE"}),
        "network": "PyPI package downloads" if provision else "none",
        "installation": "fresh venv; development dependency ranges (not a production lock)" if provision else "none",
        "inference": "mock only; no external model requests" if provision else "not executed",
    }


def _child_environment() -> dict[str, str]:
    allowed = {"PATH", "PATHEXT", "SYSTEMROOT", "WINDIR", "COMSPEC", "TEMP", "TMP",
               "HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA", "LANG", "LC_ALL"}
    result = {key: value for key, value in os.environ.items() if key.upper() in allowed}
    result.update(AET_PROVIDER="mock", AET_SECURITY_MODE="local",
                  AET_KNOWLEDGE_PATH="data/knowledge.jsonl", PYTHONNOUSERSITE="1",
                  PYTHONUTF8="1", PIP_CONFIG_FILE=os.devnull, PIP_DISABLE_PIP_VERSION_CHECK="1")
    return result


def _custom_rag_environment(config: dict) -> dict[str, str]:
    """Variables for a planned project's own RAG values; empty when it has none."""
    return rag_environment(config.get("rag_settings"), "documents" in config)


def _run(args: list[str], project: Path, stage: str, timeout: int,
         cancelled: Callable[[], bool], *, extra_env: dict[str, str] | None = None) -> None:
    # No arbitrary browser-supplied commands or inherited cloud credentials.
    # Suppress raw child output: it can contain sensitive local information.
    try:
        result = run_owned(args, cwd=project, env={**_child_environment(), **(extra_env or {})},
                           timeout=timeout, cancelled=cancelled)
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(f"{stage} timed out; inspect the project locally") from exc
    if result != 0:
        raise RuntimeError(f"{stage} failed (exit {result}); inspect the project locally")


_HTTP_PROBE = r"""
import json
import socket
import sys
import threading
import time
import urllib.request
import uvicorn

from app.main import app

sock = socket.socket()
sock.bind(("127.0.0.1", 0))
sock.listen(16)
port = sock.getsockname()[1]
server = uvicorn.Server(uvicorn.Config(app, log_level="error", access_log=False))
thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
thread.start()
try:
    deadline = time.monotonic() + 15
    while not server.started:
        if not thread.is_alive() or time.monotonic() >= deadline:
            raise RuntimeError("startup failed")
        time.sleep(.05)
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    base = f"http://127.0.0.1:{port}"
    for endpoint in ("/health", "/ready"):
        with opener.open(base + endpoint, timeout=5) as response:
            assert response.status == 200
    rag = sys.argv[1] in {"langgraph-rag", "llamaindex-rag"}
    question = "What is the sample return policy?" if rag else "order status ORD-1001"
    request = urllib.request.Request(base + ("/ask" if rag else "/invoke"),
        data=json.dumps({"question": question}).encode(), headers={"Content-Type": "application/json"})
    with opener.open(request, timeout=10) as response:
        assert response.status == 200
        data = json.load(response)
    if len(sys.argv) > 2:
        # The user's own documents need not answer the sample question.
        assert len(data["source_ids"]) <= int(sys.argv[2])
    elif rag:
        assert "returns" in data["source_ids"] and "30 days" in data["answer"]
    else:
        assert data["tool_used"] and "shipped" in data["answer"].lower()
finally:
    server.should_exit = True
    thread.join(10)
    sock.close()
    if thread.is_alive():
        raise RuntimeError("server shutdown failed")
"""


def execute(workspace: Workspace, plan: dict, emit: Callable[[dict], None],
            cancelled: Callable[[], bool] = lambda: False, *,
            corpus: RagCorpus | None = None) -> str:
    """Execute a fresh approved plan; cancellation stops owned subprocesses and checks stage boundaries."""
    if make_plan(workspace, plan["config"], corpus=corpus) != plan:
        raise ValueError("Plan changed; review again")
    config = plan["config"]
    project = Path(plan["destination"])
    interpreter = project / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    identity = None
    for stage in plan["stages"]:
        if cancelled():
            emit({"stage": stage, "status": "cancelled"})
            return "cancelled"
        workspace.check()
        if identity is not None:
            stat = project.stat()
            if project.is_symlink() or project.resolve() != project or (stat.st_dev, stat.st_ino) != identity:
                raise ValueError("Generated project changed; stopping")
        emit({"stage": stage, "status": "running"})
        try:
            if stage == "generate":
                generate(config["name"], output_dir=workspace.root, template=config["template"],
                         provider=config["provider"], model=config.get("model"),
                         provider_settings=config.get("provider_settings"),
                         rag_settings=config.get("rag_settings"), corpus=corpus)
                stat = project.stat()
                identity = (stat.st_dev, stat.st_ino)
            elif stage == "doctor":
                if not validate_project(project).ok:
                    raise RuntimeError("Project Doctor failed")
            elif stage == "environment":
                workspace.interpreters.select(plan["interpreter_id"])
                _run([plan["interpreter"], "-m", "venv", ".venv"], project, stage, 180, cancelled)
            elif stage == "install":
                _run([str(interpreter), "-m", "pip", "install", "--index-url",
                      "https://pypi.org/simple", "-e", ".[dev]"], project, stage, 600, cancelled)
            elif stage == "pip-check":
                _run([str(interpreter), "-m", "pip", "check"], project, stage, 60, cancelled)
            elif stage == "tests":
                _run([str(interpreter), "-m", "pytest", "-q"], project, stage, 420, cancelled)
            elif stage == "http-smoke":
                probe = [str(interpreter), "-c", _HTTP_PROBE, config["template"]]
                _run(probe, project, stage, 60, cancelled)
                custom = _custom_rag_environment(config)
                if custom:
                    _run([*probe, str(plan["rag"]["top_k"])], project, stage, 60, cancelled, extra_env=custom)
            else:
                raise ValueError("Unknown execution stage")
        except StageCancelled:
            emit({"stage": stage, "status": "cancelled"})
            return "cancelled"
        except (ValueError, OSError, RuntimeError):
            emit({"stage": stage, "status": "failed"})
            raise
        emit({"stage": stage, "status": "passed"})
    return "passed"
