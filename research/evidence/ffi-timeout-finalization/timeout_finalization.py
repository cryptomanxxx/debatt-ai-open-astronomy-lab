"""Offline-only FITS timeout recovery check, not a production runner."""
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
from datetime import datetime, timezone
from pathlib import Path

FIXTURE = b"S" * 32768
DEADLINE = 2
LIMITS = {"wall_seconds": DEADLINE, "cpu_seconds": 2, "address_space_bytes": 256 * 1024**2,
          "file_bytes": 65536, "core_bytes": 0}
CHILD = r"""
import importlib.util
import io
import sys
import time
import types
from pathlib import Path

mode = sys.argv[3]
if mode == "before_start":
    print("synthetic: stalling before manifest creation", flush=True)
    time.sleep(20)
astropy = types.ModuleType("astropy")
astro_io = types.ModuleType("astropy.io")
astro_io.fits = types.ModuleType("fits")
sys.modules.update({"astropy": astropy, "astropy.io": astro_io})
spec = importlib.util.spec_from_file_location("retrieval", sys.argv[1])
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

class MockResponse(io.BytesIO):
    headers = {}

    def read(self, n):
        if mode == "after_write" and self.tell():
            print("synthetic: stalling after first chunk", flush=True)
            time.sleep(20)
        return super().read(n)

class FakeOpener:
    def open(self, *args, **kwargs):
        return MockResponse(b"S" * 32768)

try:
    mod.retrieve("mast:TESS/product/synthetic.fits", Path(sys.argv[2]) / "data.fits",
                 4 if mode == "overflow" else 65536, opener=FakeOpener())
except ValueError as exc:
    print(f"{type(exc).__name__}: {exc}", flush=True)
    raise SystemExit(1)
"""


def digest(data):
    return hashlib.sha256(data).hexdigest()


def set_limits():
    for key, n in ((resource.RLIMIT_CPU, LIMITS["cpu_seconds"]),
                   (resource.RLIMIT_AS, LIMITS["address_space_bytes"]),
                   (resource.RLIMIT_FSIZE, LIMITS["file_bytes"]),
                   (resource.RLIMIT_CORE, LIMITS["core_bytes"])):
        resource.setrlimit(key, (n, n))


def run_case(root, source, mode):
    case = root / mode
    case.mkdir()
    child = case / "worker"
    log = case / "worker.log"
    started = time.monotonic()
    prior = resource.getrusage(resource.RUSAGE_CHILDREN)
    with log.open("xb") as stream:
        process = subprocess.Popen(
            [sys.executable, "-I", "-c", CHILD, str(source), str(child), mode],
            stdout=stream, stderr=subprocess.STDOUT, preexec_fn=set_limits,
            start_new_session=True,
        )
        timed_out = False
        try:
            process.wait(timeout=DEADLINE)
        except subprocess.TimeoutExpired:
            timed_out = True
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            process.wait()
    elapsed = time.monotonic() - started
    used = resource.getrusage(resource.RUSAGE_CHILDREN)
    original = child / "manifest.json"
    initial = original.read_bytes() if original.is_file() else None
    original_manifest = json.loads(initial) if initial is not None else None
    partial = child / "data.partial"
    final = child / "data.fits"
    if final.exists():
        raise AssertionError("Synthetic negative case unexpectedly published a file")
    partial_data = partial.read_bytes() if partial.is_file() else None
    if mode == "before_start":
        assert timed_out and initial is None and partial_data is None
    elif mode == "after_write":
        assert timed_out and original_manifest["status"] == "running"
        assert partial_data == FIXTURE
    else:
        assert not timed_out and process.returncode == 1
        assert original_manifest["status"] == "failed" and partial_data is None
    terminal = {
        "scenario": mode,
        "status": "timeout" if timed_out else original_manifest["status"],
        "returncode": process.returncode, "elapsed_seconds": round(elapsed, 6),
        "child_cpu_seconds": round(used.ru_utime + used.ru_stime - prior.ru_utime - prior.ru_stime, 6),
        "child_peak_rss_kib_cumulative": used.ru_maxrss,
        "original_manifest": original_manifest,
        "original_manifest_sha256": None if initial is None else digest(initial),
        "discarded_synthetic_partial": None if partial_data is None else {
            "bytes": len(partial_data), "sha256": digest(partial_data)},
        "stdout_and_stderr": log.read_text(encoding="utf-8"),
        "log_sha256": digest(log.read_bytes()),
        "final_fits_exists": final.exists(),
        "finished_utc": datetime.now(timezone.utc).isoformat(),
    }
    # Only a synthetic partial in a fresh scratch directory can reach this cleanup.
    if partial_data is not None:
        partial.unlink()
    terminal["partial_exists_after_cleanup"] = partial.exists()
    staged = case / "terminal.tmp"
    output = case / "terminal.json"
    with staged.open("x", encoding="utf-8") as stream:
        json.dump(terminal, stream, indent=2)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(staged, output)
    assert json.loads(output.read_text()) == terminal
    assert not partial.exists() and not final.exists() and not staged.exists()
    assert initial is None or original.read_bytes() == initial
    return {"terminal": terminal, "terminal_sha256": digest(output.read_bytes())}


def main():
    source = Path(sys.argv[1]).resolve()
    revision = sys.argv[2]
    started = datetime.now(timezone.utc).isoformat()
    with tempfile.TemporaryDirectory() as work:
        cases = [run_case(Path(work), source, mode)
                 for mode in ("before_start", "after_write", "overflow")]
    print(json.dumps({
        "kind": "synthetic only; fake opener; FITS parser stubbed; no network or paid resources",
        "hypothesis": "An independent parent can retain terminal timeout evidence and remove incomplete synthetic data.",
        "started_utc": started, "retrieval_revision": revision,
        "source_sha256": digest(source.read_bytes()),
        "harness_sha256": digest(Path(__file__).read_bytes()),
        "python": platform.python_version(), "system": platform.system(),
        "kernel": platform.release(), "limits": LIMITS,
        "fixture_bytes": len(FIXTURE), "fixture_sha256": digest(FIXTURE),
        "cases": cases,
    }, indent=2))


if __name__ == "__main__":
    main()
