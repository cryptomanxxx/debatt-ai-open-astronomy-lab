"""Preserve original queue evidence, distinguishing verified and incomplete runs."""
import base64
import hashlib
import io
import json
import re
import zipfile
from pathlib import Path
from archive_backfill import MAX_ZIP, MAX_EXPANDED, preserve

ALLOWED = {"revision.txt", "request.json", "dependencies.txt", "execution.json",
           "run.log", "responses/manifest.json", "responses/manifest.tmp",
           "execution.tmp", "responses/mast.json", "responses/horizons.json",
           "responses/products.json"}


def preserve_queue(raw, digest, destination, revision):
    if not 0 < len(raw) <= MAX_ZIP or hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError("Invalid ZIP size or digest")
    if not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise ValueError("Invalid source revision")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        entries = z.infolist()
        names = {e.filename for e in entries}
        if len(entries) != len(names) or not names or not names <= ALLOWED:
            raise ValueError("Unexpected archive entries")
        if sum(e.file_size for e in entries) > MAX_EXPANDED or z.testzip() is not None:
            raise ValueError("Invalid expanded archive")
        if "revision.txt" not in names or z.read("revision.txt").decode().strip() != revision:
            raise ValueError("Revision mismatch")
        classification = "incomplete-unverified"
        required = {"request.json", "execution.json", "dependencies.txt", "run.log",
                    "responses/manifest.json"}
        if required <= names:
            try:
                request = json.loads(z.read("request.json"))
                execution = json.loads(z.read("execution.json"))
                manifest = json.loads(z.read("responses/manifest.json"))
                versions = json.loads(z.read("dependencies.txt"))
                if execution["revision"] != revision or manifest["run"]["revision"] != revision:
                    raise ValueError("Revision mismatch")
                if execution["id"] != request["id"] or manifest["run"]["source"] != request["source"]:
                    raise ValueError("Request mismatch")
                if not versions["python"]:
                    raise ValueError("Missing software version")
                sources = ("mast", "horizons") if request["source"] == "both" else (request["source"],)
                for source in ("mast", "horizons", "products"):
                    name = "responses/" + source + ".json"
                    record = manifest.get(source, {})
                    if name in names:
                        data = z.read(name)
                        if source not in sources or len(data) != record.get("bytes") or hashlib.sha256(data).hexdigest() != record.get("sha256"):
                            raise ValueError("Response mismatch")
                    elif record.get("bytes", 0):
                        raise ValueError("Missing response")
                if execution["status"] == "completed":
                    if execution.get("returncode") != 0 or any(
                        manifest[s]["status"] != "response_received" or
                        "responses/" + s + ".json" not in names for s in sources):
                        raise ValueError("Inconsistent completion")
                    classification = "verified-technical-completion"
                elif execution["status"] in ("failed", "timeout"):
                    classification = "recorded-" + execution["status"]
            except (ValueError, KeyError, TypeError, AttributeError):
                # Preserve original evidence but never certify inconsistent observations.
                classification = "incomplete-unverified"
    with Path(destination).open("x", encoding="ascii") as stream:
        stream.write(base64.b64encode(raw).decode("ascii") + "\n")
    return classification
