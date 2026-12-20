import json

import pytest

from aet_scaffolder.cli import main
from aet_scaffolder.generator import GenerationError, generate
from aet_scaffolder.lifecycle import Workspace, execute, make_plan
from aet_scaffolder.provider_settings import fields_for, parse_assignments
from aet_scaffolder.registry import capabilities, TEMPLATES
from aet_scaffolder.validator import validate_project


SAMPLES = {
    "AET_OPENAI_MODEL": "example-model",
    "AET_ANTHROPIC_MODEL": "example-model",
    "AET_BEDROCK_MODEL_ID": "example.model-v1:0",
    "AET_AWS_REGION": "us-east-1",
    "AET_AZURE_OPENAI_MODEL": "example-model",
    "AET_AZURE_OPENAI_DEPLOYMENT": "example-deployment",
    "AET_AZURE_OPENAI_ENDPOINT": "https://example.openai.azure.com",
    "AET_AZURE_OPENAI_API_VERSION": "2025-01-01-preview",
}


@pytest.mark.parametrize("template,provider", [
    (spec.name, provider) for spec in TEMPLATES.values()
    for provider in spec.providers if provider not in {"mock", "ollama"}
])
def test_every_cloud_example_contract(tmp_path, template, provider):
    settings = {f["key"]: SAMPLES[f["key"]] for f in fields_for(template, provider)}
    workspace = Workspace(tmp_path)
    config = {"name": "configured-agent", "template": template, "provider": provider,
              "provision": False, "provider_settings": settings}
    plan = make_plan(workspace, config)
    assert plan["provider_example_settings"] == settings
    assert plan["network"] == "none"
    assert execute(workspace, plan, lambda _: None) == "passed"
    project = tmp_path / config["name"]
    example = (project / ".env.example").read_text(encoding="utf-8").splitlines()
    assert all(f"{key}={value}" in example for key, value in settings.items())
    assert not (project / ".env").exists()
    assert validate_project(project).ok


@pytest.mark.parametrize("settings", [
    {"OPENAI_API_KEY": "example"},
    {"AET_ANTHROPIC_MODEL": "other-provider"},
    {"AET_OPENAI_MODEL": "model\nAET_PROVIDER=bedrock"},
    {"AET_OPENAI_MODEL": "${SECRET}"},
    {"AET_OPENAI_MODEL": "model # comment"},
    {"AET_OPENAI_MODEL": 42},
    ["not-an-object"],
])
def test_reject_invalid_or_credential_fields(tmp_path, settings):
    with pytest.raises(GenerationError):
        generate("bad-agent", output_dir=tmp_path, provider="openai", provider_settings=settings)
    assert not (tmp_path / "bad-agent").exists()


@pytest.mark.parametrize("url", [
    "http://example.com", "https://user:pass@example.com", "https://example.com/path",
    "https://example.com?query=x", "https://example.com:8443", "https://example.com#fragment",
    "https://-bad.example.com",
])
def test_reject_invalid_azure_origins(tmp_path, url):
    with pytest.raises(GenerationError):
        generate("bad-agent", output_dir=tmp_path, provider="azure-openai",
                 provider_settings={"AET_AZURE_OPENAI_ENDPOINT": url})


def test_portable_inventory_fields():
    inventory = {item["template"]: item for item in capabilities()}
    assert len(inventory["llamaindex-rag"]["provider_fields"]["azure-openai"]) == 4
    assert len(inventory["tool-agent"]["provider_fields"]["azure-openai"]) == 3
    assert inventory["tool-agent"]["provider_fields"]["mock"] == []


def test_cli_preview_and_duplicate_assignment(tmp_path, capsys):
    assert main(["build", "preview-agent", "--workspace", str(tmp_path), "--provider", "openai",
                 "--provider-setting", "AET_OPENAI_MODEL=example-model"]) == 0
    plan = json.loads(capsys.readouterr().out)
    assert plan["provider_example_settings"] == {"AET_OPENAI_MODEL": "example-model"}
    assert not (tmp_path / "preview-agent").exists()
    with pytest.raises(ValueError, match="unique"):
        parse_assignments(["AET_OPENAI_MODEL=a", "AET_OPENAI_MODEL=b"])


def test_failed_configuration_has_no_side_effects(tmp_path):
    with pytest.raises(ValueError):
        make_plan(Workspace(tmp_path), {"name": "demo-agent", "template": "tool-agent",
                  "provider": "mock", "provision": False,
                  "provider_settings": {"AET_OPENAI_MODEL": "example-model"}})
    assert not (tmp_path / "demo-agent").exists()
