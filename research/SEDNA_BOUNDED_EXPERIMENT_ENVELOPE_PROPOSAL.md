# OAL-004: Proposed owner-approved Sedna trial envelope

**Review draft only.** This note grants no authority, changes no policy or security controls, has no effective date, and cannot queue a job. Existing `AGENTS.md`, `DOT_PROTOCOL.md` and individual live approvals remain in force. Pilot 006 is closed and may not be replayed.

## What the owner would approve once

| Limit | Proposed value |
| --- | --- |
| Scientific scope | Check full-frame image identity, integrity, exposure timing and WCS against the archived Sedna ephemeris for TESS Sector 5; no independent detection claim, stacking, blind search, or source substitution in this envelope. |
| Source | Anonymous HTTPS on the STScI public mirror at `stpubdata.s3.us-east-1.amazonaws.com`; exact keys only. No redirect, credentials, alternative host, paid fallback, or general-purpose URL. |
| Registered product A | `tess/public/ffi/s0005/2018/334/1-4/tess2018334225938-s0005-1-4-0125-s_ffic.fits`; public listing reports 35,547,840 bytes. Matching listing metadata is not a content checksum. See [the verified listing](SEDNA_SECTOR5_MIRROR_PREFLIGHT.md). |
| Registered product B | Not selected or authorized. The initial proposed list contains only A. To include B in the original approval, first document its exact key, size and scientific reason. If B is absent from the approval, leave that slot unused; neither Dot nor code may fill it after approval. |
| Duration and sequencing | 14 days from an explicit activation timestamp; at most one run at a time; at most two total and one per approved product. Never retry. An admitted failure consumes its slot; verify and preserve the original outcome before any second run. |
| Image and scratch limits | At most 40 MiB of image payload per attempt and 80 MiB aggregate, plus at most 48 MiB dedicated scratch and 1 MiB small evidence per attempt. The raw FITS is scratch-only and is never uploaded as an artifact or committed. These are not total wire-byte or all-accounts storage limits. |
| Compute and spending | No incremental paid resources: zero additional spend. Standard public GitHub Linux runner only; a 10-minute science-job ceiling, 180-second worker wall time, 60 CPU seconds and 2 GiB virtual address-space limit per attempt. Verify public repository visibility, standard runner and free capacity for the bounded report before launch; stop if zero incremental cost cannot be established. Do not select paid compute, paid storage, or any fallback. |

A second image (if preselected and approved) is a second preplanned measurement, not a way to substitute for a failed or unavailable first image. Unexpected redirect, unverified source or cost, missing/revoked approval, mismatched revision, artifact-verification failure or a spent/expired permit means stop; preserve partial evidence and report when the owner needs to act.

## What must exist before activation

1. A separately reviewed proposal for the code and policy changes, not merged by Dot under the standing development mandate. Retain the protected-claim mechanism, exact request/source binding, bounded worker, current review gates and archive checks; never reuse an experiment ID.
2. A verified owner approval record binding the exact source list, approved code revision, UTC start/end, attempt and aggregate limits, and cost conditions, with a way for the owner to revoke authorization. Dot cannot create, extend or change that record. Evidence-only drafts and casual assent are not approval or certificates.
3. An admission and accounting path that rejects missing/stale approval, duplicate or concurrent claims, replay, later-added products, dirty inputs, unavailable free quota, ambiguous archive state and charges it cannot rule out. Prove these behaviors offline before seeking activation. The current workflow still requires the owner's per-request squash merge; this draft does not make unattended launch possible.
4. Only after separately approved implementation and activation could a subsequent agent propose autonomous dispatch inside the pinned limits. No portion of this draft authorizes a live request, download, trigger change, credential change or cost.

## Report-only retention

Use the original FITS only in the bounded temporary workspace and hash its bytes there. Preserve the fixed source key, byte count, SHA-256 if the full file was obtained, retrieval/validation outcomes, timing and coordinate evidence with uncertainty, exact revision and claim, and bounded failure evidence. Delete the temporary FITS after recording the outcome; never upload or commit a raw copy. The report can verify a later independently authorized re-fetch against its recorded hash, but it does not preserve the image if the source disappears. This is a proposal for a future route; it does not edit the existing pilot 006 workflow or alter any approval requirement.

Readouts remain in three layers: a valid retrieval, usable timing/WCS, and later, separately designed astronomical recovery. One image can establish the first two, not the third.

## Offline feasibility evidence

Run `python -I -m unittest discover -s tests -p test_proposed_sedna_envelope.py -v`.
All 15 tests passed in each of 10 repetitions on Python 3.12.16; an audit hook additionally blocked network and subprocess use during verification. The in-memory payload boundary accepts exactly 40 MiB and rejects one excess byte; a local SQLite transaction serializes competing claims, permanently reserves the selected ceiling, preserves a failed outcome and blocks further attempts until the previous archive is marked verified. The test also rejects missing/revoked approval, wrong revision or key, redirect, expiry, unverified free quota and reduced aggregate or attempt budgets.

The model is test-only. Approval, redirect, archive verification and cost evidence are synthetic inputs. Local SQLite transactions say nothing about durable admission across GitHub jobs; actual billing controls, revocation delivery, production runner/time/memory limits, wire bytes, and source availability are not verified here. No dispatch, reauthorization, live source request or workflow was performed. Before activation, a production design needs trusted evidence for these checks and separately approved integration.
