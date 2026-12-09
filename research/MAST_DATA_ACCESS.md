# OAL-003A — MAST discovery

Use the public MAST observation metadata service via astroquery:
https://astroquery.readthedocs.io/en/latest/mast/mast.html

After installing the project, explicitly run:

    python -m astronomy_lab.mast --ra 90 --dec -60 --radius 0.01 --limit 20 --output mast-query.json

Coordinates are illustrative, not a preselected moving-object experiment. The output is a new JSON file; existing files are not overwritten. The query restricts mission, public access and sky radius. The record limit applies locally, not to the server response size. Archive metadata may include observations that are unsuitable for moving-object searches. No FITS files are downloaded. Network failures propagate rather than being represented as empty results.

CI uses mocked archive responses. Live access has not been verified. Before executing a live research run, record the resource limits and exact dependency versions required by AGENTS.md. OAL-003B must implement bounded FITS retrieval, byte ceilings, checksums and durable provenance before OAL-003 is complete. Select an appropriate TESS image product or cutout and verify its calibration and timing before analysis.
