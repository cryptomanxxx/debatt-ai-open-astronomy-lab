"""Metadata-only archive smoke test; run under an external wall-clock limit."""
import json
import hashlib
import os
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import build_opener, Request
from urllib.error import URLError
from datetime import datetime, timezone

from urllib.request import HTTPRedirectHandler


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ValueError("Unexpected archive redirect")

BUDGET = 5 * 1024**2
QUERIES = {
    "horizons": ("https://ssd.jpl.nasa.gov/api/horizons.api?" + urlencode({
        "format": "json", "COMMAND": "'90377;'", "CENTER": "'500@-95'",
        "EPHEM_TYPE": "'OBSERVER'", "START_TIME": "'2018-11-15'",
        "STOP_TIME": "'2018-12-11'", "STEP_SIZE": "'1 d'", "QUANTITIES": "'1'"
    }), None),
    "mast": ("https://mast.stsci.edu/api/v0/invoke", urlencode({"request": json.dumps({
        "service": "Mast.Caom.Filtered", "format": "json", "pagesize": 5, "page": 1,
        "params": {"columns": "obsid,obs_id,obs_collection,dataRights,dataproduct_type,t_min,t_max,s_region",
                   "filters": [{"paramName": "obs_collection", "values": ["TESS"]},
                               {"paramName": "dataRights", "values": ["PUBLIC"]},
                               {"paramName": "obs_id", "values": ["tess-s0005-1-4"]},
                               {"paramName": "dataproduct_type", "values": ["image"]}]}
    })}).encode()),
    "products": ("https://mast.stsci.edu/api/v0/invoke", urlencode({"request": json.dumps({
        "service": "Mast.Caom.Products", "format": "json", "pagesize": 100, "page": 1,
        "params": {"obsid": "61577643"}
    })}).encode())
}


def probe(output, *, opener=None, budget=BUDGET, source="both"):
    if source not in ("both", *QUERIES):
        raise ValueError("Unknown source")
    queries = {name: QUERIES[name] for name in ("horizons", "mast")} if source == "both" else {source: QUERIES[source]}
    output = Path(output)
    output.mkdir(exist_ok=False)
    opener = build_opener(NoRedirect()) if opener is None else opener
    remaining = budget
    results = {name: {"status": "pending", "bytes": 0, "url": url,
                      "request_body": body.decode() if body else None}
               for name, (url, body) in queries.items()}
    results["run"] = {
        "hypothesis": "Selected archives return usable metadata responses",
        "source": source,
        "dataset": "MAST product group 61577643" if source == "products" else "Sedna 90377, 2018-11-15 to 2018-12-11; public TESS Sector 5 camera 1 CCD 4 FFI metadata",
        "started_utc": datetime.now(timezone.utc).isoformat(),
        "revision": os.environ.get("GITHUB_SHA", "local"),
        "dependency_record": "../dependencies.txt",
        "limits": {"response_bytes": budget, "socket_seconds": 45,
                   "workflow_probe_seconds": 120, "mast_open_attempts": 2, "workflow_job_minutes": 10,
                   "cpu": "one serial probe process", "paid_resources": False},
        "criteria": "Completed nonempty MAST product metadata response" if source == "products" else "Horizons ephemeris markers and completed nonempty MAST response",
    }

    def persist():
        temp = output / "manifest.tmp"
        temp.write_text(json.dumps(results, indent=2))
        temp.replace(output / "manifest.json")

    persist()
    for name, (url, body) in queries.items():
        record = results[name]
        record.update(status="running", started_utc=datetime.now(timezone.utc).isoformat())
        persist()
        digest = hashlib.sha256()
        response_path = output / (name + ".json")
        try:
            if remaining <= 0:
                raise ValueError("Response budget exhausted")
            request = Request(url, data=body)
            # Retry only connection/open timeouts, never a partially read body.
            attempts = record["open_attempts"] = []
            for index in range(2 if name in ("mast", "products") else 1):
                attempt = {"number": index + 1, "status": "running",
                           "started_utc": datetime.now(timezone.utc).isoformat()}
                attempts.append(attempt)
                persist()
                try:
                    response = opener.open(request, timeout=45)
                except Exception as exc:
                    attempt.update(status="failed", error=str(exc),
                                   finished_utc=datetime.now(timezone.utc).isoformat())
                    persist()
                    timed_out = isinstance(exc, TimeoutError) or (
                        isinstance(exc, URLError) and isinstance(exc.reason, TimeoutError))
                    if name not in ("mast", "products") or index != 0 or not timed_out:
                        raise
                else:
                    attempt.update(status="opened",
                                   finished_utc=datetime.now(timezone.utc).isoformat())
                    persist()
                    break
            with response:
                with (output / (name + ".json")).open("xb") as stream:
                    while remaining:
                        chunk = response.read(min(65536, remaining))
                        if not chunk:
                            break
                        remaining -= len(chunk)
                        record["bytes"] += len(chunk)
                        stream.write(chunk)
                        stream.flush()
                        digest.update(chunk)
                        record["sha256"] = digest.hexdigest()
                        persist()
                    else:
                        raise ValueError("Response budget exhausted")
            payload = json.loads((output / (name + ".json")).read_text())
            if name == "horizons":
                result = payload.get("result", "")
                if payload.get("error") or "$$SOE" not in result or "$$EOE" not in result:
                    raise ValueError("No Horizons ephemeris")
            elif payload.get("status") != "COMPLETE" or not payload.get("data"):
                raise ValueError("No completed MAST metadata response")
            record["status"] = "response_received"
        except Exception as exc:
            record["error"] = str(exc)
        finally:
            if response_path.exists():
                with response_path.open("rb") as stream:
                    record["sha256"] = hashlib.file_digest(stream, "sha256").hexdigest()
                record["bytes"] = response_path.stat().st_size
            if record["status"] == "running":
                record["status"] = "failed"
            record["finished_utc"] = datetime.now(timezone.utc).isoformat()
            persist()
    return all(results[name]["status"] == "response_received" for name in queries)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("output")
    parser.add_argument("--source", choices=("both", "mast", "horizons", "products"), default="both")
    args = parser.parse_args()
    raise SystemExit(0 if probe(args.output, source=args.source) else 1)
