"""Actual Chromium workflow against the local Studio server (no model calls)."""
from __future__ import annotations

import json
import argparse
import tempfile
import threading
from pathlib import Path

from aet_scaffolder.lifecycle import Workspace
from aet_scaffolder.studio import make_server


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
                        expect(page.locator("#status")).to_contain_text("passed", timeout=720000)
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
                finally:
                    browser.close()
        finally:
            server.shutdown()
            server.server_close()
            worker.join(10)
    print("PASS: authenticated Studio Chromium workflow, configuration import/export and generation")


if __name__ == "__main__":
    main()
