"""Actual Chromium workflow against the local Studio server (no model calls)."""
from __future__ import annotations

import json
import tempfile
import threading
from pathlib import Path

from aet_scaffolder.lifecycle import Workspace
from aet_scaffolder.studio import make_server


def main() -> None:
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
                finally:
                    browser.close()
        finally:
            server.shutdown()
            server.server_close()
            worker.join(10)
    print("PASS: authenticated Studio Chromium workflow, configuration import/export and generation")


if __name__ == "__main__":
    main()
