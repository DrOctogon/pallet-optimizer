"""Stacking geometry and metrics (spec §5.4): centring a layer layout on the
pallet, overhang/underhang protrusion, per-layer-type layer count with its
limiting factor, bbox-centred transforms, and interlock selection via
bridging ratio. All lengths are integer units (micrometres); all public
functions accept and return Python ints.
"""

from dataclasses import dataclass
from typing import Sequence

from palletopt_solver.geometry import Rect, rects_overlap
from palletopt_solver.models import Limiting, Transform

# Sentinel for an unbounded `max_layers`: larger than any realistic avail_h
# or avail_mg / case_mg ratio, so it never spuriously becomes the minimum.
_UNBOUNDED_LAYERS = 10**18


def _bbox(rects: Sequence[Rect]) -> tuple[int, int, int, int]:
    xmin = min(r[0] for r in rects)
    ymin = min(r[1] for r in rects)
    xmax = max(r[0] + r[2] for r in rects)
    ymax = max(r[1] + r[3] for r in rects)
    return xmin, ymin, xmax, ymax


def center_on_pallet(rects: Sequence[Rect], L: int, W: int) -> tuple[Rect, ...]:
    """Translate `rects` so their bounding box is centred on `[0, L] x [0, W]`.

    `offset_x = (L - bbox_L) // 2 - xmin` (likewise y). Result sorted
    lexicographically.
    """
    xmin, ymin, xmax, ymax = _bbox(rects)
    bbox_l = xmax - xmin
    bbox_w = ymax - ymin
    offset_x = (L - bbox_l) // 2 - xmin
    offset_y = (W - bbox_w) // 2 - ymin
    return tuple(sorted((x + offset_x, y + offset_y, dx, dy) for x, y, dx, dy in rects))


@dataclass(frozen=True)
class Protrusion:
    overhang_length: int
    overhang_width: int
    underhang_length: int
    underhang_width: int


def protrusions(rects: Sequence[Rect], L: int, W: int) -> Protrusion:
    """Per-side protrusion of `rects` against the pallet `[0, L] x [0, W]`.

    `left = -xmin`, `right = xmax - L` (likewise `bottom`/`top` in y).
    `overhang_* = max(left, right)` (negative means the load sits inside the
    pallet edge on both sides). `underhang_* = max(0, -min(left, right))`.
    """
    xmin, ymin, xmax, ymax = _bbox(rects)
    left = -xmin
    right = xmax - L
    bottom = -ymin
    top = ymax - W
    return Protrusion(
        overhang_length=max(left, right),
        overhang_width=max(bottom, top),
        underhang_length=max(0, -min(left, right)),
        underhang_width=max(0, -min(bottom, top)),
    )


def layer_count(
    h: int,
    case_mg: int,
    n: int,
    avail_h: int,
    avail_mg: int,
    max_layers: int | None,
) -> tuple[int, Limiting]:
    """Number of layers of height `h` and `n` cases of `case_mg` each that
    fit in `avail_h` / `avail_mg`, capped by `max_layers`, with the limiting
    factor. Tie priority: height > weight > max_layers.
    """
    if n == 0:
        return 0, "height"
    k_h = avail_h // h
    k_w = avail_mg // (n * case_mg)
    k_m = max_layers if max_layers is not None else _UNBOUNDED_LAYERS
    k = min(k_h, k_w, k_m)
    if k_h == k:
        return k, "height"
    if k_w == k:
        return k, "weight"
    if k_m == k:
        return k, "max_layers"
    raise AssertionError("unreachable: k is the min of the three candidates")


def transform(rects: Sequence[Rect], kind: Transform) -> tuple[Rect, ...]:
    """Reflect/rotate `rects` about their own bounding-box centre.

    `mirror_length`: `x' = xmin + xmax - (x + dx)`.
    `mirror_width`: `y' = ymin + ymax - (y + dy)`.
    `rotate_180`: both. Result sorted lexicographically.
    """
    xmin, ymin, xmax, ymax = _bbox(rects)
    flip_x = kind in ("mirror_length", "rotate_180")
    flip_y = kind in ("mirror_width", "rotate_180")
    out = []
    for x, y, dx, dy in rects:
        nx = xmin + xmax - (x + dx) if flip_x else x
        ny = ymin + ymax - (y + dy) if flip_y else y
        out.append((nx, ny, dx, dy))
    return tuple(sorted(out))


def bridging_ratio(layer_a: Sequence[Rect], layer_b: Sequence[Rect]) -> float:
    """Fraction of `layer_b` rects whose footprint overlaps (positive area)
    at least 2 distinct `layer_a` rects. 0.0 if `layer_b` is empty.
    """
    if not layer_b:
        return 0.0
    bridged = 0
    for rb in layer_b:
        overlaps = 0
        for ra in layer_a:
            if rects_overlap(ra, rb):
                overlaps += 1
                if overlaps >= 2:
                    break
        if overlaps >= 2:
            bridged += 1
    return round(bridged / len(layer_b), 6)


def choose_interlock(
    rects: Sequence[Rect],
) -> tuple[Transform, tuple[Rect, ...], float] | None:
    """Pick the best interlock transform for `rects` (spec §5.4).

    Evaluates `rotate_180`, `mirror_length`, `mirror_width` in that order;
    excludes any transform whose resulting placement set equals the
    original. Among the remaining, picks the highest bridging ratio
    (`bridging_ratio(rects, transformed)`), first-found on ties. `None` if
    every transform yields the same set as the original.
    """
    original_set = set(rects)
    best: tuple[Transform, tuple[Rect, ...], float] | None = None
    for kind in ("rotate_180", "mirror_length", "mirror_width"):
        transformed = transform(rects, kind)
        if set(transformed) == original_set:
            continue
        ratio = bridging_ratio(rects, transformed)
        if best is None or ratio > best[2]:
            best = (kind, transformed, ratio)
    return best
