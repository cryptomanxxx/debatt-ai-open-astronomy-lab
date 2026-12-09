"""Validate a proposed metadata experiment; no execution or authorization."""
import json
import re
from pathlib import Path

LIMITS = {"response_bytes": 524288, "wall_seconds": 120,
          "cpu_seconds": 60, "address_space_bytes": 2147483648,
          "output_file_bytes": 1048576, "paid_resources": False}
SOURCES = {"mast", "horizons", "products", "both"}


def validate_request(request):
    if not isinstance(request, dict) or set(request) != {
        "schema_version", "id", "source", "hypothesis", "acceptance", "limits"
    }:
        raise ValueError("Invalid request fields")
    if type(request["schema_version"]) is not int or request["schema_version"] != 1:
        raise ValueError("Unsupported schema")
    if not isinstance(request["id"], str) or not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,63}", request["id"]):
        raise ValueError("Invalid experiment ID")
    if not isinstance(request["source"], str) or request["source"] not in SOURCES:
        raise ValueError("Unsupported source")
    for field in ("hypothesis", "acceptance"):
        if not isinstance(request[field], str) or not 1 <= len(request[field].strip()) <= 1000:
            raise ValueError("Invalid research description")
    limits = request["limits"]
    if not isinstance(limits, dict) or set(limits) != set(LIMITS):
        raise ValueError("Invalid limit fields")
    for key, ceiling in LIMITS.items():
        value = limits[key]
        if key == "paid_resources":
            if value is not False:
                raise ValueError("Paid resources forbidden")
        elif type(value) is not int or not 1 <= value <= ceiling:
            raise ValueError("Resource ceiling exceeded: " + key)
    return request


def load_request(path):
    path = Path(path)
    with path.open("rb") as stream:
        raw = stream.read(16385)
    if len(raw) > 16384:
        raise ValueError("Request too large")
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("Duplicate JSON key")
            result[key] = value
        return result
    request = validate_request(json.loads(raw, object_pairs_hook=unique))
    if path.name != request["id"] + ".json":
        raise ValueError("Filename must match experiment ID")
    return request


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("request")
    args = parser.parse_args()
    print(json.dumps(load_request(args.request), sort_keys=True))
