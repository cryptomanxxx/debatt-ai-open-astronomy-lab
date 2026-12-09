# Dot development preflight evidence (OAL-007)

Snapshot: 2026-12-09. Baseline `4d35f4d7c18380fc4b5a310cb8864b9a4be2c57e`; [Main CI](https://github.com/cryptomanxxx/debatt-ai-open-astronomy-lab/actions/runs/48342217789) succeeded at that revision. [PR #28](https://github.com/cryptomanxxx/debatt-ai-open-astronomy-lab/pull/28) had already merged. No open PR was listed at preflight.

| Gate | Direct observation | Consequence |
| --- | --- | --- |
| Repository access | Dot read GitHub project files, pull requests, workflow runs, and the repository ruleset list. Repo Autopilot separately reported CI and Codex status for PR #28. | Reading review evidence is not proof of Codex development-task creation or of a permitted merge. |
| Offline resource tests | The baseline passed ordinary CI, which runs the offline pytest suite under Python 3.11 and 3.12. The suite includes `tests/test_queue_runtime_linux.py`. | Tests are synthetic and do not establish whole-job, total storage, or wire-byte limits. |
| Claim tag protection | The GitHub ruleset listing, including inherited rules, returned only active branch ruleset [Protect main](https://github.com/cryptomanxxx/debatt-ai-open-astronomy-lab/rules/29096221); it returned no tag ruleset. The claim namespace was empty. | Claim protection is not verified. Do not create a claim or submit a live request to test it. |
| Prior experiments | The four original metadata ZIPs are represented in `research/archive/`. The Actions history still shows failures as failures; ordinary CI is a separate workflow. | Keep historical evidence; do not treat technical results as a Sedna detection or as verification of queue-triggered archival. |
| Runner budget and background execution | Runner balance and spending settings were not verified. No background development run was verified by this preflight. | Neither this record nor its CI authorizes a live request, recurring job, or additional spend. |

This documentation-only change is the development-path test. The PR's actual head, checks, review threads, merge outcome and post-merge CI are separate evidence and must be recorded only after they are observed. Do not promote the live pilot or queue/archival milestones based on this PR.

**Next eligible work:** record the development-path outcome in the reviewed research state and continue offline preflight checks. Live queue admission remains blocked on claim-tag protection, confirmed runner quota, and explicit approval of the concrete experiment and limits.
