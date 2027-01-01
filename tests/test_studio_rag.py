"""RAG settings and private document ingestion shared by Studio and the CLI."""
import json
import subprocess
import sys

import pytest

from aet_scaffolder import generator, lifecycle, managed_agent
from aet_scaffolder.cli import main
from aet_scaffolder.generator import GenerationError, generate
from aet_scaffolder.lifecycle import Workspace, execute, make_plan
from aet_scaffolder.managed_agent import ManagedAgent
from aet_scaffolder.rag_corpus import RagCorpusError, ingest_directory, ingest_documents
from aet_scaffolder.studio import StudioState
from aet_scaffolder.validator import validate_project

SECRET_NAME = "zephyr-payroll.md"
SECRET_TEXT = "Quokka bonus is confidential"
DOCUMENTS = [{"name": SECRET_NAME, "text": SECRET_TEXT}]
CORPUS = ingest_documents(DOCUMENTS)


def config(**kwargs):
    return {"name": "rag-demo", "template": "langgraph-rag", "provider": "mock",
            "provision": False, **kwargs}


def test_corpus_matches_generated_ingest_command(tmp_path):
    source = tmp_path / "source"
    source.mkdir()
    samples = {
        "b guide.v2.md": "word " * 400,
        "a_notes.TXT": "\ufeffcaf\u00e9 \u0c95\u0ca8\u0ccd\u0ca8\u0ca1\r\n\r\ntab\tand \"quotes\" \\ \U0001f600",
        "edge.txt": "x" * 600 + " " + "y" * 599 + " z",
        "blank.md": " \n",
        "Mixed-Case.md": "sorts first by plain name, but not by Windows path",
        "long-" + "n" * 90 + ".md": "long name",
    }
    for name, text in samples.items():
        (source / name).write_bytes(text.encode("utf-8"))
    (source / "ignored.pdf").write_bytes(b"\xff")
    project = generate("parity", output_dir=tmp_path, template="langgraph-rag")
    subprocess.run([sys.executable, "-m", "app.ingest", "--input", str(source), "--output", "data/new.jsonl"],
                   cwd=project, check=True, capture_output=True, timeout=60)
    expected = (project / "data" / "new.jsonl").read_bytes()
    uploaded = ingest_documents([{"name": name, "text": text} for name, text in samples.items()])
    # The template sorts paths, which ignores case on Windows, so only the order may differ.
    assert sorted(uploaded.payload.encode("ascii").splitlines()) == sorted(expected.splitlines())
    assert [file.name for file in uploaded.files] == sorted(samples)
    assert ingest_directory(source) == uploaded
    assert (uploaded.passages, uploaded.bytes) == (len(expected.splitlines()), len(expected))


@pytest.mark.parametrize("documents", [
    None, [], [{"name": "a.md"}], [{"name": "a.md", "text": 1}], [{"name": "a.md", "text": "x", "path": "y"}],
    [{"name": f"{n}.md", "text": "x"} for n in range(31)],
    *([{"name": name, "text": "x"}] for name in (
        "a.pdf", "../a.md", "dir/a.md", "dir\\a.md", "C:a.md", "a\n.md", "a\x00.md", ".md", "---.md", "\ud800.md",
        "a" * 253 + ".md")),
    [{"name": "a.md", "text": "\u00e9" * 100_001}],
    [{"name": "a.md", "text": "x" * 601}],
    [{"name": "a.md", "text": "\ud800"}],
    [{"name": "a.md", "text": " \n"}],
    [{"name": "a.md", "text": "x"}, {"name": "a.txt", "text": "y"}],
    [{"name": "a.md", "text": ("x" * 600 + " ") * 201}],
    # Within every per-file limit, but escapes to more than 1 MB of JSON.
    [{"name": f"{n}.md", "text": ("\U0001f600" * 600 + " ") * 40} for n in range(5)],
])
def test_rejected_documents(documents):
    with pytest.raises(RagCorpusError):
        ingest_documents(documents)


