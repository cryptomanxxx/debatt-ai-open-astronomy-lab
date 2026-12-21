"""No test opens a socket or requests the real FITS object."""
import hashlib
import json
from functools import partial
import socket
from email.message import Message
from urllib.error import HTTPError

import pytest

from astronomy_lab import sedna_mirror as mirror, sedna_mirror_report as report_only


@pytest.fixture(autouse=True)
def forbid_sockets(monkeypatch):
    def forbidden(*_args, **_kwargs):
        pytest.fail("offline mirror tests must not use a socket")
    monkeypatch.setattr(socket, "socket", forbidden)


class Response:
    def __init__(self, *, length=None, status=200, url=None, body=None, etag=None):
        self.headers = Message()
        self.headers["Content-Length"] = str(mirror.EXPECTED_BYTES if length is None else length)
        self.headers["ETag"] = mirror.ETAG if etag is None else etag
        self.left = mirror.EXPECTED_BYTES if body is None else body
        self._url = mirror.SOURCE if url is None else url
        self.status = status
        self.closed = False
        self.reads = 0

    def geturl(self):
        return self._url

    def read(self, n):
        self.reads += 1
        assert 0 < n <= mirror.CHUNK
        take = min(n, self.left)
        self.left -= take
        return b"x" * take

    def close(self):
        self.closed = True

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()


class Fake:
    def __init__(self, response):
        self.response = response
        self.requests = []

    def open(self, request, timeout):
        self.requests.append((request, timeout))
        return self.response


@pytest.fixture
def small_shape(monkeypatch):
    # Short chunks exercise multi-read hashing plus the single excess-byte check.
    monkeypatch.setattr(mirror, "EXPECTED_BYTES", 13)
    monkeypatch.setattr(mirror, "CHUNK", 5)


def test_pinned_input_provenance_and_cleanup(tmp_path, small_shape):
    response = Response()
    fake = Fake(response)
    with mirror.temporary_mirror_input(tmp_path, _opener=fake) as (image, report):
        assert image.read() == b"x" * 13
        assert report == {"url": mirror.SOURCE, "etag": mirror.ETAG, "bytes": 13,
                          "sha256": hashlib.sha256(b"x" * 13).hexdigest()}
    assert image.closed and response.closed
    assert list(tmp_path.iterdir()) == []
    [(req, timeout)] = fake.requests
    assert req.get_method() == "GET"
    assert req.full_url == mirror.SOURCE
    assert req.get_header("If-match") == mirror.ETAG
    assert req.get_header("Accept-encoding") == "identity"
    assert timeout == mirror.SOCKET_TIMEOUT


@pytest.mark.parametrize("kwargs", [
    {"status": 206}, {"status": 302}, {"url": "https://other.invalid/file"},
    {"length": 12}, {"length": 14}, {"etag": '"changed"'},
])
def test_bad_identity_is_rejected_before_body(tmp_path, small_shape, kwargs):
    response = Response(**kwargs)
    with pytest.raises(mirror.MirrorRejected), mirror.temporary_mirror_input(
        tmp_path, _opener=Fake(response)
    ):
        pytest.fail("unverified image exposed")
    assert response.reads == 0 and response.closed and list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("header,value", [
    ("Content-Length", "13"), ("ETag", mirror.ETAG),
    ("Content-Encoding", "gzip"), ("Content-Range", "bytes 0-12/13"),
    ("Transfer-Encoding", "chunked"),
])
def test_ambiguous_or_encoded_response_rejected(tmp_path, small_shape, header, value):
    response = Response()
    response.headers[header] = value
    with pytest.raises(mirror.MirrorRejected), mirror.temporary_mirror_input(
        tmp_path, _opener=Fake(response)
    ):
        pytest.fail("unverified image exposed")
    assert response.reads == 0


@pytest.mark.parametrize("header", ["Content-Length", "ETag"])
def test_missing_identity_metadata_is_not_accepted(tmp_path, small_shape, header):
    response = Response()
    del response.headers[header]
    with pytest.raises(mirror.MirrorRejected), mirror.temporary_mirror_input(
        tmp_path, _opener=Fake(response)
    ):
        pytest.fail("unverified image exposed")
    assert response.reads == 0 and response.closed


