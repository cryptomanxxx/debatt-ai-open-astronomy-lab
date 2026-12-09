import hashlib
import io
import json
from unittest.mock import Mock

import pytest
from astropy.io import fits

from astronomy_lab.retrieval import retrieve

URI = "mast:TESS/product/example.fits"


def fake_opener(payload, headers=None):
    response = io.BytesIO(payload)
    response.headers = headers or {}
    opener = Mock()
    opener.open.return_value = response
    return opener


def test_success(tmp_path):
    buffer = io.BytesIO()
    fits.PrimaryHDU().writeto(buffer)
    payload = buffer.getvalue()
    output = tmp_path / "run" / "data.fits"
    result = retrieve(URI, output, len(payload), opener=fake_opener(payload))
    assert output.read_bytes() == payload
    assert result["sha256"] == hashlib.sha256(payload).hexdigest()
    assert json.loads((output.parent / "manifest.json").read_text()) == result
    with pytest.raises(FileExistsError):
        retrieve(URI, output, len(payload), opener=fake_opener(payload))


@pytest.mark.parametrize("headers", [{}, {"Content-Length": "100"}])
def test_ceiling(tmp_path, headers):
    output = tmp_path / "run" / "data.fits"
    with pytest.raises(ValueError):
        retrieve(URI, output, 4, opener=fake_opener(b"12345", headers))
    assert not output.exists()
    assert not output.with_suffix(".partial").exists()
    assert json.loads((output.parent / "manifest.json").read_text())["status"] == "failed"


def test_invalid_fits(tmp_path):
    output = tmp_path / "run" / "data.fits"
    with pytest.raises(Exception):
        retrieve(URI, output, 100, opener=fake_opener(b"not fits"))
    assert not output.exists()


@pytest.mark.parametrize("uri", ["https://example.com/a.fits", "mast:TESS/product/../a.fits"])
def test_invalid_uri(tmp_path, uri):
    opener = Mock()
    with pytest.raises(ValueError):
        retrieve(uri, tmp_path / "run" / "data.fits", 100, opener=opener)
    opener.open.assert_not_called()


@pytest.mark.parametrize("with_length", [True, False])
def test_truncated_data(tmp_path, with_length):
    import numpy as np

    buffer = io.BytesIO()
    fits.PrimaryHDU(np.ones((100, 100), dtype=np.int16)).writeto(buffer)
    payload = buffer.getvalue()[:2880]
    headers = {"Content-Length": str(len(payload))} if with_length else {}
    output = tmp_path / "run" / "data.fits"
    with pytest.raises(ValueError, match="Truncated FITS data block"):
        retrieve(URI, output, len(payload), opener=fake_opener(payload, headers))
    assert not output.exists()
    assert not output.with_suffix(".partial").exists()
    assert json.loads((output.parent / "manifest.json").read_text())["status"] == "failed"
