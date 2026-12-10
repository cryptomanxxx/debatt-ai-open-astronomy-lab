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
- **Decision:** Strict FITS identity/integrity; reconcile explicit local UTC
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

**Before any live request:** Review the separate execution and archive
integration: require owner-merged one-file admission on the exact approved
revision, immutable replay claim, enforced worker limits, and report-only
archival including failures. Verify current runner and artifact cost
constraints and the protected claim ruleset. Only then ask for explicit
approval of the exact request and budget. A merge of this review PR cannot
start a job that retrieves the image.