def test_full_declared_length_uses_bounded_chunks(tmp_path):
    response = Response()
    with mirror.temporary_mirror_input(tmp_path, _opener=Fake(response)) as (image, report):
        assert report["bytes"] == mirror.EXPECTED_BYTES
        assert image.read(1) == b"x"
        assert image.seek(0, 2) == mirror.EXPECTED_BYTES
        assert response.reads > mirror.EXPECTED_BYTES // mirror.CHUNK
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("count,reason", [(12, "Incomplete"), (14, "exceeded")])
def test_short_and_overlong_payloads_never_reach_consumer(tmp_path, small_shape, count, reason):
    response = Response(body=count)
    with pytest.raises(mirror.MirrorRejected, match=reason), mirror.temporary_mirror_input(
        tmp_path, _opener=Fake(response)
    ):
        pytest.fail("unverified image exposed")
    assert response.closed and list(tmp_path.iterdir()) == []


def test_redirect_does_not_produce_a_follow_up_request():
    response = Response(status=302)
    with pytest.raises(mirror.MirrorRejected, match="redirect"):
        mirror._NoRedirect().redirect_request(
            None, response, 302, "", response.headers, "https://other.invalid/"
        )
    assert response.closed and response.reads == 0


def test_http_precondition_failure_is_not_retried(tmp_path):
    response = Response(status=412)
    requests = []
    class PreconditionFailed:
        def open(self, request, timeout):
            requests.append(request)
            raise HTTPError(request.full_url, 412, "Precondition failed", response.headers, response)

    with pytest.raises(mirror.MirrorRejected, match="HTTP 412"), mirror.temporary_mirror_input(
        tmp_path, _opener=PreconditionFailed()
    ):
        pytest.fail("unverified image exposed")
    assert len(requests) == 1 and response.closed and list(tmp_path.iterdir()) == []


def test_cleanup_after_consumer_failure(tmp_path, small_shape):
    with pytest.raises(RuntimeError, match="consumer failure"):
        with mirror.temporary_mirror_input(tmp_path, _opener=Fake(Response())) as (image, _):
            raise RuntimeError("consumer failure")
    assert image.closed and list(tmp_path.iterdir()) == []


def test_oversized_fixed_config_never_requests_source(tmp_path, monkeypatch):
    monkeypatch.setattr(mirror, "EXPECTED_BYTES", mirror.IMAGE_CAP + 1)
    fake = Fake(Response())
    with pytest.raises(mirror.MirrorRejected, match="ceiling"), mirror.temporary_mirror_input(
        tmp_path, _opener=fake
    ):
        pytest.fail("oversized image exposed")
    assert fake.requests == []


