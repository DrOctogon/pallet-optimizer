import numpy as np
from palletopt_solver.raster import floor_index, homogeneous_count, raster_points, upper_bound


def test_raster_points_two_generators():
    assert raster_points(10, 3, 5).tolist() == [0, 3, 5, 6, 8, 9, 10]


def test_raster_points_single_generator_when_equal():
    assert raster_points(13, 4, 4).tolist() == [0, 4, 8, 12]


def test_raster_points_sorted_unique_int64():
    r = raster_points(10, 3, 5)
    assert isinstance(r, np.ndarray)
    assert r.dtype == np.int64
    assert list(r) == sorted(set(r.tolist()))


def test_raster_points_matches_spike_48_16_12():
    assert raster_points(48, 16, 12).tolist() == [0, 12, 16, 24, 28, 32, 36, 40, 44, 48]


def test_raster_points_matches_spike_40_16_12():
    assert raster_points(40, 16, 12).tolist() == [0, 12, 16, 24, 28, 32, 36, 40]


def test_raster_points_no_length_indexed_array():
    # Must not allocate anything proportional to D; only to the (small) point set.
    assert raster_points(1_219_200, 61_000, 41_000).size < 1000


def test_raster_points_return_type_is_python_int_compatible():
    r = raster_points(10, 3, 5)
    assert all(isinstance(int(v), int) for v in r)


def test_floor_index():
    r = raster_points(10, 3, 5)
    assert floor_index(r, 7) == 3
    assert floor_index(r, 10) == 6
    assert floor_index(r, 0) == 0


def test_floor_index_returns_python_int():
    r = raster_points(10, 3, 5)
    result = floor_index(r, 7)
    assert isinstance(result, int)
    assert not isinstance(result, np.integer)


def test_upper_bound():
    assert upper_bound(13, 8, 4, 4) == 6
    assert upper_bound(48, 40, 16, 12) == 10


def test_upper_bound_returns_python_int():
    assert isinstance(upper_bound(13, 8, 4, 4), int)


def test_homogeneous_count():
    assert homogeneous_count(48, 40, 16, 12) == 9
    assert homogeneous_count(3, 3, 2, 1) == 3


def test_homogeneous_count_returns_python_int():
    assert isinstance(homogeneous_count(48, 40, 16, 12), int)
