# OAL-004: One candidate calibrated FFI (offline preflight)

Scope: `fits-input-preflight`. This is a feasibility record, not a live request, budget approval, or change to a resource ceiling or execution path. No product bytes were downloaded.

## Selection

Use the verified, archived [experiment 004](archive/experiment-004/README.md) product response (ZIP SHA-256 `dd30790e0f94508606318ae9d105ef40b41548c67b0b783a9d49a3fed95db83c`). Select this fixed candidate before seeing its pixels, not by signal strength:

| Field | Archived value |
| --- | --- |
| Product URI | `mast:TESS/product/tess2018334225938-s0005-1-4-0125-s_ffic.fits` |
| Identity | TESS sector 5, camera 1, CCD 4; product observation 61558479, parent 61577643 |
| Product type | Public, SCIENCE/FFIC, calibrated level 2, SPOC `spoc-5.0.20-20201120` |
| Advertised file size | 35547840 bytes (not a measured download or a checksum) |
| Nominal filename time label | 2018-11-30T22:59:38 (time scale and exposure semantics not inferred) |

The [MAST naming schema](https://archive.stsci.edu/missions-and-data/tess/data-products#file-name-schema) defines the label as year/day of year/time. Its nominal calendar date falls inside the [archived observation envelope](SEDNA_COVERAGE_PREFLIGHT.md), between the 30 November and 1 December daily ephemeris samples. This is a timing plausibility check, not a verified time for this individual exposure. The archived response is one page, not an inventory of all exposures.

## What one later smoke test could verify

- Confirm the identical public product and record received bytes and a SHA-256, structural FITS validation and any available archival checksum. Record a size or identity mismatch as inconclusive rather than substituting another product.
- Read instrument identity and quality flags, the science extension and dimensions, and check its celestial WCS for a finite coordinate transform and inverse round trip. Treat image bounds separately from active science pixels and masks.
- Record raw `DATE-OBS`/`DATE-END`, `TIMESYS`, `TIMEUNIT`, `BJDREFI`/`BJDREFF`, `TSTART`/`TSTOP`, and applicable timing corrections if present. The [TESS FFI tutorial](https://heasarc.gsfc.nasa.gov/docs/tess/Full-Frame-Image-Tutorial.html) illustrates TDB/BTJD timing. Do not equate barycentric timestamps with the spacecraft-observer UTC ephemeris. The [release notes](https://heasarc.gsfc.nasa.gov/docs/tess/data_release_notes.html) describe early-sector timing offsets, including zero camera readout offset for camera 1; still verify the actual product revision and headers. Stop at an inconclusive timing result if conventions are unresolved.
- Report suitability, not a Sedna detection. Use no other file and do not retry an approved run automatically.

## Gates before a live request

The [retrieval utility](FITS_RETRIEVAL.md) handles one file, caps persisted payload bytes, rejects redirects and uses a socket timeout. It has no total wall-clock deadline or cumulative network/storage enforcement. The metadata queue and its small ZIP archive are not an execution route for this FFI.

Before requesting owner approval, prove a bounded one-file path offline: external wall-clock stop, bounded temporary and evidence storage, a defined CPU/memory envelope, and recovery of terminal evidence after timeout. Keep full pixels outside Git and retain checksum, selected header metadata, manifest, and logs with a durable reference. A payload limit does not cap all wire traffic. Reconcile the exact approved code revision, product ID, limits and no-paid-resource constraint before any start. For sizing only, the advertised file fits below 40 MiB; no limit is changed or approved by this note.

## Synthetic reproduction of interrupted evidence

Offline only, using the baseline retrieval module with an in-memory opener and no live URL requests. The [archived harness](evidence/ffi-fault-preflight/fault_reproduction.py) and [instrumented rerun](evidence/ffi-fault-preflight/fault_reproduction.json) record the exact revision, Python and kernel versions, process limits and usage, logs, manifests and SHA-256 values. To reproduce, export `src/astronomy_lab/retrieval.py` from the revision recorded in the JSON, then pass that local file and full revision to the harness. The FITS parser was stubbed and never reached. With a 4-byte cap, an 8-byte response was rejected and left a failed manifest with no partial file. In a separate case, the mock supplied four bytes and then stalled; an external two-second process-group watchdog stopped the subprocess. The child's manifest still said `running`, a zero-byte partial-file placeholder existed in the instrumented rerun, and no final FITS was published. These are observed fault-path results, not tests of the real file or a production watchdog. The parent must finalize timeout evidence and handle partial-file recovery before approving a live path.
