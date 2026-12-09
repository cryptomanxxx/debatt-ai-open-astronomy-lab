# OAL-004B1 — Sedna pilot preparation

Candidate: (90377) Sedna. No observing interval or product has yet been confirmed. This step implements a small explicit Horizons observer query and common-grid WCS projection. The proposed observer is TESS spacecraft center (500@-95); verify this identifier and trajectory coverage in the live Horizons response before use. RA/DEC are intended as astrometric coordinates, not apparent RA/DEC. Verify frame and time conventions against actual TESS product headers; do not treat barycentric TESS timestamps as UTC observer epochs without conversion.

Sources: https://ssd.jpl.nasa.gov/horizons/ and https://mast.stsci.edu/.

Before a live run: select an interval from documented Sedna coverage, confirm archive products and public rights, lock dependencies, record explicit CPU/storage/network/time limits, and preserve raw ephemeris response and retrieval manifests. The query accepts at most 32 epochs, not a hard network byte or wall-clock limit. No live call is made in CI.

Pre-registration proposal (not frozen): use a fixed known-object trajectory and a common registered residual image grid; evaluate the predicted position against matched off-track controls, report coverage, positional residual and empirical significance. Freeze the aperture, masks, background model, controls and thresholds before inspecting the target stack. No detection claim until these choices and actual inputs are recorded. Independent validation remains required for discovery claims.

Next: live access verification, product selection and time conversion, residual image preparation, and a bounded recovery run. No astronomical observations have been downloaded or analyzed in this PR.
