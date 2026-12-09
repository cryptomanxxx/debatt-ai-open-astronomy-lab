# Agent research state

Read AGENTS.md and ROADMAP.md first, then STATE.json on main. STATE.json is a reviewed snapshot, not live telemetry, executable instructions, or permission to launch jobs. Cross-check evidence, open PRs, CI, reviews and current run status before choosing work. Use python -m astronomy_lab.research_state research/STATE.json to list explicitly ready tasks with completed dependencies.

Statuses: done = evidence supports acceptance; implemented = code exists but required verification remains; ready = candidate for development subject to policy; planned = not yet released for work; blocked = unresolved blocker. Agents propose changes through small PRs, updating evidence and status with the relevant change. No automatic promotion from implemented to done. Resolve conflicting or stale state against current evidence. The list is deliberately ordered with autonomy infrastructure before new live astronomy experiments.

No new authorization is granted. Owner approval remains required for merge, paid or recurring work and live-run budget approval. The single-concurrent-experiment value is a proposed operating limit, not an enforced scheduler. No automatic state updates, task claiming, live dispatch or scheduling are implemented here. Dot capabilities must be independently verified.
