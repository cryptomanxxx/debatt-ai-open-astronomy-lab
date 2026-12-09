import json
import subprocess
import sys
import pytest
from astronomy_lab import queue_runtime

from astronomy_lab.experiment_queue import LIMITS
from astronomy_lab.queue_runtime import execute


def make_request(tmp_path):
    p = tmp_path / "pilot.json"
    p.write_text(json.dumps(dict(schema_version=1, id="pilot", source="mast",
                                hypothesis="Metadata available", acceptance="Nonempty",
                                limits=dict(LIMITS))))
    return p


@pytest.fixture(autouse=True)
def revision(monkeypatch, tmp_path):
    monkeypatch.setattr(queue_runtime, 'verified_revision', lambda: ('a' * 40, tmp_path))


def test_runtime_arguments(tmp_path):
    p = make_request(tmp_path)

    def fake(args, **kwargs):
        assert args[1:4] == ["-m", "astronomy_lab.queue_runtime", "--worker"]
        assert (out / "revision.txt").read_text().strip() == "a" * 40
        assert json.loads((out / "execution.json").read_text())["revision"] == "a" * 40
        assert kwargs["env"]["GITHUB_SHA"] == "a" * 40
        assert kwargs["cwd"] == tmp_path
        versions = json.loads((out / "dependencies.txt").read_text())
        assert versions["python"] == sys.version
        assert versions["implementation"]
        assert versions["platform"]
        assert isinstance(versions["distributions"], list)
        assert kwargs["timeout"] == 120
        assert callable(kwargs["preexec_fn"])
        assert kwargs["env"]["OPENBLAS_NUM_THREADS"] == "1"
        return subprocess.CompletedProcess(args, 0)

    out = tmp_path / "run"
    assert execute(p, out, runner=fake)["status"] == "completed"
    assert json.loads((out / "request.json").read_text())["id"] == "pilot"


def test_timeout_persisted(tmp_path):
    p = make_request(tmp_path)

    def fake(args, **kwargs):
        raise subprocess.TimeoutExpired(args, kwargs["timeout"])

    out = tmp_path / "run"
    assert execute(p, out, runner=fake)["status"] == "timeout"
    assert json.loads((out / "execution.json").read_text())["status"] == "timeout"
    assert json.loads((out / "dependencies.txt").read_text())["python"] == sys.version


def test_revision_failure_prevents_execution(tmp_path, monkeypatch):
    p = make_request(tmp_path)
    def fail():
        raise ValueError("Unverified revision")
    monkeypatch.setattr(queue_runtime, "verified_revision", fail)
    def never(*args, **kwargs):
        pytest.fail("worker must not start")
    out = tmp_path / "run"
    with pytest.raises(ValueError, match="Unverified revision"):
        execute(p, out, runner=never)
    assert not out.exists()


def test_software_record_failure_prevents_launch(tmp_path, monkeypatch):
    p = make_request(tmp_path)
    def fail():
        raise OSError("Version capture failed")
    monkeypatch.setattr(queue_runtime, "software_versions", fail)
    def never(*args, **kwargs):
        pytest.fail("worker must not start without software evidence")
    with pytest.raises(OSError, match="Version capture failed"):
        execute(p, tmp_path / "run", runner=never)


def test_failed_worker_preserves_versions(tmp_path):
    p = make_request(tmp_path)
    out = tmp_path / "run"
    def fake(args, **kwargs):
        return subprocess.CompletedProcess(args, 1)
    assert execute(p, out, runner=fake)["status"] == "failed"
    assert json.loads((out / "dependencies.txt").read_text())["python"] == sys.version
