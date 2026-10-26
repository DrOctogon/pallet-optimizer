"""I6 proposal 3: vectorized overlap counts must match the old integer loop."""

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from palletopt_solver import geometry, stacking


def _old_bridged_count(layer_a, layer_b):
    bridged = 0
    for rb in layer_b:
        overlaps = 0
        for ra in layer_a:
            if geometry.rects_overlap(ra, rb):
                overlaps += 1
                if overlaps >= 2:
                    break
        if overlaps >= 2:
            bridged += 1
    return bridged


_rect = st.tuples(st.integers(-100, 100), st.integers(-100, 100), st.integers(0, 100), st.integers(0, 100))


@settings(max_examples=300, deadline=None)
@given(st.lists(_rect, max_size=80), st.lists(_rect, max_size=80))
def test_vectorized_bridged_integer_count_equals_old_loop(layer_a, layer_b):
    expected = _old_bridged_count(layer_a, layer_b)
    assert geometry.bridged_rect_count(layer_a, layer_b) == expected
    ratio = round(expected / len(layer_b), 6) if layer_b else 0.0
    assert stacking.bridging_ratio(layer_a, layer_b) == ratio


@pytest.mark.parametrize("offset", [0, -(2**63), 2**63 - 1, 10**40])
def test_edges_duplicates_degenerate_and_python_integer_endpoints(offset):
    layer_a = [(offset, 0, 10, 10), (offset + 10, 0, 10, 10)]
    layer_b = [
        (offset + 5, 0, 10, 10),  # bridges both
        (offset + 20, 0, 10, 10),  # edge touch only
        (offset, 10, 20, 10),  # edge touch only
        (offset, 0, 0, 10),  # zero-area footprint
    ]
    assert geometry.bridged_rect_count(layer_a, layer_b) == 1
    assert stacking.bridging_ratio(layer_a, layer_b) == 0.25
    # Preserve the old loop's entry-count semantics, including repeated rects.
    assert geometry.bridged_rect_count([layer_a[0], layer_a[0]], [layer_a[0]]) == 1


def test_large_shifted_grid_matches_old_loop_across_chunks():
    layer_a = [(x * 1000, y * 1000, 1000, 1000) for x in range(30) for y in range(20)]
    layer_b = [(x + 500, y + 500, dx, dy) for x, y, dx, dy in layer_a]
    expected = _old_bridged_count(layer_a, layer_b)
    assert geometry.bridged_rect_count(layer_a, layer_b) == expected
    assert stacking.bridging_ratio(layer_a, layer_b) == round(expected / len(layer_b), 6)
