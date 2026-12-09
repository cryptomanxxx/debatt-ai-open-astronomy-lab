# OAL-004: Proposed one-image TESS smoke test (`oal-fits-006`)

**Proposal for review only. Not a queue request, a new runner, an approved budget, or permission to start.** Draft baseline: `864c108a8f7ccb76dac2aabcb8078b8cc5de7639`. Rebind and reapprove the actual reviewed execution revision before any live run.

## Scientific target

- Exactly one public, calibrated SPOC exposure for TESS sector 5, camera 1, CCD 4: `mast:TESS/product/tess2018334225938-s0005-1-4-0125-s_ffic.fits`. Archived size: **35,547,840 bytes**. Product observation 61558479, parent 61577643. [Selection and provenance](SEDNA_FITS_INPUT_PREFLIGHT.md).
- Hypothesis: the file is a complete calibrated image of the specified detector, with usable exposure timing and celestial WCS to place a predicted Sedna position on that frame. Do not select or substitute another exposure based on image content.
- Pass only if the downloaded bytes, SHA-256, structural integrity, image identity, exposure, and celestial frame can be documented. Require finite sky-to-pixel and inverse transformation on the science extension and distinguish active detector bounds from padding/masks. Record raw timing keywords, timing conventions, epoch conversion and its uncertainty; if these cannot be reconciled with the spacecraft-observer ephemeris, mark the mapping inconclusive. A size/identity mismatch, inaccessible or timed-out transfer, or unavailable WCS is not a pass. No pixel-level detection, stack, blind search, or inference about new objects is part of this test.

## Proposed envelope for a later approval

| Resource | Proposal, not implemented or authorized |
| --- | --- |
| Scope | One unique admission, one fixed MAST data URI, one standard Linux job on the public repo; no automatic retry or substitute product |
| Transfer | One HTTPS response from the approved MAST endpoint; fail closed on redirect; 40 MiB response-payload ceiling with at most a one-byte overflow probe; no claim that this caps total wire bytes |
| Time | 180 seconds end-to-end for the scientific subprocess, 30 seconds socket timeout, 10 minutes for the execution job including dependency setup and artifact upload |
| Compute | One worker, 60 CPU seconds, up to 2 GiB worker address space; lock and record dependencies |
| Storage | No more than 48 MiB in the dedicated run directory, keeping the raw file out of Git; verify an enforceable aggregate limit offline before approving; small published evidence bundle at most 1 MiB |
| Cost | No paid resources or recurring job; reconfirm runner and artifact storage availability before approval |

Keep the full FITS outside Git. Retain the source URI, received digest, headers relevant to verification, revision, Python and package versions, test outcome, actual usage and logs. A temporary Actions artifact alone is not archival; keep a durable small evidence record and the explicit source reference (if the upstream asset later disappears, report that limitation rather than claiming the bytes are retained). The already reviewed [worker-timeout](evidence/ffi-timeout-finalization/README.md) and [supervisor-crash](evidence/ffi-supervisor-crash/README.md) fixtures inform the design but do not validate the proposed runner. A real timeout must finalize or recover without mislabeling a partial file; use a durable run identity independent of the failed supervisor.

## Approval and execution gates

The existing [metadata queue](queue/README.md) admits only small responses and its archive mechanism is not for full FITS files. Do not increase its limits or manually dispatch it. Prefer a separately reviewed, narrow FITS-capable request type inside the owner-merge queue pattern: verify owner attribution, exact request and revision, one durable claim, enforceable run limits, durable small evidence and fail-closed recovery. The repository owner must first authorize the execution/archival boundary change. Then review and verify the actual implementation offline. Only after that, submit a separate, one-file live queue request with the exact implementation revision and confirmed limits for explicit owner approval. No image may be retrieved on approval of this proposal alone.
