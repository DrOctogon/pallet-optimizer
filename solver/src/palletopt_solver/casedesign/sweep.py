"""Candidate pipeline for Case Designer (task P6, spec §5.1): enumerate ->
canonicalize/dedup -> request-level filters -> bound -> pallet-solve (no
exact phase, static set) -> exact phase for the top 10 -> rank.

Composes P1 (wire models), P2 (`board.py` geometry), P3 (`arrange.py`
arrangements/canonical keys) and P4 (`metrics.py` ranking) with the frozen
slice-1 solver (`palletopt_solver`), per the Wave A controller ruling:
P2-P4 take primitive tuples, so the P1 <-> primitive conversion lives here
(`_case_params`, `_allow_tuple`, `_product_axis_value`).

Pure: no I/O, no globals, no randomness. `design_cases` never creates a
process pool itself -- the caller (the API) injects an executor.
"""

from __future__ import annotations

import itertools
import time
from collections.abc import Sequence
from concurrent.futures import Executor
from concurrent.futures.process import BrokenProcessPool
from dataclasses import dataclass

from palletopt_solver import (
    Case,
    Inputs,
    SolveResult,
    Upright,
    check_problem_size,
    container_dims,
    solve,
    upright_footprint,
)
from palletopt_solver.casedesign import limits as climits
from palletopt_solver.casedesign import metrics
from palletopt_solver.casedesign.arrange import (
    Orientation,
    allowed_case_uprights,
    canonical_key,
    fix_axes,
    fixed_counts,
    inside_for,
    ordered_factorizations,
    product_orientations,
)
from palletopt_solver.casedesign.board import CaseParams, DerivedCase, derive_case, inside_from_outside_um
from palletopt_solver.casedesign.catalog import resolve_allowances
from palletopt_solver.casedesign.models import (
    Allowances,
    Arrangement,
    Candidate,
    CandidateSource,
    CaseDesignInputs,
    CaseDesignMeta,
    CaseDesignResult,
    CaseSpec,
    Dims3,
    Excluded,
    LibraryCase,
    PalletSummary,
    _BlankMm,
)
from palletopt_solver.units import kg, mm, q, q_floor, qw, qw_floor
from palletopt_solver.version import SOLVER_VERSION

# Area m^2 = area um^2 / (1000 um/mm * 1000 mm/m)^2.
_UM2_PER_M2 = 1_000_000_000_000

# §5.1 step 7: an executor is only worth the IPC overhead above this many jobs.
_POOL_MIN_JOBS = 8

_STYLE_FOR_BOARD: dict[str, str] = {"rsc": "RSC", "fol": "FOL", "wrap": "Wrap"}


# --- P1 <-> primitive conversion (controller ruling: "one private helper") -


def _allow_tuple(allow: Allowances) -> tuple[float, float, float]:
    return (allow.length_t, allow.width_t, allow.height_t)


def _product_axis_value(product) -> dict[str, int]:
    return {"L": q(product.length_mm), "W": q(product.width_mm), "H": q(product.height_mm)}


def _case_params(
    case_like: CaseSpec | LibraryCase, allow: tuple[float, float, float], nx: int, ny: int
) -> CaseParams:
    """Build P2's `CaseParams` from a `CaseSpec` or resolved `LibraryCase`."""
    return CaseParams(
        style=_STYLE_FOR_BOARD[case_like.style],
        caliper_um=q(case_like.board.caliper_mm),
        grammage_gsm=case_like.board.grammage_gsm,
        allow=allow,
        joint_um=q(case_like.blank.joint_mm),
        gap_um=q(case_like.blank.flap_gap_mm),
        rounding_um=q(case_like.rounding_mm),
        dividers_on=case_like.dividers.enabled,
        divider_um=q(case_like.dividers.thickness_mm),
        divider_gsm=case_like.dividers.grammage_gsm,
        nx=nx,
        ny=ny,
    )


# --- §5.1 step 2: enumeration -------------------------------------------


@dataclass(frozen=True)
class _RawCandidate:
    source: CandidateSource
    library_case_id: str | None
    enum_key: tuple[int, ...]
    nxyz: tuple[int, int, int]
    orientation: Orientation
    inside_um: tuple[int, int, int]
    p_um: tuple[int, int, int]
    case_like: CaseSpec | LibraryCase
    allow: tuple[float, float, float]


