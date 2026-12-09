# Offline FITS timeout finalization evidence (OAL-004)

This is a synthetic experiment only, not a workflow, a production execution path, or a request to fetch an actual FITS image. It extends [the earlier fault reproduction](../ffi-fault-preflight/fault_reproduction.json) by checking what an independent parent can retain once the worker has stopped.

## Observations

| Injected case | Child evidence | Verified terminal outcome |
| --- | --- | --- |
| Stall before worker manifest | No worker manifest or partial file | Parent wrote `timeout`; no partial or final FITS |
| Stall after a 32,768-byte write | Original worker manifest says `running`; synthetic partial has the expected byte count and hash | Parent fingerprinted and removed the partial and wrote `timeout`; original worker manifest remained unchanged; no final FITS |
| Oversized response | Existing worker returned a `failed` manifest and no partial | Parent retained `failed` rather than relabeling it a timeout |

The parent flushed and atomically replaced the **synthetic terminal record**, then read it back and asserted these outcomes. Partial-file cleanup and terminal record publication are separate operations; this check does not demonstrate recovery if the parent itself crashes between them. The fixture used no network. The FITS parser is stubbed and never reached. The [captured evidence](timeout_finalization.json) includes the exact tested revision, source and harness hashes, process limits and observed resource use, original manifests, logs, partial digest and terminal record digests.

## Reproduce

On Linux, using a local source copy of the exact recorded revision, run from the repository root:

```sh
work=$(mktemp -d)
git show 69969d74a9a3e60a4266ab5f3dfc56bb1c86e8dd:src/astronomy_lab/retrieval.py > "$work/retrieval.py"
python3 -I research/evidence/ffi-timeout-finalization/timeout_finalization.py "$work/retrieval.py" 69969d74a9a3e60a4266ab5f3dfc56bb1c86e8dd
```

The timeout and limits here are deliberately small synthetic-test settings, not live budgets. The harness stops only its synthetic child process group and removes only its incomplete fixture in a fresh temporary directory. Scope does not include a verified wall-clock or aggregate disk/wire budget for the real runner, full-image validation, a durable remote artifact receipt, or owner authorization. The current retrieval CLI and workflows are unchanged.
