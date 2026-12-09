"""Retrieve one explicitly selected public TESS FITS product."""
import argparse
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import build_opener, HTTPRedirectHandler

from astropy.io import fits


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ValueError("Unexpected archive redirect")


def retrieve(uri, destination, max_bytes, *, opener=None):
    if not re.fullmatch(r"mast:TESS/product/[A-Za-z0-9_.-]+\.fits", uri):
        raise ValueError("Expected an explicit TESS FITS product URI")
    if type(max_bytes) is not int or not 1 <= max_bytes <= 1024**3:
        raise ValueError("Byte ceiling must be between 1 and 1 GiB")
    destination = Path(destination)
    if destination.suffix != ".fits":
        raise ValueError("Destination must end in .fits")
    url = "https://mast.stsci.edu/api/v0.1/Download/file?" + urlencode({"uri": uri})
    opener = build_opener(NoRedirect()) if opener is None else opener
    # Exclusive directory prevents overwriting previous successful or failed runs.
    destination.parent.mkdir(parents=False, exist_ok=False)
    manifest = destination.parent / "manifest.json"
    record = {"uri": uri, "url": url, "max_bytes": max_bytes,
              "started_utc": datetime.now(timezone.utc).isoformat(),
              "status": "running", "bytes": 0}
    manifest.write_text(json.dumps(record, indent=2), encoding="utf-8")
    partial = destination.with_suffix(".partial")
    digest = hashlib.sha256()
    try:
        with opener.open(url, timeout=30) as response:
            length = response.headers.get("Content-Length")
            if length is not None and int(length) > max_bytes:
                raise ValueError("Declared size exceeds ceiling")
            with partial.open("xb") as stream:
                while True:
                    chunk = response.read(min(65536, max_bytes - record["bytes"] + 1))
                    if not chunk:
                        break
                    if record["bytes"] + len(chunk) > max_bytes:
                        raise ValueError("Download exceeds ceiling")
                    stream.write(chunk)
                    digest.update(chunk)
                    record["bytes"] += len(chunk)
            if length is not None and record["bytes"] != int(length):
                raise ValueError("Incomplete download")
        with fits.open(partial, memmap=True, lazy_load_hdus=False) as hdus:
            hdus.verify("exception")
            if not hdus or hdus[0].header.get("SIMPLE") is not True:
                raise ValueError("Invalid FITS primary header")
            for hdu in hdus:
                info = hdu.fileinfo()
                if info is None or info["datLoc"] + info["datSpan"] > record["bytes"]:
                    raise ValueError("Truncated FITS data block")
        partial.rename(destination)
        record.update(status="completed", sha256=digest.hexdigest(), file=destination.name)
    except Exception as exc:
        record.update(status="failed", error=type(exc).__name__)
        partial.unlink(missing_ok=True)
        raise
    finally:
        record["finished_utc"] = datetime.now(timezone.utc).isoformat()
        temp = manifest.with_suffix(".tmp")
        temp.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
        temp.replace(manifest)
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--uri", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--max-bytes", type=int, required=True)
    args = parser.parse_args()
    retrieve(args.uri, args.output, args.max_bytes)


if __name__ == "__main__":
    main()
