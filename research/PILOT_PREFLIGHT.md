# Autonomy pilot preflight — 2026-12-09

Baseline main: 249736b62dadef2b17689d5abda391471023bd17.
Main CI run 48338984019 completed successfully.

This PR adds offline real-subprocess tests for CPU limit, per-file limit, wall timeout and inspection of address-space/core limits. The scientific worker command is replaced by synthetic Python code; no astronomy network requests occur. Git revision checking is mocked for temporary test fixtures. CI results for this PR must be checked before declaring these tests passed.

Remaining gates:
- Verify a tag ruleset protecting refs/tags/oal-claim/* against updates and deletion, while allowing initial creation. Current connector has no ruleset read/write operation. Owner verification required; no rules changed.
- Verify runner quota and spending settings. Current connector does not expose billing/quota. No live run authorized.
- Dot itself must demonstrate branch/PR creation and read Actions status; this chat's GitHub writes are not evidence of Dot's capability.
- Obtain explicit owner approval of a single bounded live experiment after preflight. No live queue JSON is included here.
- Test automatic archival and actual between-conversation work separately.

Suggested Dot handoff: read AGENTS.md and research/DOT_PROTOCOL.md on main, review this preflight and current CI, and create one harmless documentation-only PR recording your own observed tool capabilities and next eligible task. If the documentation-only PR meets every standing mandate gate in AGENTS.md, merge it with an expected-head guard and verify Main CI. Do not start experiments, schedules, or paid work. Report actual PR URL and limitations. This is a proposed test, not an activated Dot task.
