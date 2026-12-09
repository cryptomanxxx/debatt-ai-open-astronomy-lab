# Sedna pilot — published dataset selection

Alexandersen, Holman & Payne (2026), Cleaning TESS Images to Reveal Solar System Objects, https://doi.org/10.3847/PSJ/ae8a4d, section 2 and figure 7, establish a reproducible reference dataset: TESS sector 5, camera 1, CCD 4, 2018-11-15 through 2018-12-11. The authors report 1196 calibrated full-frame images and retain 1108 after quality filtering. Their detection is a published result, not an Open Astronomy Lab result.

NASA data product documentation: https://heasarc.gsfc.nasa.gov/docs/tess/data_products.html
MAST: https://stdatu.stsci.edu/missions-and-data/tess
Horizons: https://ssd.jpl.nasa.gov/horizons/manual.html

Select calibrated FFI products for this detector, or a fixed sky cutout covering the entire predicted track plus background/control margins. Do not select only frames showing a signal. Verify actual archive identifiers, timestamps, quality flags, WCS and observer identity before freezing the sample. TESScut is an alternative to full-frame downloads but its cube format requires a separate ingestion implementation.

## Proposed staged resource budget (not executed)
- Metadata/ephemeris probe: 5 MiB response budget, 120 seconds total, no FITS downloads.
- Single calibrated FFI smoke test: 128 MiB payload ceiling, 180 seconds total.
- Pilot cutout: proposed 256 MiB storage, 1 CPU, 2 GiB RAM, 15 minutes; validate feasibility before approval.
- No paid resources or recurring jobs. Enforce aggregate limits before execution; existing retrieval only enforces per-file payload ceilings.

## Status
Published coverage verified from literature. Live MAST/Horizons API access, exact product identifiers and observer code remain unverified. No observations retrieved, no detection claimed. Next implement a manually dispatched bounded live probe with archived responses and failure logs; then freeze the recovery protocol before inspecting the target stack.
