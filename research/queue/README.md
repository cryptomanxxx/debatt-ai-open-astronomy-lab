# Metadata experiment queue — admission stage

Propose a new uniquely named JSON request via a small PR. No queued request is executed by this version. The owner must approve the exact experiment, budget, runner quota and code revision before execution. Merging this infrastructure PR does not approve any experiment.

Use the fields schema_version (1), id, source (mast/horizons/products/both), hypothesis, acceptance and limits. Limits are positive integers for response_bytes (max 524288), wall_seconds (120), cpu_seconds (60), address_space_bytes (2147483648), output_file_bytes (1048576), and paid_resources (false). These are admission ceilings, not currently enforced runtime quotas. The response cap leaves room for small metadata ZIP archival but does not guarantee a ZIP size below 1 MiB. Output file size is not a total disk quota. Network overhead, installation and upload need separate accounting. Do not submit FITS downloads through this queue.

Validate offline with python -m astronomy_lab.experiment_queue research/queue/<id>.json. Next stage must bind each approved immutable request to a specific code revision, enforce single-flight admission and durable run identity, reject edits/replays, apply runtime limits and reconcile archives. No automatic dispatch, schedule, or execution until these gates exist. The existing manual metadata probe remains unchanged.

## Runtime primitive

The Linux queue_runtime module executes a single validated request with subprocess wall timeout, RLIMIT_CPU, RLIMIT_AS, RLIMIT_FSIZE, no core dumps, single-thread numerical library settings and existing response body cap. It records request and execution outcome. The caller must enforce authorization, immutable revision, single-flight and durable replay protection before invoking execute. Limits apply to the probe subprocess, not dependency installation, parent process, aggregate disk or wire traffic. Tests mock execution; OS enforcement still needs integration testing. Not wired to Actions or archive publication; queue output contains additional evidence files requiring archive support. No request or schedule activated.
