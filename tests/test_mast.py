from unittest.mock import Mock

import pytest
from astropy.table import Table

from astronomy_lab.mast import discover


def test_discovery():
    client = Mock()
    client.query_criteria.return_value = Table(
        {"obsid": [1, 2], "obs_id": ["a", "b"], "dataRights": ["PUBLIC", "PUBLIC"]}
    )
    result = discover(10, -20, limit=1, client=client)
    assert result["total_matches"] == 2
    assert result["observations"] == [{"obsid": "1", "obs_id": "a", "dataRights": "PUBLIC"}]
    kwargs = client.query_criteria.call_args.kwargs
    assert kwargs["obs_collection"] == "TESS"
    assert kwargs["dataRights"] == "PUBLIC"
    assert kwargs["radius"].value == 0.01


@pytest.mark.parametrize("ra,dec,radius,limit", [
    (360, 0, .01, 1), (0, 91, .01, 1), (0, 0, .2, 1),
    (0, 0, 0, 1), (float("nan"), 0, .01, 1), (0, 0, .01, 101),
])
def test_invalid_query(ra, dec, radius, limit):
    client = Mock()
    with pytest.raises(ValueError):
        discover(ra, dec, radius, limit, client=client)
    client.query_criteria.assert_not_called()


def test_empty():
    client = Mock()
    client.query_criteria.return_value = Table({"obsid": []})
    assert discover(0, 0, client=client)["observations"] == []
