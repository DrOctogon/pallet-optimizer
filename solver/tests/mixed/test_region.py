"""Unit tests for the largest-fully-covered-rectangle computation used by
task S7's support-aware `stack` plans (R25 step 2). `largest_covered_rect`
takes a set of disjoint (never-overlapping, as placements within one
layer always are) axis-aligned rects and returns the largest-area
axis-aligned rectangle that is 100% covered by their union -- exact
integer micrometres, no floats, deterministic tie-break (first found in
a fixed row/column scan order; ties only ever differ in area/density/
height at the `stack.py` call site, never here).
"""

from palletopt_solver.mixed.geom import Rect
from palletopt_solver.mixed.region import largest_covered_rect


def _area_fully_covered(candidate: Rect, rects: list[Rect]) -> bool:
    """Independent brute-force check: every unit of `candidate`'s area is
    covered by the union of `rects` -- computed as "sum of candidate's
    overlap with each rect, assuming rects are disjoint, equals
    candidate's own area" (no double counting since `rects` never
    overlap each other)."""
    covered = sum(candidate.overlap(r) for r in rects)
    return covered == candidate.area()


def test_empty_input_returns_none():
    assert largest_covered_rect([]) is None


def test_single_rect_returns_itself():
    rect = Rect(x=10, y=20, dx=300, dy=400)
    got = largest_covered_rect([rect])
    assert got == rect


def test_two_touching_rects_merge_into_one_larger_rect():
    # Two rects sharing a full edge (same y range) tile into one bigger
    # rectangle -- the largest covered rect must be the merged one, not
    # either half.
    left = Rect(x=0, y=0, dx=100, dy=200)
    right = Rect(x=100, y=0, dx=150, dy=200)
    got = largest_covered_rect([left, right])
    assert got == Rect(x=0, y=0, dx=250, dy=200)


def test_l_shape_returns_the_larger_of_the_two_arms_not_the_bbox():
    # An L: a wide-short arm and a narrow-tall arm sharing a corner cell.
    # The full bounding box has an uncovered notch, so the true answer is
    # the larger of the two arms (here the tall arm, 100 x 300 = 30,000,
    # vs the wide arm 300 x 100 = 30,000 -- tie; just assert it's one of
    # the two legal maximal rects and never the uncovered bbox).
    wide_arm = Rect(x=0, y=0, dx=300, dy=100)
    tall_arm = Rect(x=0, y=0, dx=100, dy=300)
    rects = [wide_arm, tall_arm]
    # NB wide_arm and tall_arm overlap in the shared 100x100 corner; that
    # violates the "disjoint" precondition, so split the wide arm's
    # footprint so the two pieces are genuinely disjoint (as real flush
    # placements always are) while the union is still an L shape.
    wide_arm_split = Rect(x=100, y=0, dx=200, dy=100)
    rects = [wide_arm_split, tall_arm]
    got = largest_covered_rect(rects)
    assert got is not None
    assert _area_fully_covered(got, rects)
    bbox_area = 300 * 300
    assert got.area() < bbox_area
    # Any of several 300x100-area rects legally tile this L (the tall
    # arm itself, the wide arm's split piece, or the bottom strip
    # 0<=y<100 that both pieces happen to cover together) -- the
    # contract is "fully covered and maximal", not one specific rect.
    assert got.area() == 300 * 100


def test_rect_with_a_hole_returns_a_covering_rect_that_avoids_it():
    # A 300x300 square with a 100x100 hole punched out of its centre,
    # represented as 4 disjoint bands around the hole. The full bbox
    # (300x300) is NOT fully covered (the hole), so the answer must be
    # strictly smaller and must be a rectangle entirely covered by the
    # bands (e.g. one of the two 300x100 full-width bands).
    top = Rect(x=0, y=0, dx=300, dy=100)
    bottom = Rect(x=0, y=200, dx=300, dy=100)
    left = Rect(x=0, y=100, dx=100, dy=100)
    right = Rect(x=200, y=100, dx=100, dy=100)
    rects = [top, bottom, left, right]
    got = largest_covered_rect(rects)
    assert got is not None
    assert _area_fully_covered(got, rects)
    assert got.area() == 300 * 100
    assert got in (top, bottom)


