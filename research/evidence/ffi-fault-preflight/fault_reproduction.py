"""Offline synthetic fault reproduction only; never opens a network socket."""
import hashlib
import json
import os
import platform
import resource
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from datetime import datetime, timezone

CHILD = r"""
import importlib.util
import io
import sys
import time
import types
from pathlib import Path
ast = types.ModuleType("astropy")
astio = types.ModuleType("astropy.io")
astio.fits = types.ModuleType("fits")
sys.modules.update({"astropy": ast, "astropy.io": astio})
spec = importlib.util.spec_from_file_location("retrieval", sys.argv[1])
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
class MockResponse(io.BytesIO):
    headers = {}
    def read(self, n):
        if sys.argv[3] == "stall":
            if self.tell():
                print("Before forced stall", flush=True)
                time.sleep(20)
            return super().read(min(n, 4))
        return super().read(n)
class OfflineOpener:
    def open(self, *args, **kwargs):
        return MockResponse(b"abcdefgh")
try:
    mod.retrieve("mast:TESS/product/synthetic.fits", Path(sys.argv[2]) / "data.fits",
                 4, opener=OfflineOpener())
except ValueError as exc:
    print(f"{type(exc).__name__}: {exc}", flush=True)
    raise SystemExit(1)
"""
LIMITS = {"cpu_seconds": 2, "address_space_bytes": 256 * 1024**2,
          "file_bytes": 65536, "core_bytes": 0, "wall_seconds": 2}


def set_limits():
    for key, value in ((resource.RLIMIT_CPU, LIMITS["cpu_seconds"]),
                       (resource.RLIMIT_AS, LIMITS["address_space_bytes"]),
                       (resource.RLIMIT_FSIZE, LIMITS["file_bytes"]),
                       (resource.RLIMIT_CORE, LIMITS["core_bytes"])):
        resource.setrlimit(key, (value, value))


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def run_case(root, source, mode):
    output = root / mode
    log = root / (mode + ".log")
    start = time.monotonic()
    prior = resource.getrusage(resource.RUSAGE_CHILDREN)
    with log.open("xb") as stream:
        process = subprocess.Popen(
            [sys.executable, "-I", "-c", CHILD, str(source), str(output), mode],
            stdout=stream, stderr=subprocess.STDOUT, preexec_fn=set_limits,
            start_new_session=True,
        )
        timed_out = False
        try:
            process.wait(timeout=LIMITS["wall_seconds"])
        except subprocess.TimeoutExpired:
            timed_out = True
            os.killpg(process.pid, signal.SIGKILL)
            process.wait()
    used = resource.getrusage(resource.RUSAGE_CHILDREN)
    manifest_bytes = (output / "manifest.json").read_bytes()
    manifest = json.loads(manifest_bytes)
    part = output / "data.partial"
    partial_bytes = part.read_bytes() if part.exists() else None
    final_exists = (output / "data.fits").exists()
    if mode == "overflow":
        assert not timed_out and process.returncode == 1
        assert manifest["status"] == "failed" and partial_bytes is None
    else:
        assert timed_out and manifest["status"] == "running" and partial_bytes is not None
    assert not final_exists
    return {
        "mode": mode, "timed_out": timed_out, "returncode": process.returncode,
        "elapsed_seconds": round(time.monotonic() - start, 6),
        "child_cpu_seconds": round(used.ru_utime + used.ru_stime - prior.ru_utime - prior.ru_stime, 6),
        "child_rss_high_water_kib_cumulative": used.ru_maxrss,
        "manifest_sha256": sha256(manifest_bytes), "manifest": manifest,
        "partial": None if partial_bytes is None else {
            "bytes": len(partial_bytes), "sha256": sha256(partial_bytes)},
        "final_exists": final_exists,
        "log": log.read_text(encoding="utf-8"), "log_sha256": sha256(log.read_bytes()),
    }


def main():
    source = Path(sys.argv[1]).resolve()
    revision = sys.argv[2]
    data = source.read_bytes()
    report = {
        "kind": "synthetic-only; FITS parser stubbed; no external I/O or paid resources",
        "hypothesis": "An external watchdog stops a stalled transfer but the retrieval child cannot finalize its own status on SIGKILL.",
        "dataset": "eight in-memory synthetic bytes; cap 4 bytes",
        "started_utc": datetime.now(timezone.utc).isoformat(),
        "retrieval_revision": revision, "retrieval_source_sha256": sha256(data),
        "harness_sha256": sha256(Path(__file__).read_bytes()),
        "python": platform.python_version(), "system": platform.system(),
        "kernel": platform.release(), "limits": LIMITS,
    }
    with tempfile.TemporaryDirectory() as work:
        report["cases"] = [run_case(Path(work), source, mode) for mode in ("overflow", "stall")]
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
