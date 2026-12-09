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
    # Atomic create-only remote ref: never update or delete an existing claim.
    # A failed or ambiguous API call must prevent execution.
    import json
    from urllib.request import Request
    repository = os.environ["GITHUB_REPOSITORY"]
    if repository != "cryptomanxxx/debatt-ai-open-astronomy-lab":
        raise SystemExit("Unexpected repository")
    claim = "refs/tags/oal-claim/" + request["id"]
    payload = json.dumps({"ref": claim, "sha": os.environ["GITHUB_SHA"]}).encode()
    api_request = Request(
        "https://api.github.com/repos/" + repository + "/git/refs",
        data=payload, method="POST",
        headers={"Authorization": "Bearer " + os.environ["CLAIM_TOKEN"],
                 "Accept": "application/vnd.github+json",
                 "X-GitHub-Api-Version": "2022-11-28",
                 "Content-Type": "application/json"})
    from astronomy_lab.live_probe import NoRedirect
    from urllib.request import build_opener
    with build_opener(NoRedirect()).open(api_request, timeout=20) as response:
        if response.status != 201:
            raise RuntimeError("Claim not created")
        receipt = json.loads(response.read(65536))
        if receipt.get("ref") != claim or receipt.get("object", {}).get("sha") != os.environ["GITHUB_SHA"]:
            raise RuntimeError("Claim receipt mismatch")
    # Do not expose the write token to the scientific worker.
    del os.environ["CLAIM_TOKEN"]
    result = execute(path, Path(os.environ["RUNNER_TEMP"]) / "queue-evidence")
    raise SystemExit(0 if result["status"] == "completed" else 1)
