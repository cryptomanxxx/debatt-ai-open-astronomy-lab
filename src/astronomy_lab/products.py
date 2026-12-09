"""Offline selection of bounded, public calibrated Sector 5 FFI candidates."""
import re

PATTERN = re.compile(r"tess\d{13}-s0005-1-4-\d{4}-s_ffic\.fits")
MAX_BYTES = 128 * 1024**2


def select_ffic(payload, *, max_bytes=MAX_BYTES, limit=1):
    """Return deterministic candidates from one response page, not a coverage claim."""
    if type(max_bytes) is not int or not 1 <= max_bytes <= MAX_BYTES:
        raise ValueError("Invalid byte limit")
    if type(limit) is not int or not 1 <= limit <= 100:
        raise ValueError("Invalid candidate limit")
    if payload.get("status") != "COMPLETE" or not isinstance(payload.get("data"), list):
        raise ValueError("Incomplete metadata")
    rows = payload["data"]
    if len(rows) > 100:
        raise ValueError("Unexpected page size")
    candidates = {}
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("Invalid product row")
        filename = row.get("productFilename")
        size = row.get("size")
        if not isinstance(filename, str) or not PATTERN.fullmatch(filename):
            continue
        if not all(row.get(k) == v for k, v in {
            "parent_obsid": 61577643, "obs_collection": "TESS",
            "dataproduct_type": "image", "productType": "SCIENCE",
            "productSubGroupDescription": "FFIC", "dataRights": "PUBLIC",
            "calib_level": 2, "dataURI": "mast:TESS/product/" + filename,
        }.items()):
            continue
        if type(size) is not int or not 0 < size <= max_bytes:
            continue
        candidate = {"filename": filename, "uri": row["dataURI"], "size": size}
        if filename in candidates and candidates[filename] != candidate:
            raise ValueError("Conflicting duplicate product")
        candidates[filename] = candidate
    selected = []
    remaining = max_bytes
    for filename in sorted(candidates):
        candidate = candidates[filename]
        if candidate["size"] <= remaining:
            selected.append(candidate)
            remaining -= candidate["size"]
        if len(selected) == limit:
            break
    return selected