def _enumerate_search(inputs: CaseDesignInputs) -> list[_RawCandidate]:
    sizing = inputs.sizing
    product = inputs.product
    p_dims_um = (q(product.length_mm), q(product.width_mm), q(product.height_mm))
    orientations = product_orientations(p_dims_um, product.allowed_upright)
    axis_value = _product_axis_value(product)
    clearance_um = (
        q(inputs.clearance.length_mm),
        q(inputs.clearance.width_mm),
        q(inputs.clearance.height_mm),
    )
    case_spec = inputs.case
    allow = _allow_tuple(resolve_allowances(case_spec))
    divider_um = q(case_spec.dividers.thickness_mm) if case_spec.dividers.enabled else 0

    out: list[_RawCandidate] = []
    for count in sorted(set(sizing.counts)):
        for nxyz in ordered_factorizations(count):
            for orient_idx, orientation in enumerate(orientations):
                p_um = tuple(axis_value[a] for a in orientation)
                inside = inside_for(nxyz, p_um, clearance_um, divider_um)
                fixed_nxyz, fixed_orientation, fixed_inside = fix_axes(nxyz, orientation, inside)
                out.append(
                    _RawCandidate(
                        source="search",
                        library_case_id=None,
                        enum_key=(count, *nxyz, orient_idx),
                        nxyz=fixed_nxyz,
                        orientation=fixed_orientation,
                        inside_um=fixed_inside,
                        p_um=p_um,
                        case_like=case_spec,
                        allow=allow,
                    )
                )
    return out


def _enumerate_box(
    product,
    clearance_um: tuple[int, int, int],
    inside_um: tuple[int, int, int],
    divider_um: int,
    case_like: CaseSpec | LibraryCase,
    allow: tuple[float, float, float],
    source: CandidateSource,
    library_case_id: str | None,
    box_index: int,
) -> list[_RawCandidate]:
    """One fixed-size box (the Fixed sizing box, or one library case):
    every allowed product orientation, keeping the ones reaching the
    maximum packed unit count (spec §5.1 step 2)."""
    p_dims_um = (q(product.length_mm), q(product.width_mm), q(product.height_mm))
    orientations = product_orientations(p_dims_um, product.allowed_upright)
    axis_value = _product_axis_value(product)

    scored = []
    for orient_idx, orientation in enumerate(orientations):
        p_um = tuple(axis_value[a] for a in orientation)
        nxyz = fixed_counts(inside_um, p_um, clearance_um, divider_um)
        units = nxyz[0] * nxyz[1] * nxyz[2]
        scored.append((orient_idx, orientation, nxyz, units, p_um))

    max_units = max((item[3] for item in scored), default=0)
    if max_units < 1:
        return []

    out: list[_RawCandidate] = []
    for orient_idx, orientation, nxyz, units, p_um in scored:
        if units != max_units:
            continue
        arranged_inside = inside_for(nxyz, p_um, clearance_um, divider_um)
        fixed_nxyz, fixed_orientation, fixed_inside = fix_axes(nxyz, orientation, arranged_inside)
        out.append(
            _RawCandidate(
                source=source,
                library_case_id=library_case_id,
                enum_key=(box_index, units, *nxyz, orient_idx),
                nxyz=fixed_nxyz,
                orientation=fixed_orientation,
                inside_um=fixed_inside,
                p_um=p_um,
                case_like=case_like,
                allow=allow,
            )
        )
    return out


def _enumerate_fixed(inputs: CaseDesignInputs) -> list[_RawCandidate]:
    sizing = inputs.sizing
    case_spec = inputs.case
    allow = _allow_tuple(resolve_allowances(case_spec))
    caliper_um = q(case_spec.board.caliper_mm)
    clearance_um = (
        q(inputs.clearance.length_mm),
        q(inputs.clearance.width_mm),
        q(inputs.clearance.height_mm),
    )
    divider_um = q(case_spec.dividers.thickness_mm) if case_spec.dividers.enabled else 0

    if sizing.basis == "outside":
        outside = (q(sizing.dims_mm.length), q(sizing.dims_mm.width), q(sizing.dims_mm.height))
        inside = inside_from_outside_um(outside, allow, caliper_um)
        if any(axis <= 0 for axis in inside):
            return []
    else:
        inside = (q(sizing.dims_mm.length), q(sizing.dims_mm.width), q(sizing.dims_mm.height))

    return _enumerate_box(
        inputs.product, clearance_um, inside, divider_um, case_spec, allow, "fixed", None, 0
    )


