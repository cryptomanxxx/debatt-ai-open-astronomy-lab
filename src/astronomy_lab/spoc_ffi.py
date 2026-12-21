"""Offline header interpretation for the documented SPOC calibrated FFI."""
from datetime import datetime, timezone
import math
import re

COLUMNS = tuple((f"SCCS{tap}", f"SCCE{tap}") for tap in "ABCD")
ROWS = ("SCIROWS", "SCIROWE")
TIMING = ("TIMESYS", "TIMEREF", "TASSIGN", "TIMEUNIT", "BJDREFI", "BJDREFF",
          "TSTART", "TSTOP", "BARYCORR", "DATE-OBS", "DATE-END")
GEOMETRY = ROWS + tuple(key for pair in COLUMNS for key in pair)


def require_consistent_cards(primary, pixels):
    for key in TIMING + GEOMETRY + ("DQUALITY",):
        if any(key in header and header.count(key) != 1 for header in (primary, pixels)):
            raise ValueError(f"Duplicate SPOC {key} card")
        if key in primary and key in pixels and primary[key] != pixels[key]:
            raise ValueError(f"Conflicting SPOC {key} cards")


def _calendar_utc(value):
    # Table 4 defines these as UTC even when the cards have no suffix.
    if not isinstance(value, str) or re.fullmatch(
        r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}"
        r"(?:\.[0-9]{1,6})?(?:Z|\+00:00)?", value
    ) is None:
        raise ValueError("Missing or ambiguous SPOC UTC calendar time")
    return datetime.fromisoformat(value.replace("Z", "+00:00")).replace(tzinfo=timezone.utc)


def spacecraft_midpoint(header, timing):
    from astropy.time import Time

    if tuple(header[k] for k in ("TIMESYS", "TIMEREF", "TASSIGN", "TIMEUNIT")) != (
        "TDB", "SOLARSYSTEM", "SPACECRAFT", "d"
    ):
        raise ValueError("Unsupported SPOC time convention")
    if type(header["BJDREFI"]) is not int or header["BJDREFI"] != 2457000 or (
        type(header["BJDREFF"]) not in (int, float) or header["BJDREFF"] != 0
    ):
        raise ValueError("Unexpected SPOC BTJD reference")
    offsets = [header["TSTART"], header["TSTOP"]]
    if not all(type(v) in (float, int) and math.isfinite(v) for v in offsets) or not (
        0 < offsets[1] - offsets[0] <= 1 / 24 + 1e-8
    ):
        raise ValueError("Invalid SPOC numeric exposure interval")
    correction = header["BARYCORR"]
    if isinstance(correction, str) and re.fullmatch(
        r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[Ee][+-]?[0-9]+)?", correction
    ):
        correction = float(correction)
    if type(correction) not in (int, float) or not math.isfinite(correction) or abs(correction) > .01:
        raise ValueError("Missing or implausible SPOC BARYCORR")
    dates = [_calendar_utc(header[k]) for k in ("DATE-OBS", "DATE-END")]
    if not 0 < (dates[1] - dates[0]).total_seconds() <= 3600:
        raise ValueError("Invalid SPOC calendar exposure interval")
    local = Time(2457000, [t - correction for t in offsets], format="jd", scale="tdb")
    errors = [abs(float(x)) for x in (local.utc - Time(dates)).sec]
    timing.update(method="BTJD minus CCD BARYCORR, then TDB to UTC",
                  barycorr_days=correction, endpoint_delta_seconds=errors)
    if any(not math.isfinite(e) or e > 2 for e in errors):
        raise ValueError("SPOC numeric and calendar endpoints disagree")
    return (local[0] + (local[1] - local[0]) / 2).utc.to_datetime(timezone=timezone.utc)


def active_ranges(header, width, height):
    def pair(keys, maximum):
        lo, hi = (header[k] for k in keys)
        if type(lo) is not int or type(hi) is not int or not 1 <= lo <= hi <= maximum:
            raise ValueError("Missing or invalid SPOC active pixel bounds")
        return [lo, hi]

    columns = [pair(keys, width) for keys in COLUMNS]
    if any(left[1] >= right[0] for left, right in zip(columns, columns[1:])):
        raise ValueError("Overlapping or unordered SPOC output bounds")
    return columns, pair(ROWS, height)
