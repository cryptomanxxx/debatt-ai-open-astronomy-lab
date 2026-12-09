# Experiment protocol

Each experiment receives a unique ID and a manifest recording hypothesis, dataset archive and product IDs, retrieval date, checksums, code commit, dependency versions, random seeds, coordinate/time conventions, search parameters, resource ceilings and predeclared success criteria.

Record execution status (planned, running, completed, failed, inconclusive), logs, actual resource usage, results, uncertainties, negative results and reviewer findings. Keep large files outside Git; retain durable references and checksums. A failed run must not be overwritten by a retry.

First real-data experiment: recover a catalogued moving object in TESS observations using shift-and-stack. Select a documented observation interval and known object before execution; compare against an ephemeris, quantify positional residuals and signal significance, and test background-only controls. Freeze parameters before any blind search. Independent observations are required before claiming a new object.

No experiment has been executed as part of this foundation milestone.