@pytest.mark.parametrize(("case", "expected"), [
    ("positive", "completed"), ("negative_string", "completed"),
    ("quality", "inconclusive"), ("camera", "failed"),
    ("missing_correction", "inconclusive"), ("wrong_sign", "inconclusive"),
    ("contradiction", "inconclusive"), ("duplicate", "inconclusive"),
    ("overlap", "inconclusive"), ("gap", "inconclusive"),
    ("legacy_time", "inconclusive"),
])
def test_synthetic_spoc_fits_produces_report_only(tmp_path, monkeypatch, case, expected):
    from io import BytesIO
    from pathlib import Path
    import numpy as np
    from astropy.io import fits
    from astropy.time import Time
    from astropy.wcs import Sip, WCS

    wcs = WCS(naxis=2)
    wcs.wcs.crval = [56.97, 7.62]
    wcs.wcs.crpix = [40, 40]
    wcs.wcs.cdelt = [-0.01, 0.01]
    wcs.wcs.ctype = ["RA---TAN-SIP", "DEC--TAN-SIP"]
    a_poly, b_poly = np.zeros((3, 3)), np.zeros((3, 3))
    a_poly[2, 0], b_poly[0, 2] = 1e-6, -1e-6
    wcs.sip = Sip(a_poly, b_poly, None, None, wcs.wcs.crpix)
    a, b = "2018-11-30T22:30:00", "2018-11-30T23:00:00"
    correction = -.004 if case == "negative_string" else .004
    offsets = (Time([a, b], scale="utc").tdb - Time(2457000, format="jd", scale="tdb")).jd
    primary = fits.PrimaryHDU()
    primary.header.update(TELESCOP="TESS", SECTOR=5, CAMERA=2 if case == "camera" else 1, CCD=4)
    extension = fits.ImageHDU(np.zeros((80, 80), dtype=np.float32), header=wcs.to_header(relax=True))
    extension.header.update({"DATE-OBS": a, "DATE-END": b, "TIMESYS": "TDB",
                             "TIMEREF": "SOLARSYSTEM", "TASSIGN": "SPACECRAFT",
                             "TIMEUNIT": "d", "BJDREFI": 2457000, "BJDREFF": 0.0,
                             "BARYCORR": str(correction) if case == "negative_string" else correction,
                             "DQUALITY": int(case == "quality"), "SCIROWS": 1, "SCIROWE": 80,
                             "SCCSA": 3, "SCCEA": 20, "SCCSB": 21, "SCCEB": 40,
                             "SCCSC": 41, "SCCEC": 60, "SCCSD": 61, "SCCED": 78,
                             "TSTART": offsets[0] + correction,
                             "TSTOP": offsets[1] + correction})
    if case == "missing_correction":
        del extension.header["BARYCORR"]
    elif case == "wrong_sign":
        extension.header["BARYCORR"] = -correction
    elif case == "contradiction":
        primary.header["TSTART"] = offsets[0]
    elif case == "duplicate":
        extension.header.append(("BARYCORR", correction))
    elif case == "overlap":
        extension.header["SCCSC"] = 40
    elif case == "gap":
        extension.header["SCCEB"], extension.header["SCCSC"] = 30, 50
    elif case == "legacy_time":
        extension.header["TIMESYS"], extension.header["TIMEREF"] = "UTC", "LOCAL"
    payload = BytesIO()
    uncertainty = fits.ImageHDU(np.ones((80, 80), dtype=np.float32))
    fits.HDUList([primary, extension, uncertainty]).writeto(payload, checksum=True)
    original = payload.getvalue()
    monkeypatch.setattr(mirror, "EXPECTED_BYTES", len(original))
    payload.seek(0)
    response = Response()
    response.read = payload.read
    root = Path(__file__).resolve().parents[1]
    fake = Fake(response)
    raw = report_only.build_report(partial(mirror.temporary_mirror_input, tmp_path, _opener=fake), root)
    report = json.loads(raw)
    assert report["status"] == expected, report
    assert report["accepted_input"]["sha256"] == hashlib.sha256(original).hexdigest()
    assert report["accepted_input"]["bytes"] == len(original)
    assert report["detection_evaluated"] is False
    if case in {"positive", "negative_string", "quality", "gap"}:
        mapping = report["science"]["mapping"]
        assert mapping["roundtrip_px"] < .01
        assert mapping["spacecraft_utc_midpoint"] == "2018-11-30T22:45:00+00:00"
        assert mapping["within_active_output_bounds"] is (case != "gap")
        assert max(report["science"]["timing"]["endpoint_delta_seconds"]) < .001
    elif expected == "failed":
        assert report["stage"] == "fits" and "science" not in report
    else:
        assert "mapping" not in report["science"]
        if case == "wrong_sign":
            assert min(report["science"]["timing"]["endpoint_delta_seconds"]) > 600
    # The same report bytes, not a stand-in JSON, survive the archive verifier.
    from test_sedna_mirror_evidence import IDENTITY, _verify, _zip
    from astronomy_lab import sedna_mirror_evidence as evidence
    members = evidence.evidence_members(IDENTITY, supervisor_outcome="worker_returned", report=raw)
    assert set(members) == {evidence.RECORD, evidence.REPORT}
    assert members[evidence.REPORT] == raw
    classification = "report_failed" if expected == "failed" else f"science_{expected}"
    assert _verify(_zip(members)) == classification
    assert len(raw) <= report_only.REPORT_CAP
    assert len(fake.requests) == 1
    assert list(tmp_path.iterdir()) == []


def test_bad_input_report_does_not_run_science(tmp_path, small_shape, monkeypatch):
    def forbidden(*_args):
        pytest.fail("science must not inspect rejected input")

    monkeypatch.setattr(report_only, "isoscience", forbidden)
    fake = Fake(Response(status=206))
    report = json.loads(report_only.build_report(
        partial(mirror.temporary_mirror_input, tmp_path, _opener=fake), tmp_path))
    assert report["status"] == "failed" and report["stage"] == "input"
    assert report["accepted_input"] is None and report["detection_evaluated"] is False
    assert len(fake.requests) == 1 and list(tmp_path.iterdir()) == []


def test_oversized_science_report_keeps_only_small_failure(tmp_path, small_shape, monkeypatch):
    monkeypatch.setattr(report_only, "isoscience", lambda *_, **_kw: {
        "status": "completed", "header": "x" * report_only.REPORT_CAP,
    })
    fake = Fake(Response())
    raw = report_only.build_report(partial(mirror.temporary_mirror_input, tmp_path, _opener=fake), tmp_path)
    report = json.loads(raw)
    assert len(raw) <= report_only.REPORT_CAP
    assert report["status"] == "failed" and report["failure"] == "report_size_limit"
    assert "science" not in report and report["accepted_input"]["bytes"] == 13
    assert report["detection_evaluated"] is False
    assert len(fake.requests) == 1 and list(tmp_path.iterdir()) == []
