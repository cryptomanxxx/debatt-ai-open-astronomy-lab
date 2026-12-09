# OAL-004A — shift-and-stack baseline

This offline baseline aligns registered, background-subtracted residual images along explicitly supplied integer pixel offsets (dy, dx). It returns an unweighted mean and per-pixel coverage, excludes nonfinite pixels and avoids circular wrapping. Synthetic tests verify alignment and edge behavior; they are not astronomical detections.

Scientific context:
- https://doi.org/10.3847/PSJ/abc42c — targeted shift-stacking of TESS images.
- https://doi.org/10.3847/PSJ/ae8a4d — background subtraction for moving objects.

Before real-data recovery, select a known object and observing interval, verify public product identifiers and live retrieval, lock dependencies, obtain spacecraft-relative ephemerides, reconcile timestamps and WCS, and pre-register acceptance criteria and controls. Sedna is a possible target, not a confirmed selection. Integer shifts are a baseline; subpixel alignment, background modeling, quality masks and noise estimation remain necessary. No live data, significance estimate, blind search or autonomous execution is included in this step.