def _enumerate_library(inputs: CaseDesignInputs) -> list[_RawCandidate]:
    clearance_um = (
        q(inputs.clearance.length_mm),
        q(inputs.clearance.width_mm),
        q(inputs.clearance.height_mm),
    )
    out: list[_RawCandidate] = []
    for box_index, lib_case in enumerate(inputs.library_cases):
        allow = _allow_tuple(resolve_allowances(lib_case))
        caliper_um = q(lib_case.board.caliper_mm)
        divider_um = q(lib_case.dividers.thickness_mm) if lib_case.dividers.enabled else 0

        if lib_case.basis == "outside":
            outside = (q(lib_case.dims_mm.length), q(lib_case.dims_mm.width), q(lib_case.dims_mm.height))
            inside = inside_from_outside_um(outside, allow, caliper_um)
            if any(axis <= 0 for axis in inside):
                continue
        else:
            inside = (q(lib_case.dims_mm.length), q(lib_case.dims_mm.width), q(lib_case.dims_mm.height))

        out.extend(
            _enumerate_box(
                inputs.product,
                clearance_um,
                inside,
                divider_um,
                lib_case,
                allow,
                "library",
                lib_case.id,
                box_index,
            )
        )
    return out


def _enumerate(inputs: CaseDesignInputs) -> list[_RawCandidate]:
    kind = inputs.sizing.kind
    if kind == "search":
        return _enumerate_search(inputs)
    if kind == "fixed":
        return _enumerate_fixed(inputs)
    return _enumerate_library(inputs)


# --- §5.1 step 3-4: derive + canonicalize/dedup -------------------------


@dataclass
class _Candidate:
    source: CandidateSource
    library_case_id: str | None
    arrangement: Arrangement
    units_per_case: int
    inside_mm: Dims3
    outside_mm: Dims3
    blank_mm: _BlankMm
    board_area_m2: float
    board_weight_kg: float
    gross_weight_kg: float
    case_fill: float
    board_area_per_unit_m2: float
    board_weight_per_unit_g: float
    style: str
    uprights: tuple[Upright, ...]
    gross_mg: int
    derived_case: DerivedCase
    upper_bound_units: int = 0
    pallet_case: Case | None = None
    pallet_inputs: Inputs | None = None
    pallet_summary: PalletSummary | None = None
    units_per_pallet: int = 0


def _derive_one(inputs: CaseDesignInputs, raw: _RawCandidate) -> tuple[str, _Candidate]:
    units = raw.nxyz[0] * raw.nxyz[1] * raw.nxyz[2]
    nx, ny, _nz = raw.nxyz
    params = _case_params(raw.case_like, raw.allow, nx, ny)
    unit_mg = qw(inputs.product.weight_kg)
    derived = derive_case(raw.inside_um, units, unit_mg, params)
    uprights = allowed_case_uprights(
        raw.orientation, inputs.product.allowed_upright, inputs.case.allowed_upright
    )
    key = canonical_key(
        raw.case_like.style,
        raw.case_like.board.key,
        params.caliper_um,
        raw.allow,
        params.dividers_on,
        params.divider_um,
        derived.outside,
        units,
        uprights,
    )
    candidate = _Candidate(
        source=raw.source,
        library_case_id=raw.library_case_id,
        arrangement=Arrangement(
            nx=raw.nxyz[0], ny=raw.nxyz[1], nz=raw.nxyz[2], product_axes=list(raw.orientation)
        ),
        units_per_case=units,
        inside_mm=Dims3(
            length=mm(derived.inside[0]), width=mm(derived.inside[1]), height=mm(derived.inside[2])
        ),
        outside_mm=Dims3(
            length=mm(derived.outside[0]), width=mm(derived.outside[1]), height=mm(derived.outside[2])
        ),
        blank_mm=_BlankMm(length=mm(derived.blank[0]), height=mm(derived.blank[1])),
        board_area_m2=round(derived.board_area_um2 / _UM2_PER_M2, 6),
        board_weight_kg=round(kg(derived.board_mg), 6),
        gross_weight_kg=round(kg(derived.gross_mg), 6),
        case_fill=metrics.case_fill(units, raw.p_um, derived.inside),
        board_area_per_unit_m2=metrics.per_unit_area_m2(derived.board_area_um2, units),
        board_weight_per_unit_g=metrics.per_unit_weight_g(derived.board_mg, units),
        style=raw.case_like.style,
        uprights=uprights,
        gross_mg=derived.gross_mg,
        derived_case=derived,
    )
    return key, candidate


