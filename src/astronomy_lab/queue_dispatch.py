"""Identify exactly one new immutable queue request on an approved main push."""
import re
import subprocess
from pathlib import Path
from astronomy_lab.experiment_queue import load_request


def select(before, after, root):
    for revision in (before, after):
        if not re.fullmatch(r"[0-9a-f]{40}", revision) or revision == "0" * 40:
            raise ValueError("Invalid push revision")
    def git(*args):
        return subprocess.check_output(["git", "-C", str(root), *args], text=True)
    if git("rev-parse", "HEAD").strip() != after:
        raise ValueError("Checkout mismatch")
    changes = git("diff", "--no-renames", "--name-status", before, after).splitlines()
    if len(changes) != 1:
        raise ValueError("Approval push must contain only one new request")
    status, path = changes[0].split("\t")
    if status != "A" or not re.fullmatch(r"research/queue/[a-z0-9][a-z0-9-]{0,63}\.json", path):
        raise ValueError("Only a new queue request may execute")
    # Reject reuse even after a request has been deleted from main.
    if git("log", "-1", "--format=%H", before, "--", path).strip():
        raise ValueError("Previously used request path")
    candidate = Path(root) / path
    if candidate.is_symlink() or not candidate.is_file():
        raise ValueError("Request must be a regular file")
    return candidate, load_request(candidate)


if __name__ == "__main__":
    import os
    from astronomy_lab.queue_runtime import execute
    path, request = select(os.environ["BEFORE"], os.environ["GITHUB_SHA"], Path.cwd())
    if os.environ.get("GITHUB_RUN_ATTEMPT") != "1":
        raise SystemExit("Replays require a new approved request")
    result = execute(path, Path(os.environ["RUNNER_TEMP"]) / "queue-evidence")
    raise SystemExit(0 if result["status"] == "completed" else 1)
