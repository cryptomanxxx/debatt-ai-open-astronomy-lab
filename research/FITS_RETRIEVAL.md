# OAL-003B — bounded FITS retrieval

Select an exact public TESS product URI from MAST product metadata, not an observation ID. Verify public access and scientific suitability manually before retrieval. The CLI accepts only a single uncompressed FITS product URI and writes into a new run directory under an existing parent outside Git.

    python -m astronomy_lab.retrieval --uri mast:TESS/product/EXAMPLE.fits --output /existing/data/run-001/observation.fits --max-bytes 10000000

EXAMPLE is a placeholder, not a verified product. The required byte ceiling limits persisted payload bytes; a one-byte overflow probe and HTTP overhead are additional network usage. Maximum allowed ceiling is 1 GiB per invocation, not a cumulative quota. Socket timeout is 30 seconds, not a total wall-clock deadline. Redirects fail closed. No credentials or automatic retries. Failed runs retain a manifest; incomplete payloads are removed. A hard interruption may leave a running manifest and partial file; do not reuse that run directory.

FITS structural checks do not establish calibration, scientific validity or full data integrity against an archive checksum. SHA-256 records the retrieved bytes. CI uses synthetic FITS and mocked network responses. Live endpoint behavior, product selection and archive access remain unverified. Before autonomous use, add cumulative resource limits, a wall-clock deadline, public-product verification and durable run archival. Before real experiments, lock dependencies and record the full experiment manifest.
