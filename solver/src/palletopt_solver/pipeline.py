"""Pipeline: `solve()` orchestrates layer search (§5.2), the exact phase
(§5.3), stacking (§5.4), metrics (§5.5), and dedup/filter/rank (§5.6) across
every allowed upright for one `Inputs` request (spec §5.1).

Pure function: no I/O, no global mutable state; `time.perf_counter` feeds
only `meta.timings_ms`, never a search decision (ruling h).
"""

import time
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

from palletopt_solver.basic import column_layout, two_block_layout
from palletopt_solver.exact import ExactResult, exact_layer
from palletopt_solver.fiveblock import five_block
from palletopt_solver.geometry import Layout, Rect, bbox
from palletopt_solver.guillotine import GuillotineTable
from palletopt_solver.limits import container_dims, upright_footprint
from palletopt_solver.models import (
    Case,
    Family,
    Infeasible,
    Inputs,
    LengthWidth,
    Limiting,
    Meta,
    Placement,
    Reason,
    Solution,
    SolveResult,
    StackMode,
    Transform,
    Upright,
)
from palletopt_solver.raster import raster_points, upper_bound
from palletopt_solver.stacking import center_on_pallet, choose_interlock, layer_count, protrusions
from palletopt_solver.units import kg, mm, q, q_floor, qw, qw_floor
from palletopt_solver.version import SOLVER_VERSION

BUDGET_CELLS = 120_000_000

_UPRIGHTS: tuple[Upright, ...] = ("H", "W", "L")
_UPRIGHT_ORDER: dict[Upright, int] = {"H": 0, "W": 1, "L": 2}
_FAMILY_ORDER: dict[Family, int] = {
    "column": 0,
    "two_block": 1,
    "pinwheel": 2,
    "guillotine": 3,
    "optimized": 4,
}
# Guillotine/optimized/exact are skipped above this many raster points
# (spec §5.2 work budgets): column, two-block and pinwheel still run.
_GUILLOTINE_MAX_POINTS = 60_000


def _quantized_uprights(case: Case) -> list[tuple[Upright, int, int, int]]:
    """Step 1: quantized uprights in H, W, L order, skipping an upright
    whose `(sorted((a, b)), h)` duplicates an earlier one's."""
    seen: set[tuple[tuple[int, int], int]] = set()
    out: list[tuple[Upright, int, int, int]] = []
    for upright in _UPRIGHTS:
        if upright not in case.allowed_upright:
            continue
        a, b, h = upright_footprint(case.length_mm, case.width_mm, case.height_mm, upright)
        sorted_ab = sorted((a, b))
        key = ((sorted_ab[0], sorted_ab[1]), h)
        if key in seen:
            continue
        seen.add(key)
        out.append((upright, a, b, h))
    return out


def _dedup_layouts(layouts: list[Layout]) -> list[Layout]:
    """§5.6: dedup at the layer stage by normalized placement set, keeping
    the simplest family (column < two_block < pinwheel < guillotine <
    optimized)."""
    kept: dict[tuple[Rect, ...], Layout] = {}
    for layout in layouts:
        key = layout.normalized()
        existing = kept.get(key)
        if existing is None or _FAMILY_ORDER[layout.family] < _FAMILY_ORDER[existing.family]:
            kept[key] = layout
    return list(kept.values())


@dataclass(frozen=True)
class _BaseLayerSearch:
    """Immutable, picklable pre-exact work; no table or mutable layout list."""

    layouts: tuple[Layout, ...]
    optimized: Layout | None
    exact_eligible: bool
    complete: bool


# Owned by one design call and carried explicitly across worker boundaries.
# Including the per-upright budget share prevents reuse across different budgets.
type LayerCache = dict[tuple[int, int, int, int, int], _BaseLayerSearch]


def _base_layer_search(Lc: int, Wc: int, a: int, b: int, share: int) -> _BaseLayerSearch:
    """§5.2 families 1-4 plus the five-block optimized candidate, in order."""
    Rx = raster_points(Lc, a, b)
    Ry = raster_points(Wc, a, b)

    layouts: list[Layout] = []
    col = column_layout(Lc, Wc, a, b)
    if col is not None:
        layouts.append(col)
    two_block = two_block_layout(Lc, Wc, a, b, Rx, Ry)
    if two_block is not None:
        layouts.append(two_block)

    complete = True
    table: GuillotineTable | None = None
    if len(Rx) * len(Ry) <= _GUILLOTINE_MAX_POINTS:
        table = GuillotineTable.build(Lc, Wc, a, b)
    else:
        complete = False

    fb = five_block(Lc, Wc, a, b, Rx, Ry, table, share)
    if not fb.complete:
        complete = False
    if fb.pinwheel is not None:
        layouts.append(fb.pinwheel)

    if table is not None:
        guillotine_rects = table.rects(Lc, Wc)
        if guillotine_rects:
            layouts.append(Layout("guillotine", tuple(guillotine_rects)))

    return _BaseLayerSearch(tuple(layouts), fb.optimized, table is not None, complete)


