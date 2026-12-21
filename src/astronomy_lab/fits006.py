"""One fixed FITS pilot. Only the separately authorized owner queue merge admits it."""
from base64 import b64decode
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from importlib.metadata import distributions
from io import BytesIO
from pathlib import Path
from urllib.request import HTTPRedirectHandler, Request, build_opener
import argparse
import ctypes
import json
import math
import os
import platform
import re
import resource
import selectors
import signal
import subprocess
import sys
import time
import zipfile

REPO = "cryptomanxxx/debatt-ai-open-astronomy-lab"
OWNER_ID = "48676920"
ID = "oal-fits-006"
REQUEST = f"research/queue/{ID}.json"
URI = "mast:TESS/product/tess2018334225938-s0005-1-4-0125-s_ffic.fits"
EXPECTED_BYTES = 35_547_840
PAYLOAD = 40 * 1024**2
SCRATCH = 48 * 1024**2
EVIDENCE_CAP = 1024**2
LOG_CAP = 64 * 1024
WALL, CPU, MEMORY = 180, 60, 2 * 1024**3
ZIP_SHA = "6f3c9702067bc672848026787c3584701e66f0d1960a4e2ceb2c2e91a6dcc5ed"
HORIZONS_SHA = "c7bbfbebab1cff709810619a313c816980ca65cb11b9642a8861f99c667c64aa"
HORIZONS_ZIP = "research/archive/experiment-001/original.zip.b64"
HYPOTHESIS = "One calibrated TESS exposure has usable timing and celestial WCS for Sedna mapping."
ACCEPTANCE = "Verify identity, FITS integrity, timing and WCS; keep ambiguous mapping inconclusive; no detection claim."


def utcnow():
    return datetime.now(timezone.utc).isoformat()


def revision(s):
    if not isinstance(s, str) or not re.fullmatch(r"[a-f0-9]{40}", s) or s == "0" * 40:
        raise ValueError("Invalid revision")
    return s


def exact_request(base):
    return {"schema_version": 1, "kind": "fits-smoke-v1", "id": ID,
            "base_revision": revision(base), "uri": URI,
            "hypothesis": HYPOTHESIS, "acceptance": ACCEPTANCE,
            "limits": {"response_bytes": PAYLOAD, "scratch_bytes": SCRATCH,
                       "evidence_bytes": EVIDENCE_CAP, "wall_seconds": WALL,
                       "cpu_seconds": CPU, "address_space_bytes": MEMORY,
                       "paid_resources": False}}


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON key")
        result[key] = value
    return result


def normalized(data):
    return json.dumps(data, sort_keys=True, indent=2, allow_nan=False).encode() + b"\n"


def small_read(path, cap=65536):
    if path.is_symlink() or not path.is_file():
        raise ValueError("Expected regular evidence file")
    with path.open("rb") as stream:
        raw = stream.read(cap + 1)
    if len(raw) > cap:
        raise ValueError("Record too large")
    return raw


def decode(raw):
    return json.loads(raw, object_pairs_hook=unique)


def selected(root, before, after):
    revision(before)
    revision(after)

    def git(*args):
        return subprocess.check_output(["git", "-C", str(root), *args], text=True,
                                       timeout=15).strip()

    if git("rev-parse", "HEAD") != after:
        raise ValueError("Wrong checkout")
    if git("rev-list", "--parents", "-n", "1", after).split() != [after, before]:
        raise ValueError("Need one squash commit on the approved base")
    if git("status", "--porcelain", "--untracked-files=all"):
        raise ValueError("Checkout not clean")
    if git("diff", "--no-renames", "--name-status", before, after) != "A\t" + REQUEST:
        raise ValueError("Only one new fixed FITS request may be added")
    if git("log", "-1", "--format=%H", before, "--", REQUEST):
        raise ValueError("Historical request reuse forbidden")
    raw = small_read(root / REQUEST, 8192)
    if normalized(decode(raw)) != normalized(exact_request(before)):
        raise ValueError("Request does not match the fixed experiment")
    return raw


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        raise ValueError("Unexpected redirect")


