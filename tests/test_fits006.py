"""Offline-only checks. No request fixture is placed in the repository queue."""
import json
from pathlib import Path
import subprocess
from datetime import datetime, timezone

import numpy as np
import pytest
from astropy.io import fits
from astropy.wcs import WCS
from astropy.time import Time

from astronomy_lab import fits006 as f


def git(path, *args):
    return subprocess.check_output(["git", "-C", str(path), *args], text=True).strip()


@pytest.fixture
def checkout(tmp_path):
    git(tmp_path, "init", "-q")
    git(tmp_path, "config", "user.name", "Offline test")
    git(tmp_path, "config", "user.email", "test@example.invalid")
    git(tmp_path, "commit", "-qm", "base", "--allow-empty")
    base = git(tmp_path, "rev-parse", "HEAD")
    queue = tmp_path / f.REQUEST
    queue.parent.mkdir(parents=True)
    return tmp_path, base, queue


def stage(root, message="queue"):
    git(root, "add", "-A")
    git(root, "commit", "-qm", message)
    return git(root, "rev-parse", "HEAD")


def test_accept_fixed_request(checkout):
    root, base, queue = checkout
    queue.write_bytes(f.normalized(f.exact_request(base)))
    head = stage(root)
    assert f.selected(root, base, head) == queue.read_bytes()


@pytest.mark.parametrize("change", ["uri", "paid", "limits", "duplicate", "sidecar", "bool", "base"])
def test_admission_fails_closed(checkout, change):
    root, base, queue = checkout
    r = f.exact_request(base)
    if change == "uri":
        r["uri"] += "x"
    if change == "paid":
        r["limits"]["paid_resources"] = True
    if change == "limits":
        r["limits"]["response_bytes"] *= 2
    if change == "sidecar":
        (root / "sidecar.txt").write_text("not a request")
    if change == "bool":
        r["schema_version"] = True
    if change == "base":
        r["base_revision"] = "2" * 40
    data = f.normalized(r)
    if change == "duplicate":
        data = data.replace(b"{", b'{"id":"other",', 1)
    queue.write_bytes(data)
    with pytest.raises(ValueError):
        f.selected(root, base, stage(root))


def test_history_reuse(checkout):
    root, base, queue = checkout
    queue.write_bytes(f.normalized(f.exact_request(base)))
    stage(root)
    queue.unlink()
    new_base = stage(root)
    queue.write_bytes(f.normalized(f.exact_request(new_base)))
    with pytest.raises(ValueError, match="reuse"):
        f.selected(root, new_base, stage(root))


def test_wrong_actor_replay_and_ref(monkeypatch):
    context = {"GITHUB_REPOSITORY": f.REPO, "GITHUB_REF": "refs/heads/main",
               "GITHUB_EVENT_NAME": "push", "GITHUB_ACTOR_ID": f.OWNER_ID,
               "GITHUB_RUN_ATTEMPT": "1", "GITHUB_ACTIONS": "true",
               "BEFORE": "1"*40, "GITHUB_SHA": "2"*40}
    for k,v in context.items():
        monkeypatch.setenv(k,v)
    assert f.context() == ("1"*40, "2"*40)
    for k in ("GITHUB_RUN_ATTEMPT", "GITHUB_ACTOR_ID", "GITHUB_REF", "GITHUB_EVENT_NAME"):
        with monkeypatch.context() as m:
            m.setenv(k, "unexpected")
            with pytest.raises(ValueError):
                f.context()


@pytest.mark.parametrize("owner, good_receipt", [(True,True),(False,True),(True,False)])
def test_claim_checks_owner_and_receipt(monkeypatch, owner, good_receipt):
    sha = "1" * 40
    def stub(token, path, *, payload=None, expected=200):
        if path.endswith("/pulls"):
            return [{"state":"closed","number":42,"merge_commit_sha":sha}]
        if path == "pulls/42":
            return {"number":42, "merged": True, "merge_commit_sha":sha,
                    "merged_by":{"id":int(f.OWNER_ID) if owner else 0},
                    "base":{"ref":"main","repo":{"full_name":f.REPO}}}
        assert owner and path == "git/refs" and expected == 201
        return {"ref":payload["ref"], "object":{"type":"commit",
                "sha":payload["sha"] if good_receipt else "2"*40}}
    monkeypatch.setattr(f, "api", stub)
    if owner and good_receipt:
        assert f.claim("fake", sha) == 42
    else:
        with pytest.raises(ValueError):
            f.claim("fake", sha)