def _get_base_layer_search(
    Lc: int, Wc: int, a: int, b: int, share: int, cache: LayerCache | None
) -> _BaseLayerSearch:
    key = (Lc, Wc, a, b, share)
    if cache is not None and key in cache:
        return cache[key]
    base = _base_layer_search(Lc, Wc, a, b, share)
    if cache is not None:
        cache[key] = base
    return base


def _layer_search(
    Lc: int,
    Wc: int,
    a: int,
    b: int,
    ub: int,
    share: int,
    exact_phase: bool,
    cache: LayerCache | None = None,
) -> tuple[list[Layout], int | None, bool]:
    """§5.2-§5.3: reuse only pre-exact work, then apply the exact delta.

    Returns `(deduped layouts, proven_optimum | None, search_complete)`.
    Preserve pre-dedup family order, hint selection and optimized tie-breaking.
    No exact result or stacking result is memoized.
    """
    base = _get_base_layer_search(Lc, Wc, a, b, share, cache)
    layouts = list(base.layouts)
    best_1_4 = max((layout.count for layout in layouts), default=0)

    exact_result: ExactResult | None = None
    if exact_phase and base.exact_eligible and best_1_4 < ub:
        Rx = raster_points(Lc, a, b)
        Ry = raster_points(Wc, a, b)
        hint_layout = max(layouts, key=lambda layout: layout.count, default=None)
        exact_result = exact_layer(Lc, Wc, a, b, Rx, Ry, ub, hint_layout)

    # "optimized" (ruling d): best of five-block-optimized and the exact
    # layout, preferring the five-block candidate on equal counts; emitted
    # only if it strictly beats every one of families 1-4.
    optimized_candidates = [
        candidate
        for candidate in (base.optimized, exact_result.layout if exact_result is not None else None)
        if candidate is not None
    ]
    best_final = best_1_4
    if optimized_candidates:
        best_candidate = max(optimized_candidates, key=lambda layout: layout.count)
        if best_candidate.count > best_1_4:
            layouts.append(best_candidate)
            best_final = best_candidate.count

    proven_optimum: int | None
    if best_final == ub:
        proven_optimum = ub
    elif exact_result is not None and exact_result.status == "OPTIMAL":
        proven_optimum = exact_result.count
    else:
        proven_optimum = None

    return _dedup_layouts(layouts), proven_optimum, base.complete


def _layer_sequence(stack_mode: StackMode, k: int) -> list[Literal["A", "B"]]:
    if stack_mode == "column":
        return ["A"] * k
    return ["A" if i % 2 == 0 else "B" for i in range(k)]


def _placements(rects: Sequence[Rect]) -> list[Placement]:
    return [Placement(x_mm=mm(x), y_mm=mm(y), dx_mm=mm(dx), dy_mm=mm(dy)) for x, y, dx, dy in rects]


def _bbox_dims(rects: Sequence[Rect]) -> tuple[int, int]:
    xmin, ymin, xmax, ymax = bbox(rects)
    return xmax - xmin, ymax - ymin