def api(token, path, *, payload=None, expected=200):
    req = Request("https://api.github.com/repos/" + REPO + "/" + path,
                  data=None if payload is None else normalized(payload),
                  headers={"Authorization": "Bearer " + token,
                           "Accept": "application/vnd.github+json",
                           "Content-Type": "application/json",
                           "X-GitHub-Api-Version": "2022-11-28"})
    with build_opener(NoRedirect()).open(req, timeout=15) as result:
        if result.status != expected:
            raise ValueError("Unexpected GitHub receipt")
        data = result.read(262145)
    if len(data) > 262144:
        raise ValueError("Oversized GitHub receipt")
    return decode(data)


def claim(token, sha):
    pulls = api(token, f"commits/{sha}/pulls")
    choices = [p for p in pulls if p.get("state") == "closed"
               and p.get("merge_commit_sha") == sha and type(p.get("number")) is int]
    if len(choices) != 1:
        raise ValueError("Expected one associated owner-approved pull request")
    pr = api(token, f"pulls/{choices[0]['number']}")
    if (pr.get("merged") is not True or pr.get("merge_commit_sha") != sha
            or str((pr.get("merged_by") or {}).get("id")) != OWNER_ID
            or pr.get("base", {}).get("ref") != "main"
            or pr.get("base", {}).get("repo", {}).get("full_name") != REPO):
        raise ValueError("Owner squash merge not verified")
    ref = f"refs/tags/oal-claim/{ID}"
    result = api(token, "git/refs", payload={"ref": ref, "sha": sha}, expected=201)
    if (result.get("ref") != ref or result.get("object", {}).get("sha") != sha
            or result.get("object", {}).get("type") != "commit"):
        raise ValueError("Claim receipt mismatch")
    return pr["number"]


def context():
    env = os.environ
    wanted = {"GITHUB_REPOSITORY": REPO, "GITHUB_REF": "refs/heads/main",
              "GITHUB_EVENT_NAME": "push", "GITHUB_ACTOR_ID": OWNER_ID,
              "GITHUB_RUN_ATTEMPT": "1", "GITHUB_ACTIONS": "true"}
    if any(env.get(k) != v for k, v in wanted.items()):
        raise ValueError("Not the authorized first owner-push context")
    return revision(env["BEFORE"]), revision(env["GITHUB_SHA"])


def output(key, value):
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as stream:
        stream.write(f"{key}={value}\n")


def file_digest(path, cap):
    if path.is_symlink() or not path.is_file():
        raise ValueError("Expected regular data file")
    size, h = 0, sha256()
    with path.open("rb") as stream:
        while piece := stream.read(65536):
            size += len(piece)
            if size > cap:
                raise ValueError("Unexpected file size")
            h.update(piece)
    return {"bytes": size, "sha256": h.hexdigest()}


def syncdir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def atomic(path, data):
    raw = normalized(data)
    if len(raw) > 65536:
        raise ValueError("Evidence record too large")
    staged = path.with_suffix(".tmp")
    with staged.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(staged, path)
    syncdir(path.parent)


def proof(path, data):
    # Separate marker creation from later processing; no implicit retry.
    with path.open("xb") as stream:
        stream.write(normalized(data))
        stream.flush()
        os.fsync(stream.fileno())
    syncdir(path.parent)


def limits(parent_pid):
    # Linux: kill worker if its parent disappears before the normal timeout handler.
    if ctypes.CDLL(None, use_errno=True).prctl(1, signal.SIGKILL, 0, 0, 0) != 0:
        os._exit(125)
    if os.getppid() != parent_pid:
        os._exit(125)
    for k, value in ((resource.RLIMIT_CPU, CPU), (resource.RLIMIT_AS, MEMORY),
                     (resource.RLIMIT_FSIZE, PAYLOAD), (resource.RLIMIT_CORE, 0)):
        resource.setrlimit(k, (value, value))
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})


def ensure_scratch(root):
    if root.is_symlink() or not root.is_mount():
        raise ValueError("Missing isolated mount")
    stat = os.statvfs(root)
    if not PAYLOAD < stat.f_blocks * stat.f_frsize <= SCRATCH:
        raise ValueError("Scratch mount budget not enforced")
    resolved = str(root.resolve())
    if not any(row.split()[4] == resolved and row.split(" - ", 1)[1].split()[0] == "tmpfs"
               for row in Path("/proc/self/mountinfo").read_text().splitlines()):
        raise ValueError("Scratch must be a dedicated tmpfs")


