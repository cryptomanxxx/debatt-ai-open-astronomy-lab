# Sector 5 detector metadata probe

Experiment 002 targets the candidate FFI observation `tess-s0005-1-4` (sector 5, camera 1, CCD 4), as selected in SEDNA_SECTOR5.md. MAST documents this observation ID convention at https://outerspace.stsci.edu/spaces/TESS/pages/30278757/7.0%2B-%2BTips%2Band%2BTricks%2Bto%2BGetting%2BTESS%2BData%2BAt%2BMAST and exact discrete filters at https://mast.stsci.edu/api/v0/_services.html.

Request TESS, PUBLIC, image, exact obs_id; page 1, size 5. Return observation and product-group identifiers, time bounds and footprint. Inspect the returned identity, rights, footprint and temporal coverage against the Sedna ephemeris before requesting product listings. A nonempty response alone does not establish coverage or identify individual FITS products. No FITS download, no new live run. Existing 5 MiB response budget, 45 s socket timeout, maximum two MAST open attempts and external 120 s workflow timeout remain. Raw archive preservation remains outstanding.
