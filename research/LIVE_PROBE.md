# OAL-004B3 — live metadata smoke test

Manually dispatch Astronomy live metadata probe after merge and approval of runner usage. No scheduled execution. The probe requests Sedna ephemerides for the published interval and a generic public TESS metadata sample. It does not identify sector 5 detector products yet. Inspect raw Horizons target/observer identity, epoch and coordinate conventions before scientific use. A response_received status is not scientific validation.

The combined response body ceiling is 5 MiB, excluding HTTP overhead, and the probe subprocess has a 120-second external timeout. Dependency installation and artifact upload are outside that budget; the workflow job has a 10-minute timeout. No FITS downloads. GitHub-hosted runner quota must be checked before dispatch; no paid usage authorized. Raw responses, manifest, dependency versions, revision and log are uploaded on success or failure where the runner permits. Abrupt termination may leave partial responses and no final manifest. Artifacts expire after 30 days; durable research archival remains a separate step. No live run has been executed by this PR.

## Manual source selection

Choose `mast` (default), `horizons`, or `both` in the workflow dispatch form. For experiment 002, select `mast` to isolate the previous timeout. The socket timeout is 45 seconds; the 120-second subprocess and 5 MiB response limits remain unchanged. The MAST query is still generic; targeted queries and retries are separate follow-ups. No new live run is authorized by this change.