def test_grid_of_small_tiles_recombines_into_the_full_bbox():
    # A 3x3 grid of equal tiles, fully tiling a 300x300 square with no
    # gaps -- the largest covered rect must be the whole square, proving
    # the algorithm merges many small disjoint pieces back together.
    rects = [Rect(x=i * 100, y=j * 100, dx=100, dy=100) for i in range(3) for j in range(3)]
    got = largest_covered_rect(rects)
    assert got == Rect(x=0, y=0, dx=300, dy=300)


def test_adversarial_staircase_picks_the_true_maximal_rect():
    # A "staircase" of rects, each shifted right and up from the last,
    # each only touching its neighbour along a short edge -- there is no
    # single rectangle larger than one step's own footprint that is
    # fully covered (each step only abuts its neighbour along a thin
    # strip, not a full shared edge), so the true answer is exactly one
    # step, never a merge across steps.
    step_w, step_h = 50, 200
    rects = [Rect(x=i * step_w, y=i * step_h, dx=step_w, dy=step_h) for i in range(5)]
    got = largest_covered_rect(rects)
    assert got is not None
    assert _area_fully_covered(got, rects)
    assert got.area() == step_w * step_h


def test_non_uniform_row_and_column_sizes_pick_the_true_largest_by_real_area():
    # Two rows of very different real height, both spanning the same two
    # unevenly-sized columns -- regression for the weighted-histogram
    # computation: candidate rectangles with equal *index-range* size can
    # have very different *real* micrometre areas, and the algorithm must
    # compare real areas, not grid-cell counts.
    # Row A: y in [0, 10) (thin), Row B: y in [10, 1000) (thick).
    # Col 1: x in [0, 5) (thin), Col 2: x in [5, 2000) (thick).
    a1 = Rect(x=0, y=0, dx=5, dy=10)
    a2 = Rect(x=5, y=0, dx=1995, dy=10)
    b1 = Rect(x=0, y=10, dx=5, dy=990)
    b2 = Rect(x=5, y=10, dx=1995, dy=990)
    rects = [a1, a2, b1, b2]
    got = largest_covered_rect(rects)
    assert got == Rect(x=0, y=0, dx=2000, dy=1000)  # the whole thing tiles with no gaps


def test_deterministic_tie_break_is_stable_across_calls():
    wide_arm_split = Rect(x=100, y=0, dx=200, dy=100)
    tall_arm = Rect(x=0, y=0, dx=100, dy=300)
    rects = [wide_arm_split, tall_arm]
    first = largest_covered_rect(rects)
    second = largest_covered_rect(list(reversed(rects)))
    assert first == second


def test_many_small_tiles_with_one_gap_rejects_the_full_bbox():
    # 5x5 grid of 100um tiles, one tile missing (a hole) -- "cap work for
    # layers > 300 placements" doesn't apply here (24 rects), so this
    # must still find the true answer: with only row/column index 2
    # broken, the best fully-covered block is a 2-row (or 2-column) band
    # spanning the other 4 indices (500 x 200 = 100,000), not the gapped
    # 500x500 bbox and not merely a single undisturbed row (500x100).
    missing = (2, 2)
    rects = [
        Rect(x=i * 100, y=j * 100, dx=100, dy=100) for i in range(5) for j in range(5) if (i, j) != missing
    ]
    got = largest_covered_rect(rects)
    assert got is not None
    assert _area_fully_covered(got, rects)
    assert got.area() == 500 * 200  # a 2-row or 2-column band avoiding the hole's index
    assert got.area() < 500 * 500