def worker_paths(scratch):
    return scratch / "evidence", scratch / "worker", scratch / "result"


def terminal(scratch, ident, outcome):
    evidence, work, result = worker_paths(scratch)
    journal, final = evidence / "cleanup.json", evidence / "terminal.json"
    if final.exists():
        saved = decode(small_read(final))
        if saved.get("authorization") != ident:
            raise ValueError("Terminal identity mismatch")
        destination = result / "observation.fits"
        if saved["published_raw"]:
            expected = {key: saved["file"][key] for key in ("bytes", "sha256")}
            if file_digest(destination, PAYLOAD) != expected:
                raise ValueError("Published image no longer matches terminal record")
        elif destination.exists() or destination.is_symlink():
            raise ValueError("Unexpected published FITS")
        return saved
    # The benchmark parent never invents success after runner or supervisor failure.
    partial = work / "observation.partial"
    staged_image = work / "observation.fits"
    decision = None
    if journal.exists():
        decision = decode(small_read(journal))
        if decision.get("authorization") != ident:
            raise ValueError("Cleanup identity mismatch")
    if decision is None:
        candidates = [p for p in (partial, staged_image) if p.exists() or p.is_symlink()]
        if len(candidates) > 1:
            raise ValueError("Conflicting staged files")
        f = candidates[0] if candidates else None
        keep = (outcome.get("worker_verified") is True
                and outcome["status"] in {"completed", "inconclusive"} and f == staged_image)
        rec = {"authorization": ident, **outcome, "published_raw": False}
        if f is not None:
            data = file_digest(f, PAYLOAD)
            rec["file"] = {"name": f.name, **data}
            if keep and (data["bytes"] != EXPECTED_BYTES
                         or data["sha256"] != outcome.get("download_sha256")):
                keep = False
                rec.update(status="inconclusive", reason="Downloaded file differs from worker receipt")
            rec["published_raw"] = keep
        if outcome["status"] in {"completed", "inconclusive"} and not keep:
            rec.update(status="inconclusive", reason=rec.get("reason", "No verified raw file"))
        atomic(journal, rec)
        decision = rec

    info = decision.get("file")
    if info:
        if info["name"] not in {"observation.partial", "observation.fits"}:
            raise ValueError("Unexpected cleanup target")
        f = work / info["name"]
        destination = result / "observation.fits"
        want = {k: info[k] for k in ("bytes", "sha256")}
        if decision["published_raw"]:
            if f.exists():
                if destination.exists() or file_digest(f, PAYLOAD) != want:
                    raise ValueError("Publication conflicts with journal")
                os.replace(f, destination)
                syncdir(work)
                syncdir(result)
            if file_digest(destination, PAYLOAD) != want:
                raise ValueError("Published file conflicts with journal")
        elif f.exists() or f.is_symlink():
            if file_digest(f, PAYLOAD) != want:
                raise ValueError("Partial conflicts with journal; leave it untouched")
            f.unlink()
            syncdir(work)
    if (not decision["published_raw"] and
            ((result / "observation.fits").exists() or (result / "observation.fits").is_symlink())):
        raise ValueError("Unexpected published FITS")
    atomic(final, decision)
    return decision


def metadata_snapshot(scratch, authorization):
    ev, _, result = worker_paths(scratch)
    ev.mkdir(mode=0o700)
    result.mkdir(mode=0o700)
    proof(ev / "authorization.json", authorization)


def worker_versions(ev):
    proof(ev / "versions.json", {"python": sys.version, "platform": platform.platform(),
                                  "distributions": sorted((d.metadata["Name"], d.version)
                                                          for d in distributions()
                                                          if d.metadata.get("Name"))})