def _derive_all(inputs: CaseDesignInputs, raw_list: list[_RawCandidate]) -> list[tuple[str, _Candidate]]:
    """§5.1 step 4: canonicalize and dedup. The first arrangement in
    deterministic enumeration order (count asc, nx asc, ny asc, nz asc,
    orientation index asc) is kept per canonical key."""
    ordered = sorted(enumerate(raw_list), key=lambda item: (item[1].enum_key, item[0]))
    kept: dict[str, _Candidate] = {}
    order: list[str] = []
    for _, raw in ordered:
        key, candidate = _derive_one(inputs, raw)
        if key not in kept:
            kept[key] = candidate
            order.append(key)
    return [(key, kept[key]) for key in order]


# --- §5.1 step 5: request-level filters ---------------------------------


def _filter_reason(cand: _Candidate, limits_) -> str | None:
    if not cand.uprights:
        return "NO_ALLOWED_CASE_UPRIGHT"
    max_inside = limits_.max_inside_mm
    if max_inside.length is not None and cand.inside_mm.length > max_inside.length:
        return "OVER_MAX_INSIDE"
    if max_inside.width is not None and cand.inside_mm.width > max_inside.width:
        return "OVER_MAX_INSIDE"
    if max_inside.height is not None and cand.inside_mm.height > max_inside.height:
        return "OVER_MAX_INSIDE"
    if limits_.max_aspect_ratio is not None:
        ratio = cand.outside_mm.length / cand.outside_mm.width
        if ratio > limits_.max_aspect_ratio:
            return "OVER_ASPECT_RATIO"
    if limits_.max_case_gross_kg is not None and cand.gross_weight_kg > limits_.max_case_gross_kg:
        return "OVER_MAX_GROSS"
    return None


def _apply_filters(
    inputs: CaseDesignInputs, kept: list[tuple[str, _Candidate]]
) -> tuple[list[tuple[str, _Candidate]], dict[str, int]]:
    survivors: list[tuple[str, _Candidate]] = []
    filtered_counts: dict[str, int] = {}
    for key, cand in kept:
        reason = _filter_reason(cand, inputs.limits)
        if reason is not None:
            filtered_counts[reason] = filtered_counts.get(reason, 0) + 1
            continue
        survivors.append((key, cand))
    return survivors, filtered_counts


# --- §5.1 step 6: bound (area bound, O(1), never raster.upper_bound) ----


def _add_bounds(inputs: CaseDesignInputs, survivors: list[tuple[str, _Candidate]]) -> None:
    Lc, Wc = container_dims(
        inputs.pallet.length_mm,
        inputs.pallet.width_mm,
        inputs.constraints.max_overhang_mm.length,
        inputs.constraints.max_overhang_mm.width,
    )
    avail_h = q_floor(inputs.constraints.max_load_height_mm) - q(inputs.pallet.height_mm)
    avail_mg = qw_floor(inputs.constraints.max_gross_weight_kg) - qw(inputs.pallet.weight_kg)
    max_layers = inputs.constraints.max_layers

    for _, cand in survivors:
        outside = cand.derived_case.outside
        best = 0
        for u in cand.uprights:
            p, qd, h = upright_footprint(mm(outside[0]), mm(outside[1]), mm(outside[2]), u)
            if p <= 0 or qd <= 0 or h <= 0:
                continue
            per_layer = (Lc * Wc) // (p * qd)
            layer_by_height = avail_h // h
            layer_by_weight = avail_mg // cand.gross_mg if cand.gross_mg > 0 else 0
            layers = min(layer_by_height, layer_by_weight)
            if max_layers is not None:
                layers = min(layers, max_layers)
            layers = max(layers, 0)
            best = max(best, per_layer * layers)
        cand.upper_bound_units = cand.units_per_case * best


