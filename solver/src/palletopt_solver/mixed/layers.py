"""Layer construction for the mixed-pallet solver (task S4): height
bands, mixed-layer packing (via the S1 placers), per-SKU full/partial
layers, and centring (C6). Spec: §5.1 steps 3-5, §5.3, §5.4, C6.

All geometry is integer micrometres, all weights integer milligrams.
"""

from collections.abc import Sequence

from palletopt_solver.mixed.geom import Budget, Item, LayerKind, LayerPlan, Placed, Rect, SkuLayer
from palletopt_solver.mixed.placers import PLACERS


def _in_deck(rects: Sequence[Rect], deck_l: int, deck_w: int) -> bool:
    return all(0 <= r.x and r.x + r.dx <= deck_l and 0 <= r.y and r.y + r.dy <= deck_w for r in rects)


def full_layer(sku: SkuLayer, deck_l: int, deck_w: int) -> LayerPlan:
    """A full single-SKU layer (spec §5.1 step 3): one placement per
    `sku.rects`, in harvested order, already centred by slice 1 -- the
    rects are used exactly as harvested, never re-centred here."""
    assert _in_deck(sku.rects, deck_l, deck_w)
    placements = tuple(
        Placed(
            item=Item(
                key=i,
                sku_index=sku.sku_index,
                dx=rect.dx,
                dy=rect.dy,
                dz=sku.dz,
                weight=sku.weight,
                top_only=False,
            ),
            rect=rect,
        )
        for i, rect in enumerate(sku.rects)
    )
    return LayerPlan(kind="full", height=sku.dz, placements=placements)


def _dist2_key(rect: Rect, deck_l: int, deck_w: int) -> tuple[int, int, int]:
    """§5.4's compound key `(squared distance of rect centre to deck
    centre, y, x)`, as a single stable sort key -- never `sorted(key=dist)`
    alone (criterion 2 is the tie-break regression). Centres are doubled
    before differencing against the (also doubled) deck centre so the
    comparison never needs a fractional micrometre, even when a deck
    dimension is odd."""
    dcx = 2 * rect.x + rect.dx - deck_l
    dcy = 2 * rect.y + rect.dy - deck_w
    return (dcx * dcx + dcy * dcy, rect.y, rect.x)


def partial_layer(sku: SkuLayer, rem: int, deck_l: int, deck_w: int) -> LayerPlan:
    """A partial layer of `rem` cases of `sku` (spec §5.4): the `rem`
    placements of `sku`'s full layer nearest the deck centre, by the
    compound key `(dist2, y, x)`. Support against the same SKU's full
    layer below is 100% by construction (it's a strict subset of the
    same rects)."""
    assert 0 < rem <= len(sku.rects)
    assert _in_deck(sku.rects, deck_l, deck_w)
    chosen = sorted(sku.rects, key=lambda r: _dist2_key(r, deck_l, deck_w))[:rem]
    placements = tuple(
        Placed(
            item=Item(
                key=i,
                sku_index=sku.sku_index,
                dx=rect.dx,
                dy=rect.dy,
                dz=sku.dz,
                weight=sku.weight,
                top_only=False,
            ),
            rect=rect,
        )
        for i, rect in enumerate(chosen)
    )
    return LayerPlan(kind="partial", height=sku.dz, placements=placements)


def height_bands(items: Sequence[Item], tol_ppm: int) -> list[list[Item]]:
    """§5.1 step 4: items sorted by height desc then SKU order (ties by
    `key` for full determinism); a case joins the open band while
    `height >= anchor * (1 - tol)`, exact integer ppm comparison, where
    `anchor` is the band's tallest (first) item."""
    ordered = sorted(items, key=lambda it: (-it.dz, it.sku_index, it.key))
    bands: list[list[Item]] = []
    current: list[Item] = []
    anchor = 0
    for item in ordered:
        if current and item.dz * 1_000_000 >= anchor * (1_000_000 - tol_ppm):
            current.append(item)
        else:
            if current:
                bands.append(current)
            current = [item]
            anchor = item.dz
    if current:
        bands.append(current)
    return bands


def centre(layer: LayerPlan, deck_l: int, deck_w: int) -> LayerPlan:
    """C6: translate `layer` so its placements' bounding box is centred
    on the deck, offset rounded down to whole micrometres. Translation
    never changes a layer's fit (same shape, just shifted)."""
    if not layer.placements:
        return layer
    min_x = min(p.rect.x for p in layer.placements)
    min_y = min(p.rect.y for p in layer.placements)
    max_x = max(p.rect.x + p.rect.dx for p in layer.placements)
    max_y = max(p.rect.y + p.rect.dy for p in layer.placements)
    offset_x = (deck_l - (max_x - min_x)) // 2 - min_x
    offset_y = (deck_w - (max_y - min_y)) // 2 - min_y
    if offset_x == 0 and offset_y == 0:
        return layer
    placements = tuple(
        Placed(
            item=p.item,
            rect=Rect(x=p.rect.x + offset_x, y=p.rect.y + offset_y, dx=p.rect.dx, dy=p.rect.dy),
        )
        for p in layer.placements
    )
    return LayerPlan(kind=layer.kind, height=layer.height, placements=placements)


def pack_bands(
    bands: Sequence[Sequence[Item]], placer: str, budget: Budget, *, kind: LayerKind
) -> list[LayerPlan]:
    """§5.1 step 4: each band packed into successive layers by `placer`.
    Items are sorted area desc, weight desc, SKU order, `key` asc before
    every placer call. A layer is weight-capped to `budget.payload` (a
    mixed layer alone must fit the pallet's own weight budget) by only
    offering the placer a weight-capped leading subset of the band's
    remaining items; whatever the placer leaves unplaced, plus whatever
    the weight cap held back, carries over to the next layer in the same
    order. Each layer's height is its tallest placed case; every layer is
    centred (C6). R17: raises `AssertionError` rather than silently
    dropping items if a capped subset can't be placed at all."""
    placer_fn = PLACERS[placer]
    layers: list[LayerPlan] = []
    for band in bands:
        items = sorted(band, key=lambda it: (-(it.dx * it.dy), -it.weight, it.sku_index, it.key))
        while items:
            subset: list[Item] = []
            weight_acc = 0
            for item in items:
                if subset and weight_acc + item.weight > budget.payload:
                    break
                subset.append(item)
                weight_acc += item.weight
            rest = items[len(subset) :]
            placed, unplaced = placer_fn(budget.deck_l, budget.deck_w, subset)
            if not placed:
                # R17: nothing in the capped (non-empty, by construction --
                # the loop above always accepts at least the first item)
                # subset fit the deck at all. Harvested footprints already
                # passed a single-case placement, so this should not happen;
                # a silent `break` would drop `subset` and `rest` with no
                # signal, violating the "no case lost" invariant. Fail loud.
                raise AssertionError(
                    f"pack_bands: a weight-capped subset of {len(subset)} item(s) "
                    f"(kind={kind!r}) could not be placed at all by the {placer!r} placer "
                    "on an empty deck -- no case may be silently dropped"
                )
            height = max(p.item.dz for p in placed)
            layer = LayerPlan(kind=kind, height=height, placements=tuple(placed))
            layers.append(centre(layer, budget.deck_l, budget.deck_w))
            items = unplaced + rest
    return layers
