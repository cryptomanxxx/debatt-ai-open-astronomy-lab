"""Archive one explicitly selected live-probe artifact."""
import argparse
import json
from pathlib import Path
import re
from archive_backfill import preserve, MAX_ZIP
from archive_queue import preserve_queue


def archive_run(metadata, raw, root, repository_id):
    run = metadata["workflow_run"]
    run_id = run["id"]
    artifact_id = metadata["id"]
    if type(run_id) is not int or run_id <= 0 or type(artifact_id) is not int or artifact_id <= 0:
        raise ValueError("Invalid identifiers")
    if run["repository_id"] != repository_id or run["head_repository_id"] != repository_id or run["head_branch"] != "main":
        raise ValueError("Unexpected repository or branch")
    if not re.fullmatch(r"astronomy-(?:probe|queue)-" + str(run_id) + r"-[1-9][0-9]*", metadata["name"]):
        raise ValueError("Unexpected artifact name")
    if metadata["expired"] or not 0 < metadata["size_in_bytes"] <= MAX_ZIP:
        raise ValueError("Unavailable or oversized archive")
    digest = metadata["digest"]
    if not re.fullmatch(r"sha256:[0-9a-f]{64}", digest):
        raise ValueError("Missing digest")
    if len(raw) != metadata["size_in_bytes"]:
        raise ValueError("Size mismatch")
    folder = Path(root) / ("run-" + str(run_id) + "-" + str(artifact_id))
    folder.mkdir(exist_ok=False)
    if metadata["name"].startswith("astronomy-queue-"):
        classification = preserve_queue(raw, digest[7:], folder / "original.zip.b64", run["head_sha"])
    else:
        preserve(raw, digest[7:], folder / "original.zip.b64")
        classification = "verified-probe-evidence"
    (folder / "README.md").write_text(
        "# Metadata probe archive\n\n"
        f"Run: {run_id}; artifact: {artifact_id}; original ZIP {digest}.\n\n"
        f"Evidence classification: {classification}.\n\n"
        "Decode original.zip.b64 with base64 -d and verify SHA-256. "
        "This preserves technical evidence, not a scientific detection.\n",
        encoding="utf-8")
    return folder


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("metadata", type=Path)
    parser.add_argument("zip", type=Path)
    parser.add_argument("repository_id", type=int)
    args = parser.parse_args()
    with args.zip.open("rb") as stream:
        raw = stream.read(MAX_ZIP + 1)
    archive_run(json.loads(args.metadata.read_text()), raw, Path("research/archive"), args.repository_id)