# --- §4.4 lazy per-candidate pallet limits -------------------------------


def pallet_case_violation(
    derived: DerivedCase, uprights: Sequence[Upright], inputs: CaseDesignInputs
) -> str | None:
    """§4.4 lazy checks on a candidate about to be pallet-solved, without
    constructing a validated slice-1 `Inputs`: the derived case's slice-1
    `Case` field bounds, then `check_problem_size`. Returns
    `"PALLET_PROBLEM_TOO_LARGE"` or `None`."""
    outside_mm = tuple(mm(v) for v in derived.outside)
    gross_kg = kg(derived.gross_mg)
    if any(not (1 <= dim <= 20000) for dim in outside_mm):
        return "PALLET_PROBLEM_TOO_LARGE"
    if not (0 < gross_kg <= 10000):
        return "PALLET_PROBLEM_TOO_LARGE"

    case = Case.model_construct(
        id=None,
        length_mm=outside_mm[0],
        width_mm=outside_mm[1],
        height_mm=outside_mm[2],
        weight_kg=gross_kg,
        allowed_upright=list(uprights),
    )
    probe = Inputs.model_construct(
        schema_version=1,
        mode="single_sku_case",
        case=case,
        pallet=inputs.pallet,
        constraints=inputs.constraints,
    )
    if check_problem_size(probe):
        return "PALLET_PROBLEM_TOO_LARGE"
    return None


def _build_pallet_stage(inputs: CaseDesignInputs, cand: _Candidate) -> None:
    outside = cand.derived_case.outside
    case = Case(
        id=None,
        length_mm=mm(outside[0]),
        width_mm=mm(outside[1]),
        height_mm=mm(outside[2]),
        weight_kg=kg(cand.derived_case.gross_mg),
        allowed_upright=list(cand.uprights),
    )
    cand.pallet_case = case
    cand.pallet_inputs = Inputs(
        schema_version=1,
        mode="single_sku_case",
        case=case,
        pallet=inputs.pallet,
        constraints=inputs.constraints,
    )


def _select_solve_set(
    inputs: CaseDesignInputs, survivors: list[tuple[str, _Candidate]]
) -> tuple[list[tuple[str, _Candidate]], list[tuple[str, _Candidate, str]], list[tuple[str, _Candidate]]]:
    """§5.1 step 7: the static solve set. Sort by bound desc, key asc;
    walk applying the lazy per-candidate limits until `MAX_PALLET_SOLVES`
    candidates have passed."""
    ordered = sorted(survivors, key=lambda kv: (-kv[1].upper_bound_units, kv[0]))
    solve_set: list[tuple[str, _Candidate]] = []
    excluded: list[tuple[str, _Candidate, str]] = []
    i = 0
    n = len(ordered)
    while i < n and len(solve_set) < climits.MAX_PALLET_SOLVES:
        key, cand = ordered[i]
        reason = pallet_case_violation(cand.derived_case, cand.uprights, inputs)
        if reason is None:
            _build_pallet_stage(inputs, cand)
            solve_set.append((key, cand))
        else:
            excluded.append((key, cand, reason))
        i += 1
    not_solved = ordered[i:]
    return solve_set, excluded, not_solved


# --- pallet solve: picklable worker entry point + pool/serial dispatch --


def solve_job(inputs_json: str, exact: bool) -> str:
    """Top-level picklable worker entry point (P9 also uses this): parse,
    solve, re-serialize. Serial and pooled runs both go through this
    function, so their output bytes are identical."""
    request = Inputs.model_validate_json(inputs_json)
    result = solve(request, exact_phase=exact)
    return result.model_dump_json()


