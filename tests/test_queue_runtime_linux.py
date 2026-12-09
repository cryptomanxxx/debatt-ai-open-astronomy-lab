"""Offline Linux integration tests of the actual runtime's subprocess limits."""
import json
import resource
import subprocess
import sys

import pytest

from astronomy_lab import queue_runtime
from astronomy_lab.experiment_queue import LIMITS

pytestmark = pytest.mark.skipif(sys.platform != "linux", reason="Linux runner limits")


@pytest.mark.parametrize("mode,expected", [
    ("inspect", "completed"), ("file", "failed"), ("cpu", "failed"),
    ("wall", "timeout")])
def test_real_process_limits(tmp_path, monkeypatch, mode, expected):
    request = tmp_path / "offline.json"
    limits = dict(LIMITS, cpu_seconds=1, wall_seconds=4 if mode == "cpu" else 1,
                  output_file_bytes=4096, address_space_bytes=268435456)
    if mode == "inspect":
        limits["wall_seconds"] = 4
    request.write_text(json.dumps(dict(schema_version=1, id="offline", source="mast",
                                       hypothesis="Synthetic limit test",
                                       acceptance="Limits enforced", limits=limits)))
    monkeypatch.setattr(queue_runtime, "verified_revision", lambda: ("a"*40, tmp_path))
    out = tmp_path / "evidence"
    code = {
        "inspect": "import resource as r; import json; print(json.dumps([r.getrlimit(x) for x in (r.RLIMIT_CPU,r.RLIMIT_AS,r.RLIMIT_FSIZE,r.RLIMIT_CORE)]))",
        "file": "import os; f=os.open('oversize',os.O_CREAT|os.O_WRONLY,0o600); os.write(f,b'x'*8192); os.write(f,b'x'*8192)",
        "cpu": "while True: pass",
        "wall": "import time; time.sleep(10)",
    }[mode]

    def offline_runner(args, **kwargs):
        # Replace only the scientific worker command, not the actual OS limit hook.
        return subprocess.run([sys.executable, "-I", "-c", code], **kwargs)

    result = queue_runtime.execute(request, out, runner=offline_runner)
    assert result["status"] == expected
    assert json.loads((out / "execution.json").read_text())["status"] == expected
    if mode == "inspect":
        assert json.loads((out / "run.log").read_text()) == [
            [limits["cpu_seconds"]]*2, [limits["address_space_bytes"]]*2,
            [limits["output_file_bytes"]]*2, [0,0]]
    elif mode == "file":
        assert (tmp_path / "oversize").stat().st_size <= limits["output_file_bytes"]
    elif mode == "cpu":
        assert result["returncode"] < 0