def test_directory_refuses_symlinks(tmp_path):
    (tmp_path / "outside.txt").write_text(SECRET_TEXT, encoding="utf-8")
    source = tmp_path / "source"
    source.mkdir()
    try:
        (source / "link.md").symlink_to(tmp_path / "outside.txt")
        (tmp_path / "linked").symlink_to(source, target_is_directory=True)
    except OSError:
        pytest.skip("Symbolic links are unavailable to this account")
    for path in (source, tmp_path / "linked"):
        with pytest.raises(RagCorpusError, match="link"):
            ingest_directory(path)


@pytest.mark.parametrize(("change", "corpus", "message"), [
    *(({"rag_settings": value}, None, "must contain only top_k")
      for value in (None, {}, {"top_k": 2, "x": 1})),
    *(({"rag_settings": {"top_k": value}}, None, "must be an integer from 1 to 5")
      for value in (True, "2", 0, 6)),
    ({"template": "tool-agent", "rag_settings": {"top_k": 2}}, None, "require a RAG template"),
    ({"template": "tool-agent", "documents": CORPUS.sha256}, CORPUS, "require a RAG template"),
    ({"documents": None}, CORPUS, "do not match"),
    ({"documents": "0" * 64}, CORPUS, "do not match"),
    ({}, CORPUS, "do not match"),  # A corpus that the configuration does not name.
])
def test_plan_rejects_invalid_rag_inputs(tmp_path, change, corpus, message):
    with pytest.raises(ValueError, match=message):
        make_plan(Workspace(tmp_path), config(**change), corpus=corpus)


@pytest.mark.parametrize("template", ["langgraph-rag", "llamaindex-rag"])
def test_cli_builds_custom_corpus_and_keeps_sample(tmp_path, capsys, template):
    source = tmp_path / "source"
    source.mkdir()
    (source / SECRET_NAME).write_text(SECRET_TEXT, encoding="utf-8")
    corpus = ingest_directory(source)
    command = ["build", "rag-demo", "--workspace", str(tmp_path), "--template", template,
               "--provider", "openai", "--top-k", "4", "--documents", str(source)]
    assert main(command) == 0
    output = capsys.readouterr().out
    assert json.loads(output)["rag"] == {"top_k": 4, "corpus": {
        "files": 1, "passages": 1, "bytes": corpus.bytes, "sha256": corpus.sha256,
        "path": "data/documents.jsonl"}}
    assert "zephyr" not in output and "Quokka" not in output
    project = tmp_path / "rag-demo"
    assert not project.exists()
    assert main([*command, "--execute"]) == 0
    assert (project / "data" / "documents.jsonl").read_text(encoding="ascii") == corpus.payload
    baseline = generate("baseline", output_dir=tmp_path, template=template, provider="openai")
    sample = ("data", "knowledge.jsonl")
    assert project.joinpath(*sample).read_bytes() == baseline.joinpath(*sample).read_bytes()
    before = (baseline / ".env.example").read_text(encoding="utf-8").splitlines()
    after = (project / ".env.example").read_text(encoding="utf-8").splitlines()
    assert set(after) - set(before) == {"AET_TOP_K=4", "AET_KNOWLEDGE_PATH=data/documents.jsonl"}
    # The app's own defaults change; nothing else in it does.
    def app_files(root):
        return {path.relative_to(root).as_posix(): path.read_text(encoding="utf-8")
                for path in root.rglob("*") if path.is_file() and not path.name.startswith(".env")}

    plain, custom = app_files(baseline), app_files(project)
    expected = plain["app/config.py"].replace('"data/knowledge.jsonl"', '"data/documents.jsonl"')
    assert custom["app/config.py"] == expected.replace("top_k: int = Field(default=2,", "top_k: int = Field(default=4,")
    assert "your own documents in `data/documents.jsonl`" in custom["README.md"]
    assert "data/tenants/<tenant>/documents.jsonl" in custom["README.md"]
    assert {name for name in custom if custom[name].replace("rag-demo", "baseline").replace("rag_demo", "baseline")
            != plain.get(name)} == {"app/config.py", "README.md", "data/documents.jsonl"}
    assert validate_project(project).ok