def _solve_all(
    jobs: list[tuple[str, Inputs]], *, exact: bool, executor: Executor | None
) -> tuple[dict[str, SolveResult], bool]:
    if not jobs:
        return {}, False
    keys = [key for key, _ in jobs]
    payloads = [request.model_dump_json() for _, request in jobs]

    pool_degraded = False
    if executor is not None and not exact and len(jobs) > _POOL_MIN_JOBS:
        try:
            raw_results = list(executor.map(solve_job, payloads, itertools.repeat(exact)))
        except BrokenProcessPool:
            pool_degraded = True
            raw_results = [solve_job(payload, exact) for payload in payloads]
    else:
        raw_results = [solve_job(payload, exact) for payload in payloads]

    results = {key: SolveResult.model_validate_json(raw) for key, raw in zip(keys, raw_results, strict=True)}
    return results, pool_degraded


def _apply_solve_result(cand: _Candidate, result: SolveResult) -> None:
    if not result.solutions:
        cand.pallet_summary = None
        cand.units_per_pallet = 0
        return
    sol = result.solutions[0]
    cand.pallet_summary = PalletSummary(
        solution_key=sol.solution_key,
        family=sol.family,
        cases_per_layer=sol.cases_per_layer,
        layers=sol.layers,
        cases_per_pallet=sol.cases_per_pallet,
        upright=sol.upright,
        proven_optimal=sol.proven_optimal,
        cube_efficiency=sol.cube_efficiency,
        load_height_mm=sol.load_height_mm,
        gross_weight_kg=sol.gross_weight_kg,
        limiting_factor=sol.limiting_factor,
    )
    cand.units_per_pallet = cand.units_per_case * sol.cases_per_pallet


# --- §5.1 step 8: exact phase for the top 10 ----------------------------


def _run_exact_phase(working: dict[str, _Candidate]) -> None:
    exact_done: set[str] = set()
    rounds = 0
    while rounds < climits.EXACT_ROUNDS:
        ranked = sorted(
            working.keys(),
            key=lambda k: metrics.sort_key(
                working[k].units_per_pallet, working[k].case_fill, working[k].board_area_per_unit_m2, k
            ),
        )
        top_k = ranked[: climits.EXACT_TOP_K]
        need = [k for k in top_k if k not in exact_done]
        if not need:
            break
        jobs = [(k, working[k].pallet_inputs) for k in need]
        results, _ = _solve_all(jobs, exact=True, executor=None)
        for k in need:
            exact_done.add(k)
            _apply_solve_result(working[k], results[k])
        rounds += 1


# --- §5.1 step 1 & 10: entry point, assembly ----------------------------


def _empty_result(timings: dict[str, float]) -> CaseDesignResult:
    return CaseDesignResult(
        schema_version=2,
        solver_version=SOLVER_VERSION,
        candidates=[],
        excluded=[],
        meta=CaseDesignMeta(
            search_complete=True,
            raw_candidates=0,
            distinct_candidates=0,
            duplicates=0,
            solved=0,
            excluded_total=0,
            not_solved=0,
            best_unsolved_bound=None,
            pool_degraded=False,
            filtered={},
            reason="PRODUCT_DOES_NOT_FIT",
            timings_ms=timings,
        ),
    )


