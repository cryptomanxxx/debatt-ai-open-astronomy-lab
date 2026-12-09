import hashlib

import pytest

from astronomy_lab.integrity import sha256_file


@pytest.mark.parametrize("payload", [b"", b"abc", b"x" * 1000000])
def test_sha256_file(tmp_path, payload):
    path = tmp_path / "observation.bin"
    path.write_bytes(payload)
    assert sha256_file(path) == hashlib.sha256(payload).hexdigest()


def test_missing_file(tmp_path):
    with pytest.raises(FileNotFoundError):
        sha256_file(tmp_path / "missing")
