"""Explicit spacecraft-relative Horizons queries at UTC Julian dates."""
import numpy as np
from astroquery.jplhorizons import Horizons
from astropy.wcs import WCS


def sedna_positions(jd_utc, *, factory=Horizons):
    epochs = np.asarray(jd_utc, dtype=float)
    if epochs.ndim != 1 or not 1 <= epochs.size <= 32:
        raise ValueError("Provide 1 to 32 UTC Julian dates")
    if not np.isfinite(epochs).all() or np.any(np.diff(epochs) <= 0):
        raise ValueError("Epochs must be finite and strictly increasing")
    if np.any((epochs < 2458300) | (epochs > 2465000)):
        raise ValueError("Epochs outside supported TESS planning interval")
    query = factory(id="90377", id_type="smallbody", location="500@-95",
                    epochs=epochs.tolist())
    table = query.ephemerides()
    returned = np.asarray(table["datetime_jd"], dtype=float)
    if returned.shape != epochs.shape or not np.allclose(returned, epochs, atol=1e-7, rtol=0):
        raise ValueError("Horizons epochs do not match request")
    ra = np.asarray(table["RA"].filled(np.nan) if hasattr(table["RA"], "filled") else table["RA"], dtype=float)
    dec = np.asarray(table["DEC"].filled(np.nan) if hasattr(table["DEC"], "filled") else table["DEC"], dtype=float)
    if not np.isfinite(ra).all() or not np.isfinite(dec).all() or np.any((ra < 0) | (ra >= 360) | (abs(dec) > 90)):
        raise ValueError("Invalid ephemeris coordinates")
    return {"target": "90377", "observer": "500@-95", "time_scale": "UTC",
            "jd": returned.tolist(), "ra_deg": ra.tolist(), "dec_deg": dec.tolist()}


def pixel_offsets(wcs: WCS, ra_deg, dec_deg):
    """Project astrometric coordinates onto one common registered celestial WCS."""
    ra, dec = np.asarray(ra_deg, dtype=float), np.asarray(dec_deg, dtype=float)
    if ra.ndim != 1 or ra.shape != dec.shape or not ra.size:
        raise ValueError("Expected paired nonempty coordinate vectors")
    from astropy.coordinates import SkyCoord
    from astropy.wcs.utils import skycoord_to_pixel
    x, y = skycoord_to_pixel(SkyCoord(ra, dec, unit="deg", frame="icrs"), wcs.celestial, origin=0)
    positions = np.column_stack((y, x))
    if not np.isfinite(positions).all():
        raise ValueError("Invalid WCS projection")
    delta = positions - positions[0]
    if np.any(abs(delta) >= 2**31):
        raise ValueError("Pixel offsets outside supported range")
    return np.rint(delta).astype(np.int64)
