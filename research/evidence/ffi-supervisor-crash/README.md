# Synthetic supervisor crash recovery (OAL-004)

This is the follow-up to the [synthetic worker timeout check](../ffi-timeout-finalization/README.md). No FITS input, external requests, production change, or live authorization. Hypothesis: once a validated cleanup intent is durably recorded, another process can recover a synthetic timeout after the supervisor crashes between deleting the partial file and recording terminal status.

## Observed cases

| Injected crash or control | Observed recovery |
| --- | --- |
| Old ordering: delete incomplete fixture, then kill supervisor before terminal record | No intent remains; inconclusive. Recovery does not invent a timeout. |
| Kill supervisor before writing intent | Inconclusive; the partial remains unchanged. |
| Kill after syncing intent, before deleting fixture | Verified partial fingerprint, removed the synthetic fixture, wrote `timeout`. |
| **Kill after deleting fixture, before writing terminal status** | Partial was already absent. Recovered `timeout` from the matched intent with original size and SHA-256. |
| Kill after publishing the terminal record | Verified and kept the existing record. |
| Change partial bytes after recording intent | Refused recovery and preserved the mismatched synthetic partial. |

Each injected crash was a real SIGKILL of the isolated supervisor child at a defined boundary. Repeated recovery after success did not rewrite evidence. The original synthetic worker record was unchanged, and no final FITS appeared. Writes were staged, flushed, atomically replaced and followed by a directory sync; cleanup had its own directory sync. The experiment is not a single atomic transaction.

## Reproducibility and limits

Run `python3 -I research/evidence/ffi-supervisor-crash/supervisor_crash_recovery.py 2f2f1828a4e706ffe41bc786bbd956503d218300` from a local checkout on Linux. The executable fixture creates its own temporary directory and never accepts a data path. See the [archived output](supervisor_crash_recovery.json) for the exact revision and harness/fixture digests, operating environment, limits, resource usage and before/after record snapshots. The reference baseline is the repo state, not an imported production module.

The separate surviving harness holds the expected synthetic identity and fingerprint for verification. A real design would need an independently trusted durable request or run identity across restarts. This is process-crash evidence at the tested boundaries, not proof for power loss, crashes in the middle of a file write, concurrent recovery, a remote archive receipt, or real-runner disk/wire limits. Do not route a live FITS transfer through this evidence harness.
