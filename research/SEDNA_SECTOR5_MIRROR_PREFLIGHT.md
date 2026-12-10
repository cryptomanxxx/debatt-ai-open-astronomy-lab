# OAL-004: TESS Sector 5 mirror metadata preflight

On 2026-12-10, a bounded anonymous `ListObjectsV2` metadata request to the [public STScI TESS mirror](https://stpubdata.s3.us-east-1.amazonaws.com/?list-type=2&prefix=tess%2Fpublic%2Fffi%2Fs0005%2F2018%2F334%2F1-4%2Ftess2018334225938-s0005-1-4-0125-s_ffic.fits&max-keys=2) returned exactly one record and reported that the result was not truncated. This was a bucket listing, not a request for the science object. No image bytes were fetched, no workflow or experiment was started, and pilot 006 was not replayed.

| Field | Observation |
| --- | --- |
| Bucket / region | `stpubdata` / `us-east-1` |
| Exact key | `tess/public/ffi/s0005/2018/334/1-4/tess2018334225938-s0005-1-4-0125-s_ffic.fits` |
| Size | 35,547,840 bytes |
| Listing last-modified (UTC) | 2021-06-29T17:56:54Z |
| Listing ETag (opaque) | `6f4eccbe9f874814a671dad1330c2cb0` |

The exact filename matches the one found in the [STScI Sector 5 calibrated full-frame listing](https://archive.stsci.edu/tess/bulk_downloads/bulk_downloads_ffi-tp-lc-dv.html), and the size matches the archived MAST product-row evidence described in [input preflight](SEDNA_FITS_INPUT_PREFLIGHT.md). The [public data registry](https://registry.opendata.aws/mast-tess/) identifies STScI as the dataset manager and states no AWS account is required. Matching metadata supports using this object as a candidate; it does not prove byte-for-byte identity, image availability via GET, object integrity, calibration, time convention, or WCS. ETag is recorded as provenance, not asserted to be a content hash.

## Scientific reason for proceeding

[Holman, Payne and Pál (2019)](https://doi.org/10.3847/2515-5172/ab4ea6) demonstrated recovery using shifted, stacked TESS exposures. [Greg Laughlin (2026)](https://oklo.org/2026/04/22/shift-stacked/) reported a GPT-5.4/Codex reproduction in Sector 5. These are external results; neither is an observation by this lab. A single exposure is a timing/WCS verification step, not a Sedna detection test. Independent recovery would require separate multi-exposure analysis, off-track controls and quantified significance.

## Next decision

If authorized, prepare a separate review of an exact-source retrieval path with all existing fail-closed protections. Pin the host and key, do not follow redirects, retain the previous failure and claim, and separately approve a bounded new run ID and no-paid-use budget before requesting a live attempt. No queue entry, implementation, budget or authority is changed by this note.
