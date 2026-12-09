# Development environment

Use Python 3.11 or 3.12. Create a virtual environment with python -m venv .venv, activate it, then run python -m pip install ".[test]" and python -m pytest -q.

CI runs offline tests after dependency installation on both supported Python versions. Tests do not retrieve astronomical observations. Dependency ranges are not a reproducible lock; record exact installed versions for each research run and establish a lock before real-data experiments.

Keep raw observations and credentials outside the repository. The checksum utility is the first provenance building block. No discovery pipeline or autonomous execution is enabled yet.
