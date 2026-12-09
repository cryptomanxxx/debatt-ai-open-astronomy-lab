"""Metadata-only archive smoke test; run under an external wall-clock limit."""
import json
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import build_opener, Request
from datetime import datetime, timezone

from astronomy_lab.retrieval import NoRedirect

BUDGET = 5 * 1024**2
QUERIES = {
    "horizons": ("https://ssd.jpl.nasa.gov/api/horizons.api?" + urlencode({
        "format": "json", "COMMAND": "'90377;'", "CENTER": "'500@-95'",
        "EPHEM_TYPE": "'OBSERVER'", "START_TIME": "'2018-11-15'",
        "STOP_TIME": "'2018-12-11'", "STEP_SIZE": "'1 d'", "QUANTITIES": "'1'"
    }), None),
    "mast": ("https://mast.stsci.edu/api/v0/invoke", urlencode({"request": json.dumps({
        "service": "Mast.Caom.Filtered", "format": "json", "pagesize": 5, "page": 1,
        "params": {"columns": "obsid,obs_id,obs_collection,dataRights",
                   "filters": [{"paramName": "obs_collection", "values": ["TESS"]},
                               {"paramName": "dataRights", "values": ["PUBLIC"]}]}
    })}).encode())
}


def probe(output, *, opener=None, budget=BUDGET):
    output = Path(output)
    output.mkdir(exist_ok=False)
    opener = build_opener(NoRedirect()) if opener is None else opener
    remaining = budget
    results = {}
    for name, (url, body) in QUERIES.items():
        record = {"status": "failed", "bytes": 0, "url": url,
                  "request_body": body.decode() if body else None,
                  "started_utc": datetime.now(timezone.utc).isoformat()}
        results[name] = record
        try:
            if remaining <= 0:
                raise ValueError("Response budget exhausted")
            request = Request(url, data=body)
            with opener.open(request, timeout=20) as response:
                with (output / (name + ".json")).open("xb") as stream:
                    while remaining:
                        chunk = response.read(min(65536, remaining))
                        if not chunk:
                            break
                        remaining -= len(chunk)
                        record["bytes"] += len(chunk)
                        stream.write(chunk)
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
            (output / "manifest.json").write_text(json.dumps(results, indent=2))
    return all(r["status"] == "response_received" for r in results.values())


if __name__ == "__main__":
    import sys
    sys.exit(0 if probe(sys.argv[1]) else 1)
