import base64
import hashlib
import io
import json
from pathlib import Path
import sys
import zipfile

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from archive_queue import preserve_queue

REV = "a" * 40


def archive(status="completed", corrupt=False, incomplete=False):
    data = b'{"status":"COMPLETE"}'
    files = {"revision.txt": REV, "request.json": json.dumps({"id":"pilot","source":"mast"}),
             "dependencies.txt": json.dumps({"python":"3.11.9"}),
             "execution.json": json.dumps({"id":"pilot","revision":REV,"status":status,"returncode":0}),
             "run.log": "", "responses/mast.json": data}
    if not incomplete:
        files["responses/manifest.json"] = json.dumps({
            "run":{"revision":REV,"source":"mast"},
            "mast":{"bytes":len(data),"sha256":"bad" if corrupt else hashlib.sha256(data).hexdigest(),
                    "status":"response_received"}})
    buf = io.BytesIO()
    with zipfile.ZipFile(buf,"w") as z:
        for name, value in files.items():
            z.writestr(name,value)
    return buf.getvalue()


@pytest.mark.parametrize("kwargs,expected", [
    ({}, "verified-technical-completion"),
    ({"status":"timeout"}, "recorded-timeout"),
    ({"status":"failed"}, "recorded-failed"),
    ({"corrupt":True}, "incomplete-unverified"),
    ({"incomplete":True}, "incomplete-unverified")])
def test_preserve(tmp_path, kwargs, expected):
    raw = archive(**kwargs)
    dest = tmp_path / "original.zip.b64"
    digest = hashlib.sha256(raw).hexdigest()
    assert preserve_queue(raw,digest,dest,REV) == expected
    assert base64.b64decode(dest.read_text()) == raw
    with pytest.raises(FileExistsError):
        preserve_queue(raw,digest,dest,REV)


def test_wrong_revision_and_digest(tmp_path):
    raw = archive()
    dest = tmp_path / "original.zip.b64"
    with pytest.raises(ValueError):
        preserve_queue(raw,hashlib.sha256(raw).hexdigest(),dest,"b"*40)
    with pytest.raises(ValueError):
        preserve_queue(raw,"0"*64,dest,REV)
    assert not dest.exists()
