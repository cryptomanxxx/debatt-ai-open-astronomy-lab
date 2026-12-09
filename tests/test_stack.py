import numpy as np
import pytest

from astronomy_lab.stack import shift_stack


def test_moving_source():
    cube = np.zeros((5, 15, 15))
    offsets = [(i, -i) for i in range(5)]
    for frame, (dy, dx) in zip(cube, offsets):
        frame[7+dy, 7+dx] = 3
    aligned, coverage = shift_stack(cube, offsets)
    stationary, _ = shift_stack(cube, [(0, 0)] * 5)
    assert aligned[7, 7] == 3
    assert coverage[7, 7] == 5
    assert stationary[7, 7] == pytest.approx(.6)


def test_edges_and_nan():
    cube = np.array([[[1., 2., 3.], [4., np.nan, 6.]]])
    mean, count = shift_stack(cube, [(0, 1)])
    np.testing.assert_equal(mean, [[2., 3., np.nan], [np.nan, 6., np.nan]])
    np.testing.assert_equal(count, [[1, 1, 0], [0, 1, 0]])


def test_outside():
    mean, count = shift_stack(np.ones((1, 2, 2)), [(2, 0)])
    assert np.isnan(mean).all()
    assert not count.any()


@pytest.mark.parametrize("offsets", [[(0.5, 0)], [], [(0, 0), (1, 1)]])
def test_invalid_offsets(offsets):
    with pytest.raises(ValueError):
        shift_stack(np.ones((1, 2, 2)), offsets)