def test_generation_fails_when_a_template_default_is_missing(tmp_path, monkeypatch):
    monkeypatch.setattr(generator, "SAMPLE_CORPUS_PATH", "data/renamed.jsonl")
    with pytest.raises(GenerationError, match="config.py does not contain the expected default"):
        generate("rag-demo", output_dir=tmp_path, template="langgraph-rag", corpus=CORPUS)
    assert list(tmp_path.iterdir()) == []


def test_generate_rejects_rag_inputs_for_other_templates(tmp_path):
    with pytest.raises(GenerationError, match="RAG template"):
        generate("tool-demo", output_dir=tmp_path, corpus=ingest_documents(DOCUMENTS))
    assert list(tmp_path.iterdir()) == []


def test_corpus_change_invalidates_approval_without_persisting_documents(tmp_path):
    state = StudioState(Workspace(tmp_path))
    try:
        def approve():
            digest = state.set_documents(DOCUMENTS)["sha256"]
            return state.preview(config(documents=digest))

        for replacement in ([{"name": "other.md", "text": "changed"}], []):
            approval = approve()["approval"]
            state.set_documents(replacement)
            with pytest.raises(ValueError, match="fresh plan"):
                state.start(approval)
        plan = approve()
        with pytest.raises(ValueError, match="do not match"):
            execute(state.workspace, plan["plan"], lambda _: None,
                    corpus=ingest_documents([{"name": SECRET_NAME, "text": "changed"}]))
        assert not (tmp_path / "rag-demo").exists()
        state.start(plan["approval"])
        state.worker.join(10)
        assert state.snapshot()["status"] == "passed"
        journal = (tmp_path / ".aet-studio" / "last-job.json").read_text(encoding="utf-8")
        for exposed in (json.dumps(plan), json.dumps(state.snapshot()), journal, repr(state.corpus)):
            assert "zephyr" not in exposed and "Quokka" not in exposed
        assert SECRET_TEXT in (tmp_path / "rag-demo" / "data" / "documents.jsonl").read_text(encoding="ascii")
        state.job["status"] = "running"
        with pytest.raises(ValueError, match="already running"):
            state.set_documents([])
        state.job["status"] = "passed"
        state.agent = object()
        with pytest.raises(ValueError, match="already running"):
            state.set_documents([])
        state.agent = None
    finally:
        state.close()
    with pytest.raises(ValueError, match="closing"):
        state.set_documents([])


def test_checks_and_agent_rely_on_the_generated_defaults(tmp_path, monkeypatch):
    launches = []

    def record(args, *, cwd, env, timeout, cancelled):
        launches.append((args, {"AET_KNOWLEDGE_PATH", "AET_TOP_K"} & set(env)))
        return 0

    monkeypatch.setattr(lifecycle, "run_owned", record)
    monkeypatch.setattr(managed_agent, "run_owned", record)
    corpus = ingest_documents(DOCUMENTS)
    workspace = Workspace(tmp_path)
    plan = make_plan(workspace, config(provision=True, documents=corpus.sha256, rag_settings={"top_k": 3}),
                     corpus=corpus)
    assert execute(workspace, plan, lambda _: None, corpus=corpus) == "passed"
    assert launches[-1][0][-3:] == ["langgraph-rag", "data/documents.jsonl", "3"]

    project = tmp_path / "rag-demo"
    interpreter = project / ".venv" / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")
    interpreter.parent.mkdir(parents=True)
    interpreter.touch()
    stat = project.stat()
    ManagedAgent(workspace, plan, (stat.st_dev, stat.st_ino)).thread.join(10)
    assert len(launches) == 6 and not any(settings for _, settings in launches)
