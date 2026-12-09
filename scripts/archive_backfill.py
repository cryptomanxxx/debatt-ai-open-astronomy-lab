"""Verify and preserve the original small probe ZIP without extracting it."""
import base64
import hashlib
import io
import json
from pathlib import Path
import zipfile

MAX_ZIP = 1024**2
MAX_EXPANDED = 8 * 1024**2
EXPECTED = {
    "001": (16271932552, "6f3c9702067bc672848026787c3584701e66f0d1960a4e2ceb2c2e91a6dcc5ed"),
    "002": (16276348656, "8590fcb14e4dd9eced0523ae87bfeaaadd99b661c6a3511805f8b8050d003a1e"),
    "003": (16279400302, "1e7b0adc7bef22c071bab86ac8229acb07cfbf2434142df07d7aec8740b3ec6a"),
}


def preserve(raw, digest, destination):
    if not 0 < len(raw) <= MAX_ZIP:
        raise ValueError("ZIP size outside limit")
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError("ZIP digest mismatch")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        entries = archive.infolist()
        names = [e.filename for e in entries]
        required = {"dependencies.txt", "revision.txt", "run.log", "responses/manifest.json"}
        allowed = required | {"responses/horizons.json", "responses/mast.json", "responses/products.json"}
        if len(names) != len(set(names)) or not required <= set(names) <= allowed:
            raise ValueError("Unexpected archive entries")
        if sum(e.file_size for e in entries) > MAX_EXPANDED:
            raise ValueError("Expanded size exceeds limit")
        if archive.testzip() is not None:
            raise ValueError("ZIP CRC mismatch")
        manifest = json.loads(archive.read("responses/manifest.json"))
        if archive.read("revision.txt").decode().strip() != manifest["run"]["revision"]:
            raise ValueError("Revision mismatch")
        for source in ("horizons", "mast", "products"):
            name = "responses/" + source + ".json"
            record = manifest.get(source, {})
            if name in names:
                data = archive.read(name)
                if len(data) != record.get("bytes") or hashlib.sha256(data).hexdigest() != record.get("sha256"):
                    raise ValueError("Response integrity mismatch")
            elif record.get("bytes", 0) != 0:
                raise ValueError("Missing response")
    destination = Path(destination)
    with destination.open("x", encoding="ascii") as stream:
        stream.write(base64.b64encode(raw).decode("ascii") + "\n")


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("experiment", choices=EXPECTED)
    parser.add_argument("zip", type=Path)
    args = parser.parse_args()
    with args.zip.open("rb") as stream:
        raw = stream.read(MAX_ZIP + 1)
    preserve(raw, EXPECTED[args.experiment][1],
             Path("research/archive") / ("experiment-" + args.experiment) / "original.zip.b64")