def test_tmpfs_required(tmp_path):
    with pytest.raises(ValueError, match="mount"):
        f.ensure_scratch(tmp_path)


def test_recover_after_removal(tmp_path):
    ident = {"revision":"1"*40}
    f.metadata_snapshot(tmp_path, ident)
    ev, work, result = f.worker_paths(tmp_path)
    work.mkdir()
    part = work / "observation.partial"
    part.write_bytes(b"synthetic")
    rec = {"authorization":ident,"status":"timeout","published_raw":False,
           "file":{"name":part.name, **f.file_digest(part, f.PAYLOAD)}}
    f.atomic(ev / "cleanup.json", rec)
    part.unlink()
    final = f.terminal(tmp_path, ident, {"status":"inconclusive"})
    assert final == rec and not (result / "observation.fits").exists()
    assert f.terminal(tmp_path, ident, {"status":"inconclusive"}) == rec


def test_recovery_does_not_publish_unvalidated_candidate(tmp_path):
    ident = {"revision":"1"*40}
    f.metadata_snapshot(tmp_path, ident)
    e, work, result = f.worker_paths(tmp_path)
    work.mkdir()
    raw = work / "observation.fits"
    raw.write_bytes(b"synthetic")
    rec = f.terminal(tmp_path, ident, {"status":"inconclusive"})
    assert not rec["published_raw"] and not raw.exists() and not list(result.iterdir())


def test_real_supervision_kills_fake_stalled_worker(tmp_path, monkeypatch):
    root = tmp_path / "fake"
    mod = root / "src/astronomy_lab/fits006.py"
    mod.parent.mkdir(parents=True)
    # Force a regular fake package to shadow even a site-installed production package.
    (mod.parent / "__init__.py").write_text("")
    mod.write_text("import sys,time\nfrom pathlib import Path\n"
                   "w=Path(sys.argv[2])/'worker'; w.mkdir()\n"
                   "(w/'observation.partial').write_bytes(b'synthetic')\n"
                   "time.sleep(30)\n")
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    ident = {"revision":"1"*40}
    f.metadata_snapshot(scratch, ident)
    monkeypatch.setattr(f, "WALL", 1)
    result = f.execute(root, scratch, ident)
    assert result["status"] == "timeout" and not result["published_raw"]
    assert result["file"]["bytes"] == len(b"synthetic")
    assert not (scratch / "worker/observation.partial").exists()
    with pytest.raises(FileExistsError):
        f.execute(root, scratch, ident)


def test_archived_ephemeris():
    root = Path(__file__).resolve().parents[1]
    result = f.archive_ephemeris(root)
    assert len(result) == 27 and result[0][0].day == 15
    time = datetime(2018,11,30,12,tzinfo=timezone.utc)
    ra, dec = f.bracket(time, result)
    assert 56 < ra < 58 and 7 < dec < 8


@pytest.mark.parametrize("timing", ["local", "barycentric", "mismatch"])
def test_synthetic_timing_wcs(tmp_path, timing):
    barycentric = timing == "barycentric"
    w = WCS(naxis=2)
    w.wcs.crval = [56.97, 7.62]
    w.wcs.crpix = [40,40]
    w.wcs.cdelt = [-0.01,0.01]
    w.wcs.ctype = ["RA---TAN","DEC--TAN"]
    primary = fits.PrimaryHDU()
    primary.header.update(TELESCOP="TESS",SECTOR=5,CAMERA=1,CCD=4)
    image = fits.ImageHDU(np.zeros((80,80)), header=w.to_header())
    a, b = "2018-11-30T22:30:00", "2018-11-30T23:00:00"
    reference = 2457000
    start, stop = (Time(d, scale="utc").jd - reference for d in (a, b))
    if timing == "mismatch":
        start += 0.1
        stop += 0.1
    image.header.update({"DATE-OBS":a+"Z","DATE-END":b+"Z",
                         "TIMESYS":"TDB" if barycentric else "UTC",
                         "TIMEREF":"SOLARSYSTEM" if barycentric else "LOCAL",
                         "TSTART":start,"TSTOP":stop,"TIMEUNIT":"d","BJDREFI":reference,"BJDREFF":0.0,
                         "DQUALITY":0,"SCICOLS":1,"SCICOLE":80,"SCIROWS":1,"SCIROWE":80})
    file = tmp_path / "synthetic.fits"
    fits.HDUList([primary,image]).writeto(file, checksum=True)
    data = f.isoscience(file, Path(__file__).resolve().parents[1])
    assert data["status"] == ("completed" if timing == "local" else "inconclusive")
    assert data["mapping"]["within_active_rectangle"]
    assert data["mapping"]["roundtrip_px"] < .01
    assert not data["mapping"]["active_mask_verified"]


