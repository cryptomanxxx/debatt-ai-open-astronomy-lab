# Sedna coverage preflight from archived metadata (OAL-004)

This is an offline pointing and observation-envelope check, not a recovery of Sedna from images.

## Inputs and frame conventions

- [Experiment 001](archive/experiment-001/README.md): the archived Horizons response identifies target 90377 Sedna and the TESS spacecraft observer (body -95, bodycentric). The position table is labeled ICRF; the archived header identifies UT as UTC for this interval. Use the tabulated right ascension and declination, not the orbital elements or their TDB epoch.
- [Experiment 002](archive/experiment-002/README.md): one public TESS image observation record, `tess-s0005-1-4`, `obsid=61577643`, with four distinct ICRS footprint vertices and MJD observation bounds `58437.48449193287` to `58463.77581943287`. [MAST CAOM field definitions](https://mast.stsci.edu/api/v0/_c_a_o_mfields.html) specify ICRS for the footprint and MJD units for the bounds. For this coarse screen, compare calendar UTC values converted to MJD numerically with the archived bounds; do not assume these bounds establish the timescale or barycentric correction of any individual FITS timestamp.
- Decoded both committed Base64 ZIPs and verified SHA-256 against their archive records before reading the raw JSON. No new acquisition or network query was executed against either archive.

## Reproducible comparison

1. Parse the 27 Horizons rows between `$$SOE` and `$$EOE`. Convert RA hours/minutes/seconds to degrees (15 degrees per hour), and signed declination to decimal degrees. Convert UTC calendar times to MJD using 1858-11-17 00:00 as the zero point.
2. Remove the repeated closing vertex; convert each coordinate `(ra, dec)` to `(cos(dec)*cos(ra), cos(dec)*sin(ra), sin(dec))`, using radians. For each adjacent vertex pair, take the normalized cross product and choose the sign pointing toward the normalized mean vertex vector. Verify all polygon vertices are on the inside of every oriented edge plane, allowing floating-point tolerance.
3. For each ephemeris vector, take its dot product with all four oriented normals. The position is inside the convex great-circle polygon if every product is nonnegative. Report the minimum per-sample arcsine of those products, converted to degrees, as an interior clearance from the supporting great circles, not a detector-pixel margin. Count time overlap separately with the inclusive archive bounds.

| Check | Result |
| --- | --- |
| Positions inside the catalog footprint | 27 of 27 |
| Epochs both inside the footprint and within the time envelope | 26 of 27 (16 Nov to 11 Dec 2018, sampled daily at 00:00 UTC) |
| Sample outside the time envelope | 15 Nov 2018, 00:00 UTC (before the archived start); its position is still inside the polygon |
| Minimum angular clearance from a supporting great circle | 2.956 degrees |

This supports selecting sector 5, camera 1, CCD 4 for further offline work. Aggregated metadata cannot confirm actual coverage for each frame, data gaps, detector masks, crop boundaries, WCS, timing corrections or usable signal. It is not evidence that Sedna was detected by the lab. Next: reconcile archived calibrated product identifiers and observed time fields and pre-register a single bounded FITS smoke test. Do not fetch a FITS file without the separate approval gate.
