# OAL-FITS-006: failed retrieval, no astronomical result

The repository owner squash-merged [queue PR #40](https://github.com/cryptomanxxx/debatt-ai-open-astronomy-lab/pull/40) after approving this single attempt. The fixed product was `mast:TESS/product/tess2018334225938-s0005-1-4-0125-s_ffic.fits`. The approved base was `adc52ebc9a6ceaa8eb02b1d85fc2b1cff43a4f73`. The merge, claim tag and workflow head all bind to `47d39061ceeb99a377f75349539ede08bf3f41c3`. The request SHA-256 was `2e90376107a2c7a76c07d97d00f45c173911ebcf542b6f4b8c65f036996e37ca`.

- [FITS run 48387758019](https://github.com/cryptomanxxx/debatt-ai-open-astronomy-lab/actions/runs/48387758019), attempt 1: admission, the runner’s bounded scratch mount, dependency installation and evidence upload passed.
- Retrieval failed closed with `ValueError: Unexpected archive redirect`. The evidence does not record the redirect destination or status code. Zero image payload bytes were accepted; this is not a measurement of total wire traffic. No raw image was published, and FITS timing and coordinates were not evaluated. This is a technical failure, not a result about Sedna.
- Terminal record: 0.491 seconds wall time, 0.227 CPU seconds, and peak RSS 46,140 KiB. These are worker measurements, not whole-job use. [Main CI 48387758038](https://github.com/cryptomanxxx/debatt-ai-open-astronomy-lab/actions/runs/48387758038) passed separately.

## Original evidence

[Artifact 16327345180](https://github.com/cryptomanxxx/debatt-ai-open-astronomy-lab/actions/runs/48387758019/artifacts/16327345180) is preserved byte-for-byte in [original.zip.b64](original.zip.b64). Decode with `base64 -d original.zip.b64 > original.zip`. The ZIP is 2,882 bytes, SHA-256 `085fc0733b21085fd0141524bdd7ef9312634305551301e49229cc6af3516aaf`. Digest and ZIP integrity were independently checked; authorization, worker attempt, cleanup/terminal and retrieval records agree. The original does not contain a FITS file. Do not retry this experiment ID or delete its claim.
