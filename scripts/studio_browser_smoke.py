"""Actual Chromium workflow against the local Studio server (no model calls)."""
from __future__ import annotations

import json
import argparse
import tempfile
import threading
from importlib.resources import files
from pathlib import Path

from aet_scaffolder.lifecycle import Workspace
from aet_scaffolder.studio import make_server

# Each of the two managed builds. Both, plus every other wait here, must fit the
# 20-minute CI step so that a slow build fails with a clear assertion.
BUILD_TIMEOUT_MS = 300_000
RAG_DOCUMENTS = [
    {"name": "lantern-archive.md", "mimeType": "text/markdown",
     "buffer": b"# Archive\n\nThe cobalt lantern archive opens every Thursday at 14:00.\n"},
    {"name": "parking.txt", "mimeType": "text/plain",
     "buffer": b"Fictional visitor parking is beside the north gate.\n"},
]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--managed", action="store_true", help="Also provision and interact with a real mock agent")
    args = parser.parse_args()
    from playwright.sync_api import expect, sync_playwright

    with tempfile.TemporaryDirectory(prefix="aet-browser-") as temp:
        root = Path(temp)
        server = make_server(Workspace(root), 0)
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            origin = f"http://127.0.0.1:{server.server_port}"
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    page = browser.new_page(accept_downloads=True)
                    page.goto(origin + "/#" + server.studio_state.token)
                    expect(page.locator("#review")).to_be_enabled()
                    expect(page.locator("#interpreter option")).not_to_have_count(0)
                    page.locator("#framework").select_option("AWS Strands")
                    expect(page.locator("#template")).to_have_value("strands-agent")
                    expect(page.locator("#provider option[value=ollama]")).to_have_count(0)
                    page.locator("#framework").select_option("LangGraph")
                    page.locator("#template").select_option("tool-agent")
                    expect(page.locator("#rag-settings")).to_be_hidden()
                    page.locator("#provider").select_option("ollama")
                    expect(page.locator("#provision")).to_be_disabled()
                    expect(page.locator("#model")).to_be_visible()
                    page.locator("#model").fill("qwen2.5:0.5b")
                    page.locator("#name").fill("browser-ollama")
                    page.locator("#review").click()
                    expect(page.locator("#plan")).to_contain_text("qwen2.5:0.5b")
                    expect(page.locator("#execute")).to_be_disabled()
                    assert not (root / "browser-ollama").exists()
                    with page.expect_download() as info:
                        page.locator("#export").click()
                    exported = root / "exported.json"
                    info.value.save_as(exported)
                    portable = json.loads(exported.read_text(encoding="utf-8"))
                    assert portable["model"] == "qwen2.5:0.5b"
                    assert "interpreter_id" not in portable
                    page.locator("#name").fill("changed-agent")
                    expect(page.locator("#plan-section")).to_be_hidden()
                    page.locator("#import").set_input_files(str(exported))
                    expect(page.locator("#name")).to_have_value("browser-ollama")
                    expect(page.locator("#model")).to_have_value("qwen2.5:0.5b")
                    page.locator("#review").click()
                    expect(page.locator("#plan")).to_contain_text("browser-ollama")
                    page.locator("#consent").check()
                    page.locator("#execute").click()
                    expect(page.locator("#status")).to_contain_text("passed", timeout=15000)
                    assert (root / "browser-ollama" / "app" / "main.py").is_file()
                    page.reload()
                    expect(page.locator("#status")).to_contain_text("passed")
                    # No active provider is called; this is source generation only.
                    assert "AET_OLLAMA_MODEL=qwen2.5:0.5b" in (
                        root / "browser-ollama" / ".env.example").read_text(encoding="utf-8")
                    assert page.request.get(origin + "/api/job").status == 401
                    expect(page.locator("#agent-start")).to_be_disabled()
                    expect(page.locator("#review")).to_be_enabled()
                    page.locator("#framework").select_option("LlamaIndex")
                    page.locator("#provider").select_option("azure-openai")
                    expect(page.locator("#provider-fields input")).to_have_count(4)
                    page.locator("#setting-AET_AZURE_OPENAI_MODEL").fill("example-model")
                    page.locator("#setting-AET_AZURE_OPENAI_DEPLOYMENT").fill("example-deployment")
                    page.locator("#setting-AET_AZURE_OPENAI_ENDPOINT").fill("https://example.openai.azure.com")
                    page.locator("#setting-AET_AZURE_OPENAI_API_VERSION").fill("2025-01-01-preview")
                    page.locator("#name").fill("browser-cloud")
                    page.locator("#review").click()
                    expect(page.locator("#plan")).to_contain_text("example-deployment")
                    expect(page.locator("#execute")).to_be_disabled()
                    with page.expect_download() as cloud_export:
                        page.locator("#export").click()
                    cloud_config = root / "cloud.json"
                    cloud_export.value.save_as(cloud_config)
                    assert json.loads(cloud_config.read_text(encoding="utf-8"))["provider_settings"]["AET_AZURE_OPENAI_MODEL"] == "example-model"
                    page.locator("#provider").select_option("mock")
                    expect(page.locator("#provider-fields input")).to_have_count(0)
                    expect(page.locator("#plan-section")).to_be_hidden()
                    page.locator("#import").set_input_files(str(cloud_config))
                    expect(page.locator("#setting-AET_AZURE_OPENAI_MODEL")).to_have_value("example-model")
                    page.locator("#review").click()
                    expect(page.locator("#plan")).to_contain_text("example-deployment")
                    page.locator("#consent").check()
                    page.locator("#execute").click()
                    expect(page.locator("#status")).to_contain_text("browser-cloud", timeout=15000)
                    expect(page.locator("#status")).to_contain_text("passed", timeout=15000)
                    assert "AET_AZURE_OPENAI_MODEL=example-model" in (
                        root / "browser-cloud" / ".env.example").read_text(encoding="utf-8")
                    assert not (root / "browser-cloud" / ".env").exists()
                    expect(page.locator("#agent-start")).to_be_disabled()
                    # RAG settings and documents: reviewed without content, never exported.
                    page.locator("#framework").select_option("LangGraph")
                    page.locator("#template").select_option("langgraph-rag")
                    page.locator("#provider").select_option("mock")
                    page.locator("#provision").uncheck()
                    page.locator("#name").fill("browser-rag")
                    page.locator("#top-k").fill("3")
                    expect(page.locator("#documents-status")).to_contain_text("bundled sample")
                    expect(page.locator("#documents-help")).to_contain_text("about 120 KB of ordinary text")
                    expect(page.locator("#documents")).to_be_enabled()
                    page.locator("#documents").set_input_files(RAG_DOCUMENTS)
                    expect(page.locator("#documents-status")).to_contain_text("lantern-archive.md")
                    page.locator("#review").click()
                    expect(page.locator("#plan")).to_contain_text("data/documents.jsonl")
                    expect(page.locator("#plan")).not_to_contain_text("cobalt")
                    expect(page.locator("#plan")).not_to_contain_text("lantern-archive")
                    with page.expect_download() as rag_export:
                        page.locator("#export").click()
                    rag_config = root / "rag.json"
                    rag_export.value.save_as(rag_config)
                    portable = json.loads(rag_config.read_text(encoding="utf-8"))
                    assert portable["rag_settings"] == {"top_k": 3}
                    assert "documents" not in portable
                    page.locator("#documents-remove").click()
                    expect(page.locator("#documents-status")).to_contain_text("bundled sample")
                    expect(page.locator("#plan-section")).to_be_hidden()
                    page.locator("#top-k").fill("1")
                    page.locator("#import").set_input_files(str(rag_config))
                    expect(page.locator("#top-k")).to_have_value("3")
                    expect(page.locator("#documents")).to_be_enabled()
                    page.locator("#documents").set_input_files(RAG_DOCUMENTS)
                    expect(page.locator("#documents-status")).to_contain_text("parking.txt")
                    page.locator("#review").click()
                    expect(page.locator("#plan")).to_contain_text("data/documents.jsonl")
                    page.locator("#consent").check()
                    page.locator("#execute").click()
                    expect(page.locator("#status")).to_contain_text("browser-rag", timeout=15000)
                    expect(page.locator("#status")).to_contain_text("passed", timeout=15000)
                    data = root / "browser-rag" / "data"
                    assert "cobalt lantern" in (data / "documents.jsonl").read_text(encoding="utf-8")
                    assert (data / "knowledge.jsonl").read_text(encoding="utf-8") == files(
                        "aet_scaffolder").joinpath("templates", "langgraph_rag", "data",
                                                   "knowledge.jsonl").read_text(encoding="utf-8")
                    example = (root / "browser-rag" / ".env.example").read_text(encoding="utf-8")
                    assert "AET_TOP_K=3" in example
                    assert "AET_KNOWLEDGE_PATH=data/documents.jsonl" in example
                    # The server still holds the documents, so a reloaded page must show and use them.
                    page.reload()
                    expect(page.locator("#status")).to_contain_text("browser-rag")
                    page.locator("#framework").select_option("LangGraph")
                    page.locator("#template").select_option("langgraph-rag")
                    expect(page.locator("#documents-status")).to_contain_text("lantern-archive.md")
                    page.locator("#name").fill("browser-reloaded")
                    page.locator("#review").click()
                    expect(page.locator("#plan")).to_contain_text("data/documents.jsonl")
                    page.locator("#documents-remove").click()
                    expect(page.locator("#documents-status")).to_contain_text("bundled sample")
                    if args.managed:
                        page.locator("#framework").select_option("LangGraph")
                        page.locator("#template").select_option("tool-agent")
                        page.locator("#provider").select_option("mock")
                        page.locator("#name").fill("browser-managed")
                        page.locator("#provision").check()
                        page.locator("#review").click()
                        expect(page.locator("#plan")).to_contain_text("browser-managed")
                        page.locator("#consent").check()
                        page.locator("#execute").click()
                        expect(page.locator("#status")).to_contain_text("browser-managed", timeout=15000)
                        expect(page.locator("#status")).to_contain_text("passed", timeout=BUILD_TIMEOUT_MS)
                        expect(page.locator("#agent-start")).to_be_enabled()
                        page.locator("#agent-start").click()
                        expect(page.locator("#agent-status")).to_have_text("running", timeout=40000)
                        page.locator("#question").fill("order status ORD-1001")
                        page.locator("#ask").click()
                        expect(page.locator("#answer")).to_contain_text("shipped", timeout=15000)
                        # The generated HTTP server itself requires a private key.
                        agent = server.studio_state.agent
                        assert page.request.get(f"http://127.0.0.1:{agent.port}/health").status == 401
                        assert page.request.post(origin + "/api/agent/ask", data={"question": "test"}).status == 403
                        page.locator("#agent-stop").click()
                        expect(page.locator("#agent-status")).to_have_text("stopped")
                        assert agent.ended.is_set()
                        # The managed RAG agent must answer from the uploaded documents.
                        page.locator("#template").select_option("langgraph-rag")
                        page.locator("#name").fill("managed-rag")
                        page.locator("#provision").check()
                        expect(page.locator("#documents")).to_be_enabled()
                        page.locator("#documents").set_input_files(RAG_DOCUMENTS)
                        expect(page.locator("#review")).to_be_enabled()
                        expect(page.locator("#documents-status")).to_contain_text("lantern-archive.md")
                        page.locator("#review").click()
                        expect(page.locator("#plan")).to_contain_text("managed-rag")
                        page.locator("#consent").check()
                        page.locator("#execute").click()
                        expect(page.locator("#status")).to_contain_text("managed-rag", timeout=15000)
                        expect(page.locator("#status")).to_contain_text("passed", timeout=BUILD_TIMEOUT_MS)
                        expect(page.locator("#agent-start")).to_be_enabled()
                        page.locator("#agent-start").click()
                        expect(page.locator("#agent-status")).to_have_text("running", timeout=40000)
                        page.locator("#question").fill("When does the cobalt lantern archive open?")
                        page.locator("#ask").click()
                        expect(page.locator("#answer")).to_contain_text("Thursday at 14:00", timeout=15000)
                        page.locator("#agent-stop").click()
                        expect(page.locator("#agent-status")).to_have_text("stopped")
                finally:
                    browser.close()
        finally:
            server.shutdown()
            server.server_close()
            worker.join(10)
    print("PASS: authenticated Studio Chromium workflow, configuration import/export, RAG documents and generation")


if __name__ == "__main__":
    main()
