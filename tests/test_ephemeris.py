from unittest.mock import Mock

import numpy as np
import pytest
from astropy.table import Table
from astropy.wcs import WCS

from astronomy_lab.ephemeris import sedna_positions, pixel_offsets


def test_query():
    factory = Mock()
    factory.return_value.ephemerides.return_value = Table(
        {"datetime_jd": [2459000., 2459001.], "RA": [10., 11.], "DEC": [20., 21.]})
    result = sedna_positions([2459000., 2459001.], factory=factory)
    factory.assert_called_once_with(id="90377", id_type="smallbody",
                                    location="500@-95", epochs=[2459000., 2459001.])
    assert result["ra_deg"] == [10., 11.]


@pytest.mark.parametrize("epochs", [[], [float("nan")], [2459000., 2459000.], [1.]])
def test_invalid_epochs(epochs):
    factory = Mock()
    with pytest.raises(ValueError):
        sedna_positions(epochs, factory=factory)
    factory.assert_not_called()


def test_mismatched_epochs():
    factory = Mock()
    factory.return_value.ephemerides.return_value = Table(
        {"datetime_jd": [2459001.], "RA": [10.], "DEC": [20.]})
    with pytest.raises(ValueError, match="epochs"):
        sedna_positions([2459000.], factory=factory)


def test_projection():
    w = WCS(naxis=2)
    w.wcs.crpix = [10, 10]
    w.wcs.cdelt = [-.01, .01]
    w.wcs.crval = [30, 20]
    w.wcs.ctype = ["RA---TAN", "DEC--TAN"]
    ra, dec = w.pixel_to_world_values([9, 12], [9, 7])
    np.testing.assert_array_equal(pixel_offsets(w, ra, dec), [[0, 0], [-2, 3]])
