import pytest

from aet_scaffolder.lifecycle import Workspace
from aet_scaffolder.studio import StudioState


def test_no_launch_without_verified_mock(tmp_path):
    state = StudioState(Workspace(tmp_path))
    try:
        with pytest.raises(ValueError, match="verify"):
            state.launch_agent()
        with pytest.raises(ValueError, match="Start"):
            state.ask_agent("question")
        assert state.stop_agent()["status"] == "stopped"
        plan = state.preview({"name": "source-only", "template": "tool-agent",
                              "provider": "mock", "provision": False})
        state.start(plan["approval"])
        state.worker.join(10)
        assert state.snapshot()["status"] == "passed"
        assert state.agent_status()["can_start"] is False
        with pytest.raises(ValueError, match="verify"):
            state.launch_agent()
    finally:
        state.close()


def test_restored_job_is_not_execution_authority(tmp_path):
    workspace = Workspace(tmp_path)
    state = StudioState(workspace)
    try:
        state.store.save({"status": "passed", "events": [], "plan": {"config": {"provision": True}}})
    finally:
        state.close()
    restored = StudioState(workspace)
    try:
        assert restored.snapshot()["status"] == "passed"
        assert restored.agent_status()["can_start"] is False
        with pytest.raises(ValueError, match="verify"):
            restored.launch_agent()
    finally:
        restored.close()
