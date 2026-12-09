import pytest
from astronomy_lab.products import select_ffic

NAME = "tess2018334225938-s0005-1-4-0125-s_ffic.fits"


def row(**overrides):
    return dict({"parent_obsid": 61577643, "obs_collection": "TESS",
                 "dataproduct_type": "image", "productType": "SCIENCE",
                 "productSubGroupDescription": "FFIC", "dataRights": "PUBLIC",
                 "calib_level": 2, "productFilename": NAME,
                 "dataURI": "mast:TESS/product/" + NAME, "size": 35547840}, **overrides)


def payload(*rows):
    return {"status": "COMPLETE", "data": list(rows)}


def test_select_public_calibrated():
    assert select_ffic(payload(row(), row())) == [
        {"filename": NAME, "uri": "mast:TESS/product/" + NAME, "size": 35547840}]


@pytest.mark.parametrize("changes", [
    {"dataRights": "PROPRIETARY"}, {"calib_level": 1}, {"parent_obsid": 1},
    {"size": 0}, {"size": True}, {"size": 128 * 1024**2 + 1},
    {"dataURI": "https://example.com/file.fits"}, {"productSubGroupDescription": "FFIR"},
    {"productFilename": "../" + NAME},
])
def test_reject(changes):
    assert select_ffic(payload(row(**changes))) == []


def test_budget_and_conflict():
    assert select_ffic(payload(row()), max_bytes=10) == []
    with pytest.raises(ValueError):
        select_ffic(payload(row(), row(size=10)))
    with pytest.raises(ValueError):
        select_ffic(payload(*([row()] * 101)))
