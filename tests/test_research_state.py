import json
from pathlib import Path

import pytest

from astronomy_lab.research_state import ready_tasks


def test_checked_in_state():
    root = Path(__file__).resolve().parents[1]
    state = json.loads((root / "research/STATE.json").read_text())
    assert ready_tasks(state)
    for task in state["tasks"]:
        for evidence in task["evidence"]:
            assert (root / evidence).is_file()
    assert state["policy"]["owner_merge_required"] is False
    assert state["policy"]["excluded_changes_require_owner_approval"] is True
    assert state["policy"]["live_run_requires_budget_and_approval"] is True
    assert state["policy"]["require_current_head_ci_and_codex"] is True
    assert state["policy"]["require_no_open_findings_or_threads"] is True
    assert state["policy"]["require_expected_head_sha"] is True
    assert state["policy"]["paid_resources_authorized"] is False


def test_dependency_gate():
    state = {"schema_version": 1, "tasks": [
        {"id": "a", "status": "implemented", "depends_on": []},
        {"id": "b", "status": "ready", "depends_on": ["a"]}]}
    assert ready_tasks(state) == []
    state["tasks"][0]["status"] = "done"
    assert [t["id"] for t in ready_tasks(state)] == ["b"]
    state["tasks"][0]["depends_on"] = ["b"]
    with pytest.raises(ValueError, match="Cyclic"):
        ready_tasks(state)
