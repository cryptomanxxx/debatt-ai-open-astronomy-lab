"""Execute one validated request under Linux process limits.

The caller must establish authorization, durable identity and exclusive admission.
This module is not a dispatcher.
"""
import json
from importlib import metadata
import platform
import os
from pathlib import Path
import resource
import re
import subprocess
import sys

from astronomy_lab.experiment_queue import load_request


def verified_revision():
    root = Path(__file__).resolve().parents[2]
    revision = subprocess.check_output(
        ["git", "-C", str(root), "rev-parse", "--verify", "HEAD^{commit}"],
        text=True).strip()
    if not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise ValueError("Invalid executing revision")
    status = subprocess.check_output(
        ["git", "-C", str(root), "status", "--porcelain", "--untracked-files=all"],
        text=True)
    if status.strip():
        raise ValueError("Executing checkout is not clean")
    expected = os.environ.get("GITHUB_SHA")
    if expected is not None and expected != revision:
        raise ValueError("Executing revision differs from GITHUB_SHA")
    return revision, root


def software_versions():
    """Record interpreter, platform and installed distribution versions without network."""
    packages = sorted(
        (dist.metadata["Name"], dist.version)
        for dist in metadata.distributions()
        if dist.metadata.get("Name")
    )
    return {
        "python": sys.version,
        "implementation": platform.python_implementation(),
        "platform": platform.platform(),
        "distributions": [{"name": name, "version": version}
                          for name, version in packages],
    }


def execute(request_path, output, *, runner=subprocess.run):
    request = load_request(request_path)
    revision, root = verified_revision()
    limits = request["limits"]
    output = Path(output)
    output.mkdir(exist_ok=False)
    (output / "revision.txt").write_text(revision + "\n")
    (output / "request.json").write_text(json.dumps(request, indent=2) + "\n")

    versions = software_versions()
    (output / "dependencies.txt").write_text(
        json.dumps(versions, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")

    def constrain():
        for key, kind in (("cpu_seconds", resource.RLIMIT_CPU),
                          ("address_space_bytes", resource.RLIMIT_AS),
                          ("output_file_bytes", resource.RLIMIT_FSIZE)):
            value = limits[key]
            resource.setrlimit(kind, (value, value))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))

    env = dict(os.environ, OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1",
               MKL_NUM_THREADS="1", GITHUB_SHA=revision,
               PYTHONPATH=str(root / "src"))
    result = {"id": request["id"], "status": "running", "revision": revision}
    record = output / "execution.json"

    def persist():
        temp = record.with_suffix(".tmp")
        temp.write_text(json.dumps(result, indent=2) + "\n")
        temp.replace(record)

    persist()
    try:
        with (output / "run.log").open("xb") as log:
            completed = runner(
                [sys.executable, "-m", "astronomy_lab.queue_runtime",
                 "--worker", str(Path(request_path).resolve()), str((output / "responses").resolve())],
                env=env, cwd=root, stdout=log, stderr=subprocess.STDOUT,
                timeout=limits["wall_seconds"], preexec_fn=constrain,
                check=False)
        result.update(status="completed" if completed.returncode == 0 else "failed",
                      returncode=completed.returncode)
    except subprocess.TimeoutExpired:
        result.update(status="timeout")
    except Exception as exc:
        result.update(status="failed", error=type(exc).__name__)
        raise
    finally:
        persist()
    return result


def worker(request_path, output):
    from astronomy_lab.live_probe import probe
    request = load_request(request_path)
    return 0 if probe(output, source=request["source"],
                      budget=request["limits"]["response_bytes"]) else 1


if __name__ == "__main__":
    if len(sys.argv) != 4 or sys.argv[1] != "--worker":
        raise SystemExit("Internal worker only; use authorized executor")
    raise SystemExit(worker(sys.argv[2], sys.argv[3]))
