import base64
import hashlib
import json
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from archive_run import archive_run


def test_archive_run(tmp_path):
    raw = base64.b64decode((ROOT / "research/archive/experiment-004/original.zip.b64").read_text())
    metadata = dict(id=123, name="astronomy-probe-456-1", expired=False,
                    size_in_bytes=len(raw), digest="sha256:" + hashlib.sha256(raw).hexdigest(),
                    workflow_run=dict(id=456, repository_id=7, head_repository_id=7, head_branch="main"))
    folder = archive_run(metadata, raw, tmp_path, 7)
    assert base64.b64decode((folder / "original.zip.b64").read_text()) == raw
    with pytest.raises(FileExistsError):
        archive_run(metadata, raw, tmp_path, 7)
    with pytest.raises(ValueError):
        archive_run(metadata, raw, tmp_path, 8)
    with pytest.raises(ValueError):
        archive_run(dict(metadata, expired=True), raw, tmp_path, 7)
