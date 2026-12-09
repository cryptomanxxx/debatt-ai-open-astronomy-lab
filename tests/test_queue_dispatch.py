import json
import subprocess
import pytest
from astronomy_lab.experiment_queue import LIMITS
from astronomy_lab.queue_dispatch import select


def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args], text=True).strip()


def test_select_and_reject_reuse(tmp_path):
    git(tmp_path, "init")
    git(tmp_path, "config", "user.email", "test@example.invalid")
    git(tmp_path, "config", "user.name", "Test")
    git(tmp_path, "commit", "--allow-empty", "-m", "base")
    before = git(tmp_path, "rev-parse", "HEAD")
    path = tmp_path / "research/queue/pilot.json"
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps(dict(schema_version=1, id="pilot", source="mast",
                                    hypothesis="Metadata available", acceptance="Nonempty",
                                    limits=dict(LIMITS))))
    git(tmp_path, "add", ".")
    git(tmp_path, "commit", "-m", "request")
    after = git(tmp_path, "rev-parse", "HEAD")
    assert select(before, after, tmp_path)[1]["id"] == "pilot"
    raw = path.read_text()
    git(tmp_path, "rm", str(path.relative_to(tmp_path)))
    git(tmp_path, "commit", "-m", "delete")
    before = git(tmp_path, "rev-parse", "HEAD")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(raw)
    git(tmp_path, "add", ".")
    git(tmp_path, "commit", "-m", "reuse")
    with pytest.raises(ValueError, match="Previously used"):
        select(before, git(tmp_path, "rev-parse", "HEAD"), tmp_path)
