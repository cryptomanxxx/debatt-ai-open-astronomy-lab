import base64
import hashlib
import io
import json
from pathlib import Path
import zipfile


def test_experiment_004_original():
    folder = Path(__file__).resolve().parents[1] / "research/archive/experiment-004"
    archive = base64.b64decode((folder / "original.zip.b64").read_text().strip(), validate=True)
    assert hashlib.sha256(archive).hexdigest() == "dd30790e0f94508606318ae9d105ef40b41548c67b0b783a9d49a3fed95db83c"
    with zipfile.ZipFile(io.BytesIO(archive)) as z:
        assert z.testzip() is None
        assert set(z.namelist()) == {"dependencies.txt", "responses/manifest.json",
                                   "responses/products.json", "revision.txt", "run.log"}
        manifest = json.loads(z.read("responses/manifest.json"))
        raw = z.read("responses/products.json")
        assert hashlib.sha256(raw).hexdigest() == manifest["products"]["sha256"]
        assert len(raw) == manifest["products"]["bytes"]
        assert z.read("revision.txt").decode().strip() == manifest["run"]["revision"]
