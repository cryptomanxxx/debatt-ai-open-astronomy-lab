# OAL-004: One-image FITS route, proposed implementation

**Review-only infrastructure. This PR contains no live request. Do not merge the infrastructure without owner approval or submit the later request without a separate, exact approval.** Purpose: run the fixed exposure proposed in the OAL-FITS-006 design, not search for or claim a detection. The existing metadata workflow is unchanged except for excluding this exact request path. It still cannot admit FITS.

## Integration and admission

The new workflow only accepts a push to main adding exactly `research/queue/oal-fits-006.json` in one squash commit. No schedule, manual dispatch, or pull-request trigger exists. It checks the fixed canonical request (URI, base revision, hypothesis, limits and no paid use), rejects historical reuse and dirty checkouts, verifies the GitHub pull request was merged by the owner, and creates the protected claim before any worker starts. The worker runs in a separate read-only job without the claim token. Full SHAs pin GitHub Actions; hash-locked Linux x86_64 wheels pin scientific dependencies. If an admission receipt is missing, ambiguous, or points to a different commit/request, stop. The claim is never updated, deleted, or retried.

After an explicitly approved infrastructure merge and green Main CI, an inert request template can be generated with:

```sh
PYTHONPATH=src python -m astronomy_lab.fits006 template "$(git rev-parse HEAD)"
```

This only prints JSON. A later owner-approved live PR must contain exactly the generated request and nothing else, and must be squash-merged by the owner on the same base. Recheck the claim tag rule, runner and artifact storage availability, and budget before requesting that approval. No generic URL, release changes, alternate product, other modes, or FITS gate bypass.

## Limits, recovery, and interpretation

- Fixed TESS product only, 35,547,840 advertised bytes, and at most one retrieval attempt. The existing downloader rejects redirects and caps persisted payload at 40 MiB (with one excess-byte check). TLS, headers, dependency downloads, GitHub API calls and artifact overhead are not capped by this payload limit.
- Standard GitHub-hosted Linux runner. Scientific scratch is a dedicated 48 MiB tmpfs; no transfer starts if the mount or size check fails. The worker has a 180-second watchdog, 60 CPU seconds, one CPU affinity, 2 GiB virtual memory, zero core dumps and a file-size cap. The execution job has a 10-minute ceiling. Package setup is separate from the scientific scratch/worker ceiling. No paid resources authorized.
- Parent journals publication or cleanup with exact size and SHA-256 before mutating incomplete data; recovery uses that record, never reruns a worker, and fails closed on differences. A missing terminal record with no verified completion becomes inconclusive. Filesystem crash consistency and host-loss recovery are not proven by a tmpfs test; if the runner disappears before uploading evidence, record the missing artifact and claim as incomplete, and do not replay.
- Separately upload bounded evidence (at most 1 MiB, 30 days) and, only when structurally validated and size-matched, verified raw FITS (7 days) outside Git. No raw image is committed. Record the source URI, artifact IDs, checksums and durable small evidence in a reviewed evidence PR after the result, before another request. The transient raw artifact may expire; archive provenance enables a later authorized re-fetch, not a guarantee of upstream retention. The metadata archive workflow does not handle this separate format.
- Evaluate actual FITS identity, structural/internal checksum evidence, recorded timing metadata and a finite celestial WCS round trip. Compare calendar midpoint with the pinned archived spacecraft-observer ephemeris for a **diagnostic predicted position**. Barycentric and ambiguous time references remain inconclusive, and image bounds/active rectangle are not a validated pixel mask. Pixel mapping is not a detection.

## Validation in this implementation PR

Local Linux checks with the hash-pinned scientific wheels: admission validation, mocked GitHub approval and claim receipts, mount rejection, real subprocess timeouts with an offline fake worker, nonpublication of unverified bytes, journal-based recovery, archived Horizons digest/coordinates and synthetic FITS/WCS/time cases. Hosted Actions integration, sudo tmpfs setup on the actual hosted runner, archive transport and the actual TESS header are not proven by the offline suite. The live FITS workflow must not be run by this infrastructure PR.
