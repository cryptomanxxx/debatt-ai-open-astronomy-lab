"""Report-only analysis for one admitted mirror exposure; no CLI or workflow."""

import json
import re

from . import sedna_mirror
from .fits006 import HORIZONS_SHA, ZIP_SHA, isoscience

REPORT_CAP = 32 * 1024
SCHEMA = "sedna-sector5-mirror-report-v1"


def _encode(report):
    return (json.dumps(report, allow_nan=False, sort_keys=True) + "\n").encode("ascii")


def build_report(open_input, root):
    """Call a supplied one-shot input context, inspect the FITS, return JSON bytes.

    This layer does not open the network itself. Its future caller must
    separately enforce authorization, resource limits and evidence retention.
    Returned bytes are the report, never the FITS or a path to it. Transfer
    provenance describes a complete accepted input, not bytes on the wire.
    """
    report = {
        "schema": SCHEMA, "status": "failed", "stage": "input",
        "expected_url": sedna_mirror.SOURCE,
        "accepted_input": None,
        "ephemeris": {"archive_sha256": ZIP_SHA, "horizons_sha256": HORIZONS_SHA},
        "detection_evaluated": False,
    }
    try:
        with open_input() as (image, provenance):
            digest = provenance.get("sha256")
            if (
                provenance.get("url") != sedna_mirror.SOURCE
                or provenance.get("etag") != sedna_mirror.ETAG
                or type(provenance.get("bytes")) is not int
                or provenance["bytes"] != sedna_mirror.EXPECTED_BYTES
                or not isinstance(digest, str)
                or re.fullmatch(r"[a-f0-9]{64}", digest) is None
            ):
                raise ValueError("Invalid input provenance")
            report["accepted_input"] = {
                "url": sedna_mirror.SOURCE, "etag": sedna_mirror.ETAG,
                "bytes": provenance["bytes"], "sha256": digest,
            }
            report["stage"] = "fits"
            science = isoscience(image, root, spoc=True)
            if science["status"] not in {"completed", "inconclusive"}:
                raise ValueError("Invalid analysis outcome")
            report["stage"] = "report"
        report["science"] = science
        report["status"] = science["status"]
        encoded = _encode(report)
        if len(encoded) <= REPORT_CAP:
            return encoded
        report["failure"] = "report_size_limit"
    except Exception as error:
        # Keep a controlled diagnostic. Exception strings can contain upstream
        # input, host paths or unbounded FITS header values.
        report["failure"] = type(error).__name__[:80]
    report.pop("science", None)
    report["status"] = "failed"
    return _encode(report)
