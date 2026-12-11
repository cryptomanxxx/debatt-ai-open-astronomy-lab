"""Offline pilot 007 evidence format. No admission, upload or publication."""
from dataclasses import asdict, dataclass
from hashlib import sha256
from io import BytesIO
import json
import math
import re
import stat
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile

from . import sedna_mirror as mirror
from .sedna_mirror_report import HORIZONS_SHA, REPORT_CAP, SCHEMA, ZIP_SHA

EXPERIMENT = "oal-fits-007"
WORKFLOW = ".github/workflows/fits-007.yml"  # Reserved name; not installed here.
RECORD = "terminal.json"
REPORT = "report.json"
RECORD_CAP = 2048
ZIP_CAP = 1024**2


def _digest(value):
    return isinstance(value, str) and re.fullmatch(r"[a-f0-9]{64}", value) is not None


@dataclass(frozen=True)
class RunIdentity:
    """Inputs to be verified independently by the eventual archive caller."""

    run_id: int
    run_attempt: int
    workflow_path: str
    revision: str
    request_sha256: str
    claim_ref: str
    claim_revision: str

    def checked(self):
        if (
            type(self.run_id) is not int or not 0 < self.run_id < 2**63
            or type(self.run_attempt) is not int or self.run_attempt != 1
            or self.workflow_path != WORKFLOW
            or not isinstance(self.revision, str)
            or re.fullmatch(r"[a-f0-9]{40}", self.revision) is None
            or not _digest(self.request_sha256)
            or self.claim_ref != f"refs/tags/oal-claim/{EXPERIMENT}"
            or self.claim_revision != self.revision
        ):
            raise ValueError("Invalid pilot 007 identity")
        return asdict(self)


def _mapping(raw, cap):
    def pairs(items):
        result = dict(items)
        if len(result) != len(items):
            raise ValueError("Duplicate JSON key")
        return result

    def invalid(_value):
        raise ValueError("Nonfinite JSON number")

    def finite(value):
        result = float(value)
        if not math.isfinite(result):
            invalid(value)
        return result

    if type(raw) is not bytes or not 0 < len(raw) <= cap:
        raise ValueError("Missing or oversized evidence JSON")
    doc = json.loads(raw.decode("utf-8"), object_pairs_hook=pairs, parse_constant=invalid, parse_float=finite)
    if not isinstance(doc, dict):
        raise ValueError("Expected evidence JSON object")
    return doc


def _worker_status(raw):
    report = _mapping(raw, REPORT_CAP)
    if (
        report.get("schema") != SCHEMA or report.get("detection_evaluated") is not False
        or report.get("expected_url") != mirror.SOURCE
        or report.get("ephemeris") != {"archive_sha256": ZIP_SHA, "horizons_sha256": HORIZONS_SHA}
    ):
        raise ValueError("Unexpected report schema, source or detection field")
    source = report["accepted_input"]
    if source is not None and (
        not isinstance(source, dict)
        or set(source) != {"url", "etag", "bytes", "sha256"}
        or source["url"] != mirror.SOURCE or source["etag"] != mirror.ETAG
        or type(source["bytes"]) is not int or source["bytes"] != mirror.EXPECTED_BYTES
        or not _digest(source["sha256"])
    ):
        raise ValueError("Unexpected accepted input")
    stage, status = report.get("stage"), report.get("status")
    common = {"schema", "stage", "status", "expected_url", "accepted_input",
              "ephemeris", "detection_evaluated"}
    failure = report.get("failure")
    if status == "failed" and stage in ("input", "fits", "report") and (
        (stage == "input") == (source is None)
    ) and set(report) == common | {"failure"} and isinstance(failure, str) and re.fullmatch(
        r"[A-Za-z0-9_]{1,80}", failure
    ):
        return "transfer_failed" if stage == "input" else "report_failed"
    science = report.get("science")
    if (
        status in ("completed", "inconclusive") and stage == "report"
        and source is not None and isinstance(science, dict) and science.get("status") == status
        and set(report) == common | {"science"}
    ):
        return f"science_{status}"
    raise ValueError("Inconsistent terminal report")


def evidence_members(identity, *, supervisor_outcome, report=None):
    """Emit the exact allowed file set; never inspect a scratch directory."""
    if supervisor_outcome == "interrupted" and report is None:
        status = "interrupted_no_report"
    elif supervisor_outcome == "worker_returned" and report is not None:
        status = _worker_status(report)
    else:
        raise ValueError("Unverified supervisor/report combination")
    record = {
        "schema": "oal-fits-007-terminal-v1",
        "identity": identity.checked(),
        "supervisor_outcome": supervisor_outcome,
        "classification": status,
        "report_sha256": None if report is None else sha256(report).hexdigest(),
    }
    encoded = (json.dumps(record, sort_keys=True) + "\n").encode("ascii")
    result = {RECORD: encoded}
    if report is not None:
        result[REPORT] = report
    return result


def verify_archive(raw, *, artifact_sha256, identity):
    """Verify an exact ZIP receipt and return classification, not a discovery.

    The expected identity and digest must come from independently verified
    GitHub request, claim, workflow-run and artifact records, not from the ZIP.
    A completely missing artifact cannot be verified or replaced by this code.
    Do not extract or rewrite the ZIP; preserve the verified original bytes.
    """
    if (
        type(raw) is not bytes or not 0 < len(raw) <= ZIP_CAP
        or not _digest(artifact_sha256) or sha256(raw).hexdigest() != artifact_sha256
    ):
        raise ValueError("Missing, oversized or mismatched ZIP receipt")
    identity.checked()
    caps = {RECORD: RECORD_CAP, REPORT: REPORT_CAP}
    with ZipFile(BytesIO(raw)) as archive:
        infos = archive.infolist()
        names = {info.filename for info in infos}
        if len(names) != len(infos) or names not in ({RECORD}, {RECORD, REPORT}):
            raise ValueError("Unexpected or duplicate ZIP members")
        contents = {}
        for info in infos:
            cap = caps[info.filename]
            if (
                info.orig_filename != info.filename or info.is_dir()
                or stat.S_ISLNK(info.external_attr >> 16) or info.flag_bits & 1
                or info.compress_type not in (ZIP_DEFLATED, ZIP_STORED)
                or not 0 < info.file_size <= cap
            ):
                raise ValueError("Unsafe evidence ZIP member")
            with archive.open(info) as member:
                data = member.read(cap + 1)
            if len(data) != info.file_size:
                raise ValueError("Evidence ZIP member size mismatch")
            contents[info.filename] = data
    record = _mapping(contents[RECORD], RECORD_CAP)
    # Compare canonical bytes, including types and the report digest.
    expected = evidence_members(identity, supervisor_outcome=record["supervisor_outcome"],
                                report=contents.get(REPORT))
    if contents != expected:
        raise ValueError("Archive identity, report digest or classification mismatch")
    return record["classification"]
