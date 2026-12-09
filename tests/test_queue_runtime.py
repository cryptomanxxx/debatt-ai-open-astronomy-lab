import json
import subprocess

from astronomy_lab.experiment_queue import LIMITS
from astronomy_lab.queue_runtime import execute


def make_request(tmp_path):
    p = tmp_path / "pilot.json"
    p.write_text(json.dumps(dict(schema_version=1, id="pilot", source="mast",
                                hypothesis="Metadata available", acceptance="Nonempty",
                                limits=dict(LIMITS))))
    return p


def test_runtime_arguments(tmp_path):
    p = make_request(tmp_path)

    def fake(args, **kwargs):
        assert args[1:4] == ["-m", "astronomy_lab.queue_runtime", "--worker"]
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
