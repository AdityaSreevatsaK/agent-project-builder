import os
import subprocess
import sys
import time

import pytest

from aet_scaffolder.job_store import JobStore
from aet_scaffolder.processes import StageCancelled, run_owned
from aet_scaffolder.lifecycle import Workspace
from aet_scaffolder.studio import make_server


def test_journal_interrupt_and_exclusive_session(tmp_path):
    first = JobStore(tmp_path.resolve())
    try:
        first.save({"status": "running", "events": [{"stage": "install", "status": "running"}]})
        with pytest.raises(ValueError, match="Another Studio"):
            JobStore(tmp_path.resolve())
    finally:
        first.close()
    second = JobStore(tmp_path.resolve())
    try:
        assert second.load()["status"] == "interrupted"
        assert second.load()["events"][0]["stage"] == "install"
    finally:
        second.close()


def test_restart_retains_completed_job(tmp_path):
    workspace = Workspace(tmp_path)
    server = make_server(workspace, 0)
    try:
        state = server.studio_state
        approval = state.preview({"name": "persistent-demo", "template": "tool-agent",
                                  "provider": "mock", "provision": False})["approval"]
        state.start(approval)
        state.worker.join(10)
        assert state.snapshot()["status"] == "passed"
    finally:
        server.server_close()
    server = make_server(workspace, 0)
    try:
        assert server.studio_state.snapshot()["status"] == "passed"
        assert (tmp_path / "persistent-demo").is_dir()
    finally:
        server.server_close()


def test_owned_process_success_and_timeout(tmp_path):
    assert run_owned([sys.executable, "-c", "pass"], cwd=tmp_path, env=dict(os.environ),
                     timeout=15, cancelled=lambda: False) == 0
    with pytest.raises(subprocess.TimeoutExpired):
        run_owned([sys.executable, "-c", "import time; time.sleep(60)"], cwd=tmp_path,
                  env=dict(os.environ), timeout=.5, cancelled=lambda: False)


def test_cancel_stops_descendant(tmp_path):
    marker = tmp_path / "ready"
    escaped = tmp_path / "escaped"
    child = ("import pathlib,time; pathlib.Path('ready').touch(); time.sleep(2); "
             "pathlib.Path('escaped').touch()")
    parent = ("import subprocess,sys,time; subprocess.Popen([sys.executable,'-c',sys.argv[1]]); "
              "time.sleep(60)")
    with pytest.raises(StageCancelled):
        run_owned([sys.executable, "-c", parent, child], cwd=tmp_path, env=dict(os.environ),
                  timeout=20, cancelled=marker.exists)
    time.sleep(2.2)
    assert marker.exists()
    assert not escaped.exists()
