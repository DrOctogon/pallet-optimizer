"""Placers for the mixed-pallet solver (task S1), spec §5.2: extreme
point (bottom-left) and max-rects best-short-side-fit (Jylänki 2010).

Both are pure: items are placed in the given order, never reordered;
both in-plane rotations are tried (unrotated first) unless the item's
footprint is square, in which case there is only one distinct
orientation. All lengths are integer micrometres.
"""

from collections.abc import Callable, Sequence

from palletopt_solver.mixed.geom import Item, Placed, Rect


def _orientations(item: Item) -> list[tuple[int, int]]:
    """(dx, dy) candidates for `item`, unrotated first. A square
    footprint (dx == dy) has only one distinct orientation, so it is
    never duplicated as a rotated candidate."""
    if item.dx == item.dy:
        return [(item.dx, item.dy)]
    return [(item.dx, item.dy), (item.dy, item.dx)]


def extreme_point(deck_l: int, deck_w: int, items: Sequence[Item]) -> tuple[list[Placed], list[Item]]:
    """Bottom-left / extreme-point placer (spec §5.2).

    Candidate anchor points start with the deck corner and gain the
    top-left and bottom-right corners of every placed rect (a set, so
    duplicates collapse). For each item, in the given order: candidate
    points are tried lowest-y then lowest-x; at each point both
    orientations are tried, unrotated before rotated; the first
    (point, orientation) that fits inside the deck and does not overlap
    an already-placed rect is used. An item with no fitting point in
    any orientation is unplaced.
    """
    placed: list[Placed] = []
    placed_rects: list[Rect] = []
    unplaced: list[Item] = []
    points: set[tuple[int, int]] = {(0, 0)}

    for item in items:
        chosen: Rect | None = None
        for px, py in sorted(points, key=lambda p: (p[1], p[0])):
            for dx, dy in _orientations(item):
                if px + dx > deck_l or py + dy > deck_w:
                    continue
                candidate = Rect(x=px, y=py, dx=dx, dy=dy)
                if any(candidate.overlap(r) > 0 for r in placed_rects):
                    continue
                chosen = candidate
                break
            if chosen is not None:
                break

        if chosen is None:
            unplaced.append(item)
            continue

        placed.append(Placed(item=item, rect=chosen))
        placed_rects.append(chosen)
        points.add((chosen.x, chosen.y + chosen.dy))
        points.add((chosen.x + chosen.dx, chosen.y))

    return placed, unplaced


def _split_free_rect(free: Rect, placed: Rect) -> list[Rect]:
    """Split `free` against a newly placed rect it overlaps, into up to
    4 maximal pieces (left, right, bottom, top) that avoid `placed`'s
    footprint. Zero-area pieces are dropped."""
    pieces: list[Rect] = []
    if placed.x > free.x:
        pieces.append(Rect(x=free.x, y=free.y, dx=placed.x - free.x, dy=free.dy))
    if placed.x + placed.dx < free.x + free.dx:
        nx = placed.x + placed.dx
        pieces.append(Rect(x=nx, y=free.y, dx=free.x + free.dx - nx, dy=free.dy))
    if placed.y > free.y:
        pieces.append(Rect(x=free.x, y=free.y, dx=free.dx, dy=placed.y - free.y))
    if placed.y + placed.dy < free.y + free.dy:
        ny = placed.y + placed.dy
        pieces.append(Rect(x=free.x, y=ny, dx=free.dx, dy=free.y + free.dy - ny))
    return [r for r in pieces if r.dx > 0 and r.dy > 0]


def _contains(outer: Rect, inner: Rect) -> bool:
    """Whether `inner` is fully inside `outer` (used to prune a free
    rect that is a strict-or-equal subset of another)."""
    return (
        outer.x <= inner.x
        and outer.y <= inner.y
        and outer.x + outer.dx >= inner.x + inner.dx
        and outer.y + outer.dy >= inner.y + inner.dy
    )


def _update_free_rects(free_rects: list[Rect], placed: Rect) -> list[Rect]:
    """Maximal-rectangles free-list maintenance after placing `placed`
    (spec §5.2 / "the spike's split-formula bug"): **every** free rect
    that overlaps the new placement is split — a placement spanning two
    free rects must split both, not just the one it was placed into —
    then any resulting free rect that is fully contained in another is
    pruned (duplicates collapse to the first occurrence)."""
    candidates: list[Rect] = []
    for free in free_rects:
        if free.overlap(placed) > 0:
            candidates.extend(_split_free_rect(free, placed))
        else:
            candidates.append(free)

    pruned: list[Rect] = []
    for i, rect in enumerate(candidates):
        if rect in pruned:
            continue
        if any(
            j != i and _contains(candidates[j], rect) and not _contains(rect, candidates[j])
            for j in range(len(candidates))
        ):
            continue
        pruned.append(rect)
    return pruned


def max_rects(deck_l: int, deck_w: int, items: Sequence[Item]) -> tuple[list[Placed], list[Item]]:
    """Max-rects placer, best short-side fit then best long-side fit
    (Jylänki 2010, spec §5.2). A free list of maximal rectangles starts
    as the whole deck and is split and pruned after each placement.

    Tie-break among candidate (free rect, orientation) pairs: smallest
    leftover short side, then smallest leftover long side, then lowest
    free-rect y, then lowest free-rect x, then unrotated before
    rotated.
    """
    placed: list[Placed] = []
    unplaced: list[Item] = []
    free_rects: list[Rect] = [Rect(x=0, y=0, dx=deck_l, dy=deck_w)]

    for item in items:
        best_key: tuple[int, int, int, int, int] | None = None
        best_rect: Rect | None = None
        for free in free_rects:
            for rotated, (dx, dy) in enumerate(_orientations(item)):
                if dx > free.dx or dy > free.dy:
                    continue
                leftover_short = min(free.dx - dx, free.dy - dy)
                leftover_long = max(free.dx - dx, free.dy - dy)
                key = (leftover_short, leftover_long, free.y, free.x, rotated)
                if best_key is None or key < best_key:
                    best_key = key
                    best_rect = Rect(x=free.x, y=free.y, dx=dx, dy=dy)

        if best_rect is None:
            unplaced.append(item)
            continue

        placed.append(Placed(item=item, rect=best_rect))
        free_rects = _update_free_rects(free_rects, best_rect)

    return placed, unplaced


PLACERS: dict[str, Callable[[int, int, Sequence[Item]], tuple[list[Placed], list[Item]]]] = {
    "extreme_point": extreme_point,
    "max_rects": max_rects,
}