def _build_solution(
    *,
    upright: Upright,
    family: Family,
    stack_mode: StackMode,
    interlock_transform: Transform | None,
    n: int,
    k: int,
    limiting: Limiting,
    ub: int,
    proven_optimum: int | None,
    layer_a_rects: tuple[Rect, ...],
    layer_b_rects: tuple[Rect, ...] | None,
    protrusion_um: tuple[int, int, int, int],
    pallet_L: int,
    pallet_W: int,
    pallet_h_um: int,
    pallet_mg: int,
    a: int,
    b: int,
    h: int,
    case_mg: int,
    avail_h: int,
    bridging: float,
) -> Solution:
    """§5.5 metrics for one stack mode of one surviving layout. Ruling (b):
    area/cube efficiency are computed from integer products, divided once."""
    overhang_length, overhang_width, underhang_length, underhang_width = protrusion_um
    load_length_um, load_width_um = _bbox_dims(layer_a_rects)
    load_height_um = pallet_h_um + k * h
    gross_mg = pallet_mg + n * k * case_mg
    area_efficiency = round((n * a * b) / (pallet_L * pallet_W), 6)
    cube_efficiency = round((n * k * a * b * h) / (pallet_L * pallet_W * avail_h), 6)
    return Solution(
        solution_key=f"{upright}|{family}|{stack_mode}",
        upright=upright,
        family=family,
        stack_mode=stack_mode,
        interlock_transform=interlock_transform,
        cases_per_layer=n,
        layers=k,
        cases_per_pallet=n * k,
        load_length_mm=mm(load_length_um),
        load_width_mm=mm(load_width_um),
        load_height_mm=mm(load_height_um),
        gross_weight_kg=kg(gross_mg),
        overhang_mm=LengthWidth(length=mm(overhang_length), width=mm(overhang_width)),
        underhang_mm=LengthWidth(length=mm(underhang_length), width=mm(underhang_width)),
        area_efficiency=area_efficiency,
        cube_efficiency=cube_efficiency,
        bridging_ratio=bridging,
        limiting_factor=limiting,
        layer_upper_bound=ub,
        proven_optimal=proven_optimum is not None and n == proven_optimum,
        layer_a=_placements(layer_a_rects),
        layer_b=None if layer_b_rects is None else _placements(layer_b_rects),
        layer_sequence=_layer_sequence(stack_mode, k),
    )


def _stack_upright(
    *,
    upright: Upright,
    layouts: list[Layout],
    ub: int,
    proven_optimum: int | None,
    a: int,
    b: int,
    h: int,
    case_mg: int,
    avail_h: int,
    avail_mg: int,
    max_layers: int | None,
    pallet_L: int,
    pallet_W: int,
    pallet_h_um: int,
    pallet_mg: int,
    max_underhang_length_um: int | None,
    max_underhang_width_um: int | None,
) -> tuple[list[Solution], int, Reason | None]:
    """§5.4-§5.6 stacking, metrics and the underhang filter for one
    upright's deduped layer layouts.

    Returns `(kept solutions, hidden-by-underhang count, infeasible reason
    | None)`. The reason (ruling f, restricted to running uprights: NO_FIT
    and CASE_TOO_TALL are decided by the caller before this runs) is
    `LAYER_TOO_HEAVY` if every layout's full layer exceeded the weight
    allowance (`k == 0`, which here is always the weight term: height was
    pre-checked and `max_layers` is `>= 1` or unbounded), else
    `ALL_HIDDEN_BY_UNDERHANG` if every would-be solution was dropped by the
    underhang filter, else `None`.
    """
    kept: list[Solution] = []
    hidden = 0
    any_layer_fits_weight = False

    for layout in layouts:
        n = layout.count
        centred = center_on_pallet(layout.rects, pallet_L, pallet_W)
        k, limiting = layer_count(h, case_mg, n, avail_h, avail_mg, max_layers)
        if k == 0:
            continue
        any_layer_fits_weight = True

        protrusion = protrusions(centred, pallet_L, pallet_W)
        exceeds_underhang = (
            max_underhang_length_um is not None and protrusion.underhang_length > max_underhang_length_um
        ) or (max_underhang_width_um is not None and protrusion.underhang_width > max_underhang_width_um)
        protrusion_um = (
            protrusion.overhang_length,
            protrusion.overhang_width,
            protrusion.underhang_length,
            protrusion.underhang_width,
        )

        candidates = [
            _build_solution(
                upright=upright,
                family=layout.family,
                stack_mode="column",
                interlock_transform=None,
                n=n,
                k=k,
                limiting=limiting,
                ub=ub,
                proven_optimum=proven_optimum,
                layer_a_rects=centred,
                layer_b_rects=None,
                protrusion_um=protrusion_um,
                pallet_L=pallet_L,
                pallet_W=pallet_W,
                pallet_h_um=pallet_h_um,
                pallet_mg=pallet_mg,
                a=a,
                b=b,
                h=h,
                case_mg=case_mg,
                avail_h=avail_h,
                bridging=0.0,
            )
        ]
        if k >= 2:
            interlock = choose_interlock(centred)
            if interlock is not None:
                kind, rects_b, ratio = interlock
                candidates.append(
                    _build_solution(
                        upright=upright,
                        family=layout.family,
                        stack_mode="interlock",
                        interlock_transform=kind,
                        n=n,
                        k=k,
                        limiting=limiting,
                        ub=ub,
                        proven_optimum=proven_optimum,
                        layer_a_rects=centred,
                        layer_b_rects=rects_b,
                        protrusion_um=protrusion_um,
                        pallet_L=pallet_L,
                        pallet_W=pallet_W,
                        pallet_h_um=pallet_h_um,
                        pallet_mg=pallet_mg,
                        a=a,
                        b=b,
                        h=h,
                        case_mg=case_mg,
                        avail_h=avail_h,
                        bridging=ratio,
                    )
                )

        if exceeds_underhang:
            hidden += len(candidates)
        else:
            kept.extend(candidates)

    reason: Reason | None = None
    if not kept:
        reason = "LAYER_TOO_HEAVY" if not any_layer_fits_weight else "ALL_HIDDEN_BY_UNDERHANG"
    return kept, hidden, reason


