from dataclasses import replace
from hashlib import sha256
from io import BytesIO
from zipfile import ZIP_DEFLATED, ZipFile

import pytest

from astronomy_lab import sedna_mirror_evidence as evidence
from astronomy_lab import sedna_mirror_report as report

IDENTITY = evidence.RunIdentity(
    run_id=987654, run_attempt=1, workflow_path=evidence.WORKFLOW,
    revision="1"*40, request_sha256="2"*64,
    claim_ref=f"refs/tags/oal-claim/{evidence.EXPERIMENT}", claim_revision="1"*40,
)


def _zip(members):
    output = BytesIO()
    with ZipFile(output, "w", compression=ZIP_DEFLATED) as archive:
        for name, value in members.items():
            archive.writestr(name, value)
    return output.getvalue()


def _verify(raw, identity=IDENTITY):
    return evidence.verify_archive(raw, artifact_sha256=sha256(raw).hexdigest(), identity=identity)


def _failed_transfer():
    def unavailable():
        raise TimeoutError("synthetic transport failure; no sockets")
    return report.build_report(unavailable, None)


def test_failed_transfer_is_not_a_science_result_and_is_preserved():
    raw_report = _failed_transfer()
    files = evidence.evidence_members(IDENTITY, supervisor_outcome="worker_returned",
                                      report=raw_report)
    assert files[evidence.REPORT] == raw_report
    raw = _zip(files)
    assert _verify(raw) == "transfer_failed"
    assert raw.count(b"observation.fits") == 0


def test_interrupted_worker_is_not_a_report_or_a_missing_artifact():
    files = evidence.evidence_members(IDENTITY, supervisor_outcome="interrupted")
    assert set(files) == {evidence.RECORD}
    assert _verify(_zip(files)) == "interrupted_no_report"
    with pytest.raises(ValueError, match="ZIP receipt"):
        evidence.verify_archive(None, artifact_sha256="3"*64, identity=IDENTITY)
    with pytest.raises(ValueError, match="supervisor/report"):
        evidence.evidence_members(IDENTITY, supervisor_outcome="worker_returned")
    with pytest.raises(ValueError, match="supervisor/report"):
        evidence.evidence_members(IDENTITY, supervisor_outcome="interrupted",
                                  report=_failed_transfer())


@pytest.mark.parametrize("changed", [
    {"run_id": 987655}, {"run_attempt": 2}, {"workflow_path": "other.yml"},
    {"revision": "4"*40, "claim_revision": "4"*40},
    {"claim_revision": "4"*40}, {"request_sha256": "4"*64}, {"claim_ref": "refs/tags/oal-claim/other"},
])
def test_archive_rejects_mismatched_trusted_identity(changed):
    raw = _zip(evidence.evidence_members(IDENTITY, supervisor_outcome="interrupted"))
    with pytest.raises(ValueError):
        _verify(raw, replace(IDENTITY, **changed))


def test_rejects_raw_members_bad_digest_and_replaced_report():
    files = evidence.evidence_members(IDENTITY, supervisor_outcome="worker_returned",
                                      report=_failed_transfer())
    with pytest.raises(ValueError, match="ZIP receipt"):
        evidence.verify_archive(_zip(files), artifact_sha256="3"*64, identity=IDENTITY)
    with pytest.raises(ValueError, match="ZIP members"):
        _verify(_zip(dict(files, **{"observation.fits": b"synthetic raw"})))
    files[evidence.REPORT] += b" "
    with pytest.raises(ValueError, match="report digest"):
        _verify(_zip(files))


def test_rejects_oversized_member_and_duplicate_member():
    files = evidence.evidence_members(IDENTITY, supervisor_outcome="interrupted")
    oversized = _zip({evidence.RECORD: b"x" * (evidence.RECORD_CAP + 1)})
    with pytest.raises(ValueError, match="ZIP member"):
        _verify(oversized)
    out = BytesIO()
    with ZipFile(out, "w") as archive:
        archive.writestr(evidence.RECORD, files[evidence.RECORD])
        with pytest.warns(UserWarning, match="Duplicate name"):
            archive.writestr(evidence.RECORD, files[evidence.RECORD])
    with pytest.raises(ValueError, match="duplicate ZIP"):
        _verify(out.getvalue())