def supervise(child, log_path, deadline):
    marker = b"\n[worker log truncated]\n"
    written = 0
    truncated = False
    timed_out = False
    with log_path.open("xb") as log, selectors.DefaultSelector() as selector:
        selector.register(child.stdout, selectors.EVENT_READ)
        while True:
            left = deadline - time.monotonic()
            if left <= 0 or not selector.select(left):
                timed_out = True
                break
            chunk = os.read(child.stdout.fileno(), 8192)
            if not chunk:
                break
            room = LOG_CAP - len(marker) - written
            if room > 0:
                piece = chunk[:room]
                log.write(piece)
                written += len(piece)
            if len(chunk) > room and not truncated:
                log.write(marker)
                truncated = True
            log.flush()
        if not timed_out:
            try:
                child.wait(timeout=max(0, deadline - time.monotonic()))
            except subprocess.TimeoutExpired:
                timed_out = True
        if timed_out:
            try:
                os.killpg(child.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            child.wait()
        log.flush()
        os.fsync(log.fileno())
    return child.returncode, timed_out


def execute(root, scratch, identity):
    ev, _, _ = worker_paths(scratch)
    proof(ev / "worker-attempt.json", {"started_utc": utcnow(), "authorization": identity})
    worker_versions(ev)
    env = {"PATH": os.defpath, "HOME": str(scratch), "TMPDIR": str(scratch),
           "PYTHONPATH": str(root / "src"), "PYTHONDONTWRITEBYTECODE": "1",
           "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1", "MKL_NUM_THREADS": "1",
           "OAL_FITS_CHILD": ID}
    if "LD_LIBRARY_PATH" in os.environ:
        env["LD_LIBRARY_PATH"] = os.environ["LD_LIBRARY_PATH"]
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    started = time.monotonic()
    ppid = os.getpid()
    with subprocess.Popen([sys.executable, "-m", "astronomy_lab.fits006",
                           "worker", str(scratch)], cwd=root, env=env,
                          start_new_session=True, preexec_fn=lambda: limits(ppid),
                          stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT) as child:
        code, timed_out = supervise(child, ev / "worker.log", started + WALL)
    if timed_out:
        outcome = {"status": "timeout", "reason": "Scientific worker exceeded wall limit"}
    else:
        outcome = decode(small_read(ev / "worker.json")) if (ev / "worker.json").is_file() else {}
        if code != 0 or outcome.get("status") not in {"completed", "inconclusive"}:
            outcome = {"status": "failed", "reason": outcome.get("reason", "Worker failed")}
        else:
            outcome["worker_verified"] = True
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    outcome.update(returncode=code, finished_utc=utcnow(),
                   wall_seconds=round(time.monotonic() - started, 3),
                   cpu_seconds=round(after.ru_utime + after.ru_stime -
                                     before.ru_utime - before.ru_stime, 3),
                   max_rss_kib_linux=after.ru_maxrss)
    return terminal(scratch, identity, outcome)


def archive_ephemeris(root):
    blob = b64decode(b"".join(small_read(root / HORIZONS_ZIP, 32768).split()), validate=True)
    if sha256(blob).hexdigest() != ZIP_SHA:
        raise ValueError("Untrusted Horizons ZIP")
    with zipfile.ZipFile(BytesIO(blob)) as z:
        with z.open("responses/horizons.json") as entry:
            raw = entry.read(32769)
    if len(raw) > 32768 or sha256(raw).hexdigest() != HORIZONS_SHA:
        raise ValueError("Untrusted Horizons response")
    table = decode(raw)["result"]
    producer = ("Target body name: 90377 Sedna", "Center body name: TESS (spacecraft) (-95)",
                "Date__(UT)__HR:MN     R.A._____(ICRF)_____DEC")
    if not all(x in table for x in producer):
        raise ValueError("Wrong Horizons frame or target")
    positions = []
    for row in table.split("$$SOE", 1)[1].split("$$EOE", 1)[0].strip().splitlines():
        day, hm, ah, am, asec, deg, minute, sec = row.split()
        utc = datetime.strptime(day + " " + hm, "%Y-%b-%d %H:%M").replace(tzinfo=timezone.utc)
        ra = (float(ah) + float(am)/60 + float(asec)/3600)*15
        de = (abs(float(deg)) + float(minute)/60 + float(sec)/3600)*(-1 if deg.startswith("-") else 1)
        positions.append((utc, ra, de))
    return positions


def bracket(epoch, positions):
    for (a, ar, ad), (b, br, bd) in zip(positions, positions[1:]):
        if a <= epoch <= b:
            fraction = (epoch-a)/(b-a)
            delta = (br-ar+180) % 360-180
            return (ar+fraction*delta) % 360, ad+fraction*(bd-ad)
    raise ValueError("Exposure not bracketed by archived ephemeris")


def isoscience(path, root, *, spoc=False):
    from astropy.coordinates import SkyCoord
    from astropy.io import fits
    from astropy.time import Time
    from astropy.wcs import WCS, WcsError, NoConvergence
    from astropy.utils import data, iers
    data.conf.allow_internet = False
    iers.conf.auto_download = False
    keys = ("DATE-OBS", "DATE-END", "TSTART", "TSTOP", "TIMESYS", "TIMEREF", "TIMEUNIT",
            "BJDREFI", "BJDREFF", "DQUALITY", "QUALITY", "DATA_REL", "PROCVER", "SIMDATA",
            "SCIROWS", "SCIROWE", "SCICOLS", "SCICOLE", "TASSIGN", "RADESYS")
    if spoc:
        from astronomy_lab import spoc_ffi
        keys += ("BARYCORR",) + tuple(key for pair in spoc_ffi.COLUMNS for key in pair)
    with fits.open(path, lazy_load_hdus=False, memmap=True) as hdus:
        hdus.verify("exception")
        if len(hdus) < 2 or not isinstance(hdus[1], fits.ImageHDU):
            raise ValueError("Missing expected science image extension")
        a, b = hdus[0].header, hdus[1].header
        for key, expected in (("SECTOR", 5), ("CAMERA", 1), ("CCD", 4)):
            vals = [header[key] for header in (a, b) if key in header]
            if not vals or any(type(v) is not int or v != expected for v in vals):
                raise ValueError(f"{key} identity mismatch")
        for h in (a, b):
            if h.get("SIMDATA") is True:
                raise ValueError("Unexpected simulated image")
        if not any(h.get("TELESCOP") == "TESS" for h in (a, b)):
            raise ValueError("Not a TESS exposure")
        def select(key):
            value = b.get(key, a.get(key))
            if isinstance(value, float) and not math.isfinite(value):
                return None
            if type(value) in (str, bool, int, float) or value is None:
                return value
            return None
        h = {key: select(key) for key in keys}
        details = {"status": "inconclusive", "header": h,
                   "checksum_keywords_present": [{"checksum": "CHECKSUM" in x.header,
                                                  "datasum": "DATASUM" in x.header} for x in hdus],
                   "semantic": "Predicted position only; no photometry or detection"}
        for x in hdus:
            if ("CHECKSUM" in x.header and x.verify_checksum() != 1
                    or "DATASUM" in x.header and x.verify_datasum() != 1):
                raise ValueError("FITS internal checksum mismatch")
        try:
            if b.get("NAXIS") != 2 or min(b["NAXIS1"], b["NAXIS2"]) <= 0:
                raise ValueError("Invalid image dimensions")
            header_wcs = WCS(b).celestial
            if header_wcs.pixel_n_dim != 2 or not header_wcs.has_celestial:
                raise ValueError("Need a 2D celestial WCS")
            bounds = [int(h[k]) for k in ("SCICOLS", "SCICOLE", "SCIROWS", "SCIROWE")
                      if type(h[k]) is int]
            if len(bounds) != 4 or not (1 <= bounds[0] <= bounds[1] <= b["NAXIS1"]
                                         and 1 <= bounds[2] <= bounds[3] <= b["NAXIS2"]):
                bounds = None
            # Nominal calendar comparison only where parsing and interval are explicit.
            if spoc:
                spoc_ffi.require_consistent_cards(a, b)
                columns, rows = spoc_ffi.active_ranges(h, b["NAXIS1"], b["NAXIS2"])
                details["active_bounds_fits_one_origin"] = {"columns_by_output": columns, "rows": rows}
                details["timing"] = {}
                epoch = spoc_ffi.spacecraft_midpoint(h, details["timing"])
            else:
                dates = [datetime.fromisoformat(h[k].replace("Z", "+00:00"))
                         for k in ("DATE-OBS", "DATE-END")]
                explicit_utc = all(d.tzinfo is not None and d.utcoffset() == timedelta(0)
                                   for d in dates)
                if any(d.tzinfo is not None and d.utcoffset() != timedelta(0) for d in dates):
                    raise ValueError("Unexpected calendar timezone")
                dates = [d.replace(tzinfo=timezone.utc) for d in dates]
                if not 0 < (dates[1]-dates[0]).total_seconds() <= 3600:
                    raise ValueError("Unexpected exposure duration")
                times = [h["TSTART"], h["TSTOP"]]
                if h["TIMEUNIT"] != "d" or not all(type(v) in (int,float) for v in times):
                    raise ValueError("Missing usable numeric timing metadata")
                if not (0 < times[1]-times[0] <= 1/24 + 1e-8):
                    raise ValueError("Invalid numeric exposure interval")
                if any(a.get(k) is not None and b.get(k) is not None and a[k] != b[k]
                       for k in ("DATE-OBS", "DATE-END", "TIMESYS", "TIMEREF")):
                    raise ValueError("Contradictory timing headers")
                epoch = dates[0] + (dates[1]-dates[0])/2
            nominal = datetime(2018, 11, 30, 22, 59, 38, tzinfo=timezone.utc)
            if abs((epoch-nominal).total_seconds()) > 7200:
                raise ValueError("Exposure does not match the fixed filename time neighborhood")
            ra, dec = bracket(epoch, archive_ephemeris(root))
            coord = SkyCoord(ra, dec, unit="deg", frame="icrs")
            x, y = map(float, header_wcs.world_to_pixel(coord))
            if not all(map(math.isfinite, (x, y))):
                raise ValueError("Nonfinite sky-to-pixel")
            rx, ry = map(float, header_wcs.world_to_pixel(header_wcs.pixel_to_world(x, y)))
            residual = math.hypot(rx-x, ry-y)
            if not math.isfinite(residual) or residual > 0.01:
                raise ValueError("WCS round trip failed")
            padded = -0.5 <= x < b["NAXIS1"]-0.5 and -0.5 <= y < b["NAXIS2"]-0.5
            active = (None if bounds is None else
                      bounds[0]-1.5 <= x < bounds[1]-0.5 and bounds[2]-1.5 <= y < bounds[3]-0.5)
            details["mapping"] = {"utc_nominal_midpoint": epoch.isoformat(), "ra_icrf_deg": ra,
                                  "dec_icrf_deg": dec, "pixel_zero_origin": [x,y],
                                  "roundtrip_px": residual, "within_image_array": padded,
                                  "within_active_rectangle": active, "active_mask_verified": False}
            if spoc:
                details["mapping"]["spacecraft_utc_midpoint"] = epoch.isoformat()
                details["mapping"].pop("utc_nominal_midpoint")
                details["mapping"]["within_active_rectangle"] = None
                active = (rows[0]-1.5 <= y < rows[1]-0.5
                          and any(lo-1.5 <= x < hi-0.5 for lo, hi in columns))
                details["mapping"]["within_active_output_bounds"] = active
                local_utc = True  # Both UTC endpoints were independently reconciled.
            else:
                ref = [h["BJDREFI"], h["BJDREFF"]]
                local_utc = (h["TIMESYS"] == "UTC" and h["TIMEREF"] in {"LOCAL", "SPACECRAFT"}
                             and explicit_utc and all(type(v) in (int, float) for v in ref))
                if local_utc:
                    reference_errors = [
                        abs(float((Time(ref[0], ref[1]+offset, format="jd", scale="utc")
                                   - Time(day)).sec))
                        for day, offset in zip(dates, times)
                    ]
                    details["mapping"]["calendar_numeric_error_seconds"] = reference_errors
                    local_utc = all(math.isfinite(x) and x <= 2 for x in reference_errors)
            if not local_utc or active is None or type(h.get("DQUALITY")) is not int or h["DQUALITY"] != 0:
                details["reason"] = "Time-reference reconciliation, active bounds or quality requires review"
            elif not active:
                details["reason"] = "Predicted position outside active science bounds"
            else:
                details["status"] = "completed"
        except (ValueError, KeyError, TypeError, AttributeError, WcsError, NoConvergence, OverflowError) as exc:
            details["reason"] = str(exc)[:240]
        return details


def worker(scratch):
    ev, work, _ = worker_paths(scratch)
    if os.environ.get("OAL_FITS_CHILD") != ID:
        raise ValueError("Internal worker only")
    ensure_scratch(scratch)
    ident = decode(small_read(ev / "authorization.json"))
    attempt = decode(small_read(ev / "worker-attempt.json"))
    if (ident.get("id") != ID or ident.get("uri") != URI
            or attempt.get("authorization") != ident):
        raise ValueError("Missing or conflicting approved worker identity")
    from astronomy_lab.retrieval import retrieve
    try:
        r = retrieve(URI, work / "observation.fits", PAYLOAD)
        if r["bytes"] != EXPECTED_BYTES:
            report = {"status": "inconclusive", "reason": "Unexpected product size"}
        else:
            report = isoscience(work / "observation.fits", Path.cwd())
        report.update(download_sha256=r["sha256"], download_bytes=r["bytes"])
    except Exception as exc:
        report = {"status": "failed", "reason": f"{type(exc).__name__}: {exc}"[:240]}
    atomic(ev / "worker.json", report)
    return int(report["status"] == "failed")


def copy_worker_manifest(scratch):
    ev, work, _ = worker_paths(scratch)
    f = work / "manifest.json"
    target = ev / "retrieval.json"
    if f.is_file() and not target.exists():
        atomic(target, decode(small_read(f)))


def bound_evidence(scratch):
    ev, _, _ = worker_paths(scratch)
    permitted = {"authorization.json", "versions.json", "worker-attempt.json",
                 "worker.json", "worker.log", "terminal.json", "cleanup.json", "retrieval.json"}
    entries = list(ev.iterdir())
    if any(p.name not in permitted or p.is_symlink() or not p.is_file() for p in entries):
        raise ValueError("Unexpected evidence files")
    if sum(p.stat().st_size for p in entries) > EVIDENCE_CAP:
        raise ValueError("Evidence exceeds its budget")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["template", "admit", "init", "run", "recover", "worker"])
    parser.add_argument("argument", nargs="?")
    args = parser.parse_args()
    if args.mode == "template":
        sys.stdout.buffer.write(normalized(exact_request(args.argument)))
        return 0
    if args.mode == "worker":
        return worker(Path(args.argument))
    before, after = context()
    root = Path.cwd()
    raw = selected(root, before, after)
    digest = sha256(raw).hexdigest()
    if args.mode == "admit":
        number = claim(os.environ.pop("CLAIM_TOKEN"), after)
        output("admitted", "true")
        output("request_sha256", digest)
        output("admission_sha", after)
        output("owner_pr", number)
        return 0
    if os.environ.get("ADMISSION_SHA") != after or os.environ.get("REQUEST_SHA256") != digest:
        raise ValueError("Admission receipt does not match the push")
    owner_pr = os.environ.get("OWNER_PR", "")
    if not re.fullmatch(r"[1-9][0-9]{0,18}", owner_pr):
        raise ValueError("Missing owner approval receipt")
    ident = {"id": ID, "base_revision": before, "revision": after,
             "request_sha256": digest, "owner_pr": int(owner_pr), "uri": URI}
    scratch = Path(os.environ["RUNNER_TEMP"]) / ID
    ensure_scratch(scratch)
    ev, _, _ = worker_paths(scratch)
    if args.mode == "init":
        metadata_snapshot(scratch, ident)
        return 0
    if decode(small_read(ev / "authorization.json")) != ident:
        raise ValueError("On-disk authorization mismatch")
    if args.mode == "run":
        result = execute(root, scratch, ident)
    else:
        # A previous process may have stopped before replacing one of these known,
        # bounded staging records. Keep final records and the cleanup journal.
        for name in ("worker.tmp", "cleanup.tmp", "terminal.tmp", "retrieval.tmp"):
            staging = ev / name
            if staging.exists() or staging.is_symlink():
                small_read(staging)
                staging.unlink()
        result = terminal(scratch, ident, {"status": "inconclusive",
                                          "reason": "Supervisor did not leave a terminal outcome",
                                          "finished_utc": utcnow()})
    copy_worker_manifest(scratch)
    bound_evidence(scratch)
    if result["published_raw"]:
        output("raw_ready", "true")
    output("evidence_ready", "true")
    print(f"FITS 006 outcome: {result['status']}")
    return int(args.mode == "run" and result["status"] in {"failed", "timeout"})


if __name__ == "__main__":
    raise SystemExit(main())
