# OAL-004: One-exposure Sedna mirror pilot for review only

**Not an approval, queue request, or launcher.** Proposed new ID: `oal-fits-007`.
Pilot 006 remains a separately archived failure; do not retry that ID or alter its
claim. This proposal is independent of the draft 14-day operating envelope.

- **Dataset:** The single calibrated public TESS Sector 5, camera 1, CCD 4
  exposure [pinned in the mirror preflight](SEDNA_SECTOR5_MIRROR_PREFLIGHT.md).
  Expect exactly 35,547,840 bytes and the listed ETag; calculate the actual
  SHA-256 if the bytes are accepted. No redirect, fallback, alternate image,
  or retry.
- **Hypothesis:** The exposure has usable timing and celestial WCS to place
  Sedna's predicted position on the active image rectangle. Use the hashed
  TESS-observer Horizons ephemeris preserved with experiment 001, not a new
  network lookup.
- **Decision:** Strict FITS identity/integrity; reconcile spacecraft UTC
  against numeric timing, check the archived ephemeris brackets the epoch,
  and require acceptable quality and a celestial WCS round trip within
  0.01 pixel. Missing, ambiguous or unusable timing, bounds, quality, or WCS
  must not be interpreted as positive; report the actual outcome. The WCS
  round trip tests consistency, not absolute astrometric accuracy. No
  photometry, image stacking, or detection is attempted.
- **Proposed ceilings (not authorized):** One application-level attempt,
  at most 40 MiB response body, 48 MiB scratch, 180 s wall time, 60 s CPU,
  2 GiB worker address space, and 1 MiB total evidence (the science JSON alone
  has a 32 KiB cap). Zero incremental cost; do not launch if not established.
  These worker ceilings do not measure total wire bytes, CI billing, or
  account-wide retention. Do not copy the raw-artifact step from pilot 006.
- **Evidence:** Preserve small success, failure, timeout or inconclusive
  records with source, accepted-input hash and bytes (if complete), archive
  revision/hash, runtime/limits, and exact immutable run identity. Treat
  header strings only as data. Raw exposure stays in temporary scratch,
  never a Git commit nor an artifact.

The accompanying Python adapter accepts a supplied one-shot input context
and produces a bounded report. Offline tests exercise representative
completed, inconclusive, and failed outcomes using synthetic FITS and
the real archived ephemeris. No real exposure has been fetched.

### SPOC timing and detector geometry (offline)

[The SPOC FFI schema, Table 4](https://archive.stsci.edu/files/live/sites/mast/files/home/missions-and-data/active-missions/tess/_documents/EXP-TESS-ARC-ICD-TM-0014-Rev-F.pdf#page=23)
documents barycentric BTJD endpoints and UTC calendar cards. Following
[the documented FFI conversion](https://altuson.github.io/tess-asteroids/#time),
subtract the signed CCD-reference `BARYCORR` before converting local TDB
to UTC. Require agreement with both calendar endpoints within 2 s (a
pilot consistency check, not an absolute timing calibration). Interpret
unqualified calendar strings as UTC only under this documented SPOC
convention. Use the resulting spacecraft-time midpoint for the archived
spacecraft-observer ephemeris. Reject duplicate or conflicting timing cards.

Use all four actual per-output column intervals and the science row interval
in FITS 1-based inclusive coordinates. Do not count gaps, buffer or virtual
pixels as active. This checks header geometry, not a per-pixel validity
mask. Missing, conflicting or invalid bounds remain inconclusive.

A synthetic two-image-extension fixture with TAN-SIP WCS exercises the
SPOC path, including signed corrections, independent endpoint checks and
the real archived ephemeris. This does not verify the exact exposure's
header, calibration, quality or pixel content.

**Before any live request:** Review the separate execution and archive
integration: require owner-merged one-file admission on the exact approved
revision, immutable replay claim, enforced worker limits, and report-only
archival including failures. Verify current runner and artifact cost
constraints and the protected claim ruleset. Only then ask for explicit
approval of the exact request and budget. A merge of this review PR cannot
start a job that retrieves the image.

### Report-only evidence handoff (offline)

The pilot 007 verifier is not wired into Archive Manager. The offline handoff
expects only `terminal.json` and, when available, the original `report.json`.
It cross-checks the report digest and ZIP SHA-256 against the independently
supplied run, attempt, workflow, request hash, revision and protected claim.
The production receiver must obtain that identity via GitHub rather than
trusting the worker or archive. It must also check repository, actor,
trigger and artifact metadata and preserve the original ZIP without extracting
or rebuilding it. Existing metadata and pilot 006 archive routes are unchanged.

Worker reports distinguish failed transfer, failed validation/reporting, and
inconclusive or completed science checks. A surviving supervisor may record
an interruption without inventing a report. A missing artifact is unverified
evidence, not a negative astronomy result or authorization to retry. The tests
exercise the same synthetic SPOC FITS through this handoff. No workflow, queue
request, download, upload or archival PR is initiated by the adapter.