def design_cases(inputs: CaseDesignInputs, *, executor: Executor | None = None) -> CaseDesignResult:
    """Spec §5.1: enumerate -> canonicalize/dedup -> filter -> bound ->
    pallet-solve (static set) -> exact phase -> rank. `inputs` is already
    pydantic-validated (step 1); `limits.py`'s §4.4 request-size cap runs
    inside `CaseDesignInputs`' own validator."""
    t_total0 = time.perf_counter()
    timings: dict[str, float] = {}

    t0 = time.perf_counter()
    raw_list = _enumerate(inputs)
    timings["enumerate"] = round((time.perf_counter() - t0) * 1000, 1)

    if not raw_list:
        timings["bound"] = 0.0
        timings["solve"] = 0.0
        timings["exact"] = 0.0
        timings["total"] = round((time.perf_counter() - t_total0) * 1000, 1)
        return _empty_result(timings)

    kept = _derive_all(inputs, raw_list)
    raw_count = len(raw_list)
    distinct_count = len(kept)
    duplicates = raw_count - distinct_count

    survivors, filtered_counts = _apply_filters(inputs, kept)

    t0 = time.perf_counter()
    _add_bounds(inputs, survivors)
    timings["bound"] = round((time.perf_counter() - t0) * 1000, 1)

    solve_set, excluded_entries, not_solved_list = _select_solve_set(inputs, survivors)

    t0 = time.perf_counter()
    jobs = [(key, cand.pallet_inputs) for key, cand in solve_set]
    results, pool_degraded = _solve_all(jobs, exact=False, executor=executor)
    for key, cand in solve_set:
        _apply_solve_result(cand, results[key])
    timings["solve"] = round((time.perf_counter() - t0) * 1000, 1)

    # A pallet-solved candidate whose solve returns zero solutions (e.g. a
    # case too large to fit the pallet footprint at all -- §4.4's lazy
    # checks don't screen for that) goes to `excluded` with reason
    # `NO_PALLET_FIT` (spec §11a): never in `candidates`, never counted as
    # `solved`.
    no_pallet_fit_entries = [
        (key, cand, "NO_PALLET_FIT") for key, cand in solve_set if cand.pallet_summary is None
    ]
    excluded_entries = excluded_entries + no_pallet_fit_entries
    working = {key: cand for key, cand in solve_set if cand.pallet_summary is not None}

    t0 = time.perf_counter()
    _run_exact_phase(working)
    timings["exact"] = round((time.perf_counter() - t0) * 1000, 1)

    final_keys = sorted(
        working.keys(),
        key=lambda k: metrics.sort_key(
            working[k].units_per_pallet, working[k].case_fill, working[k].board_area_per_unit_m2, k
        ),
    )
    points = [
        (working[k].units_per_pallet, working[k].case_fill, working[k].board_area_per_unit_m2)
        for k in final_keys
    ]
    flags = metrics.pareto_flags(points)

    candidates_out: list[Candidate] = []
    for rank, (key, flag) in enumerate(zip(final_keys, flags, strict=True), start=1):
        cand = working[key]
        warn = metrics.warnings(
            cand.gross_mg, inputs.limits.warn_case_gross_kg, cand.style, cand.pallet_summary.proven_optimal
        )
        candidates_out.append(
            Candidate(
                candidate_key=key,
                rank=rank,
                source=cand.source,
                library_case_id=cand.library_case_id,
                arrangement=cand.arrangement,
                units_per_case=cand.units_per_case,
                inside_mm=cand.inside_mm,
                outside_mm=cand.outside_mm,
                blank_mm=cand.blank_mm,
                board_area_m2=cand.board_area_m2,
                board_weight_kg=cand.board_weight_kg,
                gross_weight_kg=cand.gross_weight_kg,
                case_fill=cand.case_fill,
                pallet_case=cand.pallet_case,
                pallet=cand.pallet_summary,
                units_per_pallet=cand.units_per_pallet,
                upper_bound_units=cand.upper_bound_units,
                board_area_per_unit_m2=cand.board_area_per_unit_m2,
                board_weight_per_unit_g=cand.board_weight_per_unit_g,
                best_tradeoff=flag,
                warnings=warn,
            )
        )

    not_solved_count = len(not_solved_list)
    best_unsolved_bound = not_solved_list[0][1].upper_bound_units if not_solved_list else None
    if not_solved_count == 0:
        search_complete = True
    elif candidates_out:
        search_complete = best_unsolved_bound < candidates_out[-1].units_per_pallet
    else:
        search_complete = False

    excluded_models = [
        Excluded(candidate_key=key, arrangement=cand.arrangement, outside_mm=cand.outside_mm, reason=reason)
        for key, cand, reason in excluded_entries[: climits.EXCLUDED_LIST_MAX]
    ]

    timings["total"] = round((time.perf_counter() - t_total0) * 1000, 1)

    meta = CaseDesignMeta(
        search_complete=search_complete,
        raw_candidates=raw_count,
        distinct_candidates=distinct_count,
        duplicates=duplicates,
        solved=len(working),
        excluded_total=len(excluded_entries),
        not_solved=not_solved_count,
        best_unsolved_bound=best_unsolved_bound,
        pool_degraded=pool_degraded,
        filtered=filtered_counts,
        reason=None,
        timings_ms=timings,
    )
    return CaseDesignResult(
        schema_version=2,
        solver_version=SOLVER_VERSION,
        candidates=candidates_out,
        excluded=excluded_models,
        meta=meta,
    )