def solve(
    request: Inputs,
    *,
    exact_phase: bool = True,
    budget_cells: int = BUDGET_CELLS,
    _layer_cache: LayerCache | None = None,
) -> SolveResult:
    """Public entry point (spec §5.1): layer search, exact phase, stacking,
    metrics, dedup/filter, and rank across every allowed upright."""
    t0 = time.perf_counter()

    pallet_L = q(request.pallet.length_mm)
    pallet_W = q(request.pallet.width_mm)
    pallet_h_um = q(request.pallet.height_mm)
    pallet_mg = qw(request.pallet.weight_kg)
    case_mg = qw(request.case.weight_kg)

    Lc, Wc = container_dims(
        request.pallet.length_mm,
        request.pallet.width_mm,
        request.constraints.max_overhang_mm.length,
        request.constraints.max_overhang_mm.width,
    )
    avail_h = q_floor(request.constraints.max_load_height_mm) - pallet_h_um
    avail_mg = qw_floor(request.constraints.max_gross_weight_kg) - pallet_mg

    max_underhang = request.constraints.max_underhang_mm
    max_underhang_length_um = q_floor(max_underhang.length) if max_underhang.length is not None else None
    max_underhang_width_um = q_floor(max_underhang.width) if max_underhang.width is not None else None

    uprights = _quantized_uprights(request.case)

    infeasible_reasons: dict[Upright, Reason] = {}
    running: list[tuple[Upright, int, int, int]] = []
    for upright, a, b, h in uprights:
        fits = (a <= Lc and b <= Wc) or (b <= Lc and a <= Wc)
        if not fits:
            infeasible_reasons[upright] = "NO_FIT"
            continue
        if h > avail_h:
            infeasible_reasons[upright] = "CASE_TOO_TALL"
            continue
        running.append((upright, a, b, h))

    n_running = len(running)
    share = budget_cells // n_running if n_running else 0

    search_complete = True
    hidden_by_underhang = 0
    solutions: list[Solution] = []

    for upright, a, b, h in running:
        ub = upper_bound(Lc, Wc, a, b)
        layouts, proven_optimum, complete = _layer_search(Lc, Wc, a, b, ub, share, exact_phase, _layer_cache)
        if not complete:
            search_complete = False

        kept, hidden, reason = _stack_upright(
            upright=upright,
            layouts=layouts,
            ub=ub,
            proven_optimum=proven_optimum,
            a=a,
            b=b,
            h=h,
            case_mg=case_mg,
            avail_h=avail_h,
            avail_mg=avail_mg,
            max_layers=request.constraints.max_layers,
            pallet_L=pallet_L,
            pallet_W=pallet_W,
            pallet_h_um=pallet_h_um,
            pallet_mg=pallet_mg,
            max_underhang_length_um=max_underhang_length_um,
            max_underhang_width_um=max_underhang_width_um,
        )
        hidden_by_underhang += hidden
        solutions.extend(kept)
        if reason is not None:
            infeasible_reasons[upright] = reason

    def _rank_key(sol: Solution) -> tuple[int, float, int, int, int]:
        return (
            -sol.cases_per_pallet,
            sol.load_height_mm,
            _FAMILY_ORDER[sol.family],
            0 if sol.stack_mode == "column" else 1,
            _UPRIGHT_ORDER[sol.upright],
        )

    solutions.sort(key=_rank_key)
    solutions = solutions[:50]

    infeasible = [
        Infeasible(upright=upright, reason=infeasible_reasons[upright])
        for upright, _, _, _ in uprights
        if upright in infeasible_reasons
    ]

    elapsed_ms = (time.perf_counter() - t0) * 1000
    meta = Meta(
        search_complete=search_complete,
        hidden_by_underhang=hidden_by_underhang,
        infeasible=infeasible,
        timings_ms={"total": round(elapsed_ms, 1)},
    )
    return SolveResult(
        schema_version=1,
        solver_version=SOLVER_VERSION,
        solutions=solutions,
        meta=meta,
    )
