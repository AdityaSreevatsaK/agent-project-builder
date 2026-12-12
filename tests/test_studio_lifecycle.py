import json
import sys

import pytest

from aet_scaffolder.cli import main
from aet_scaffolder.generator import generate, GenerationError
from aet_scaffolder.lifecycle import Workspace, execute, make_plan
from aet_scaffolder.registry import capabilities


def config(**kwargs):
    return {"name": "studio-demo", "template": "langgraph-rag", "provider": "mock",
            "provision": False, **kwargs}


def test_capabilities_and_cli_json(capsys):
    items = capabilities()
    assert len(items) == 4
    assert sum(len(item["providers"]) for item in items) == 23
    assert main(["list", "--json"]) == 0
    assert json.loads(capsys.readouterr().out) == items


@pytest.mark.parametrize("name", ["con", "nul", "aux", "prn", "com1", "lpt9"])
def test_portable_names(name, tmp_path):
    with pytest.raises(GenerationError, match="reserved"):
        generate(name, output_dir=tmp_path)


@pytest.mark.parametrize("template", [item["template"] for item in capabilities()])
def test_generation_plan(template, tmp_path):
    workspace = Workspace(tmp_path)
    plan = make_plan(workspace, config(template=template))
    assert not (tmp_path / "studio-demo").exists()
    events = []
    assert execute(workspace, plan, events.append) == "passed"
    assert [e["status"] for e in events] == ["running", "passed"] * 2
    assert (tmp_path / "studio-demo" / "app" / "main.py").exists()
    with pytest.raises(ValueError, match="exists"):
        execute(workspace, plan, events.append)


@pytest.mark.parametrize("change", [
    {"template": "strands-agent", "provider": "ollama"},
    {"provider": "openai", "provision": True},
    {"name": "../outside"}, {"provision": "false"}, {"extra": "command"},
])
def test_invalid_plan(tmp_path, change):
    with pytest.raises(ValueError):
        make_plan(Workspace(tmp_path), config(**change))


def test_plan_cancellation(tmp_path):
    workspace = Workspace(tmp_path)
    plan = make_plan(workspace, config())
    assert execute(workspace, plan, lambda e: None, lambda: True) == "cancelled"
    assert not (tmp_path / "studio-demo").exists()


def test_provision_commands_are_fixed(tmp_path, monkeypatch):
    from aet_scaffolder import lifecycle
    calls = []
    monkeypatch.setattr(lifecycle, "_run", lambda args, project, stage, timeout, cancelled: calls.append((args, stage)))
    workspace = Workspace(tmp_path)
    plan = make_plan(workspace, config(provision=True))
    assert execute(workspace, plan, lambda e: None) == "passed"
    assert calls[0][0] == [sys.executable, "-m", "venv", ".venv"]
    assert [c[1] for c in calls] == ["environment", "install", "pip-check", "tests", "http-smoke"]
    assert "https://pypi.org/simple" in calls[1][0]


def test_failed_stage_never_reports_pass(tmp_path, monkeypatch):
    from aet_scaffolder import lifecycle
    def fail(*args):
        raise RuntimeError("test failure")
    monkeypatch.setattr(lifecycle, "_run", fail)
    workspace = Workspace(tmp_path)
    plan = make_plan(workspace, config(provision=True))
    events = []
    with pytest.raises(RuntimeError):
        execute(workspace, plan, events.append)
    assert events[-1] == {"stage": "environment", "status": "failed"}
    assert (tmp_path / "studio-demo").is_dir()


def test_cli_preview_no_writes(tmp_path, capsys):
    assert main(["build", "preview", "--workspace", str(tmp_path)]) == 0
    assert json.loads(capsys.readouterr().out)["config"]["name"] == "preview"
    assert not (tmp_path / "preview").exists()


@pytest.mark.parametrize("template,provider", [
    (item["template"], provider)
    for item in capabilities() for provider in item["providers"]
])
def test_all_declared_configurations_generate(tmp_path, template, provider):
    workspace = Workspace(tmp_path)
    plan = make_plan(workspace, config(template=template, provider=provider))
    assert plan["network"] == "none"
    assert plan["declared_runtime_requirements"]
    assert execute(workspace, plan, lambda e: None) == "passed"
    assert f"AET_PROVIDER={provider}" in (
        tmp_path / "studio-demo" / ".env.example").read_text(encoding="utf-8")


def test_cancelled_subprocess_stage_retains_project(tmp_path, monkeypatch):
    from aet_scaffolder import lifecycle
    from aet_scaffolder.processes import StageCancelled
    def stop(*args):
        raise StageCancelled("cancelled")
    monkeypatch.setattr(lifecycle, "_run", stop)
    workspace = Workspace(tmp_path)
    plan = make_plan(workspace, config(provision=True))
    events = []
    assert execute(workspace, plan, events.append) == "cancelled"
    assert events[-1] == {"stage": "environment", "status": "cancelled"}
    assert (tmp_path / "studio-demo").is_dir()
