import os
import sys
from pathlib import Path

import pytest

from aet_scaffolder.interpreters import InterpreterCatalogue
from aet_scaffolder.lifecycle import Workspace, execute, make_plan


def config(**kw):
    return {"name": "selected-python", "template": "tool-agent", "provider": "mock",
            "provision": False, **kw}


def test_explicit_python_probe(tmp_path):
    catalogue = InterpreterCatalogue((sys.executable,))
    assert not catalogue.rejected
    assert catalogue.select()["path"] == os.path.abspath(sys.executable)
    assert catalogue.select()["version"].startswith(f"{sys.version_info.major}.{sys.version_info.minor}.")


def test_absolute_path_required():
    with pytest.raises(ValueError, match="absolute"):
        InterpreterCatalogue(("python",))


def test_unknown_browser_interpreter_rejected(tmp_path):
    workspace = Workspace(tmp_path)
    with pytest.raises(ValueError, match="Unknown interpreter"):
        make_plan(workspace, config(interpreter_id=sys.executable))
    with pytest.raises(ValueError, match="Invalid interpreter"):
        make_plan(workspace, config(interpreter_id=[]))


def test_selected_interpreter_is_used(tmp_path, monkeypatch):
    from aet_scaffolder import lifecycle
    workspace = Workspace(tmp_path)
    selected = workspace.interpreters.select()
    plan = make_plan(workspace, config(interpreter_id=selected["id"], provision=True))
    calls = []
    monkeypatch.setattr(lifecycle, "_run", lambda args, *rest: calls.append(args))
    assert execute(workspace, plan, lambda _: None) == "passed"
    assert calls[0][0] == selected["path"]


def test_ollama_model_plan_and_generation(tmp_path):
    workspace = Workspace(tmp_path)
    plan = make_plan(workspace, config(provider="ollama", model="qwen2.5:0.5b"))
    assert execute(workspace, plan, lambda _: None) == "passed"
    assert "AET_OLLAMA_MODEL=qwen2.5:0.5b" in (
        Path(plan["destination"]) / ".env.example").read_text(encoding="utf-8")
    with pytest.raises(ValueError, match="Custom model"):
        make_plan(workspace, config(name="other-agent", provider="mock", model="bad"))