def test_publication_requires_matching_worker_digest(tmp_path, monkeypatch):
    ident = {"revision": "1"*40}
    f.metadata_snapshot(tmp_path, ident)
    _, work, result = f.worker_paths(tmp_path)
    work.mkdir()
    raw = work / "observation.fits"
    raw.write_bytes(b"fixture")
    monkeypatch.setattr(f, "EXPECTED_BYTES", len(b"fixture"))
    observed = f.file_digest(raw, f.PAYLOAD)
    rec = f.terminal(tmp_path, ident, {"status": "inconclusive", "worker_verified": True,
                                       "download_sha256": observed["sha256"]})
    assert rec["published_raw"] and (result / raw.name).read_bytes() == b"fixture"
    assert f.terminal(tmp_path, ident, {"status": "failed"}) == rec
    (result / raw.name).write_bytes(b"changed")
    with pytest.raises(ValueError, match="terminal record"):
        f.terminal(tmp_path, ident, {"status": "inconclusive"})


def test_wrong_digest_prevents_publication(tmp_path, monkeypatch):
    ident = {"revision": "1"*40}
    f.metadata_snapshot(tmp_path, ident)
    _, work, result = f.worker_paths(tmp_path)
    work.mkdir()
    (work / "observation.fits").write_bytes(b"fixture")
    monkeypatch.setattr(f, "EXPECTED_BYTES", len(b"fixture"))
    rec = f.terminal(tmp_path, ident, {"status": "completed", "worker_verified": True,
                                       "download_sha256": "0"*64})
    assert not list(result.iterdir())
    assert rec["status"] == "inconclusive" and not rec["published_raw"]

def test_production_worker_cannot_use_unmounted_test_scratch(tmp_path, monkeypatch):
    monkeypatch.setenv("OAL_FITS_CHILD", f.ID)
    with pytest.raises(ValueError, match="mount"):
        f.worker(tmp_path)


def test_supervisor_keeps_startup_error_without_worker_manifest(tmp_path):
    root = tmp_path / "fake_startup"
    mod = root / "src/astronomy_lab/fits006.py"
    mod.parent.mkdir(parents=True)
    (mod.parent / "__init__.py").write_text("")
    mod.write_text("raise RuntimeError('synthetic startup fault')\n")
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    ident = {"revision":"1"*40}
    f.metadata_snapshot(scratch, ident)
    result = f.execute(root, scratch, ident)
    assert result["status"] == "failed"
    assert "synthetic startup fault" in (scratch / "evidence/worker.log").read_text()
    f.bound_evidence(scratch)


def test_log_cap_keeps_a_marker_and_drains_excess(tmp_path, monkeypatch):
    root = tmp_path / "fake_noisy"
    mod = root / "src/astronomy_lab/fits006.py"
    mod.parent.mkdir(parents=True)
    (mod.parent / "__init__.py").write_text("")
    mod.write_text("import sys\nprint('x'*200000)\nsys.exit(1)\n")
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    ident = {"revision":"1"*40}
    f.metadata_snapshot(scratch, ident)
    monkeypatch.setattr(f, "LOG_CAP", 4096)
    result = f.execute(root, scratch, ident)
    log = (scratch / "evidence/worker.log").read_bytes()
    assert result["status"] == "failed" and result["returncode"] == 1
    assert len(log) == 4096 and log.endswith(b"[worker log truncated]\n")
    f.bound_evidence(scratch)
