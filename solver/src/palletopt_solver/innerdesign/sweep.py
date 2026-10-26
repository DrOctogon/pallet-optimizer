"""`design_cases_v3`: the joint inner x case sweep (spec §5.1-§5.4; task
I5).

Composes I1 (`innerdesign.models`), I2 (`innerdesign.paperboard`) and I3
(`innerdesign.inner`) with the S0 stage API already exposed by
`casedesign.sweep` (`case_stage`, `select_solve_set`, `solve_all`,
`apply_solve_result`, `run_exact_phase`, `rank`) -- every stage is
reused unchanged, never reimplemented, so the joint sweep inherits
Phase 2's determinism, pool handling and exact-phase discipline for
free. With `inner is None` the request behaves exactly like v2
(`to_v3_result(design_cases(inputs.as_v2(), ...))`); with an inner, the
inner shapes are enumerated once (§5.1 step 2), each is swept through
one case-level `case_stage` call (treating the inner's outside dims and
gross weight as the "product", §5.1 step 3), and every shape's
survivors are merged into one static solve set before a single
pallet-solve/exact-phase/rank pass (§5.1 steps 4-6).

Pure: no I/O, no globals, no randomness. `design_cases_v3` never
creates its own executor -- the caller (the API) injects one.
"""

from __future__ import annotations

import time
from concurrent.futures import Executor
from dataclasses import dataclass

from palletopt_solver.casedesign import metrics
from palletopt_solver.casedesign.models import (
    CaseDesignResult,
    Dims3,
    Excluded,
    _BlankMm,
)
from palletopt_solver.casedesign.sweep import (
    Candidate_,
    apply_solve_result,
    case_stage,
    design_cases,
    rank,
    run_exact_phase,
    select_solve_set,
    solve_all,
)
from palletopt_solver.innerdesign.inner import InnerShape, as_product_like, enumerate_designed, fixed_inner
from palletopt_solver.innerdesign.models import (
    CandidateV3,
    CandidateWarningV3,
    CaseArrangement,
    CaseDesignInputsV3,
    CaseDesignMetaV3,
    CaseDesignResultV3,
    InnerArrangement,
    InnerRecord,
)
from palletopt_solver.innerdesign.paperboard import DERIVED_STYLES
from palletopt_solver.pipeline import LayerCache
from palletopt_solver.units import kg, mm, q
from palletopt_solver.version import SOLVER_VERSION

# Area m^2 = area um^2 / (1000 um/mm * 1000 mm/m)^2.
_UM2_PER_M2 = 1_000_000_000_000


# --- `inner is None`: delegate to v2, reshape the result ------------------


def to_v3_result(result: CaseDesignResult) -> CaseDesignResultV3:
    """Spec §5 Interfaces: with `inner` null, `inner` is null on every
    candidate, `inners_per_case = units_per_case`, the paperboard fields
    are 0, corrugated = the v2 board fields, `board_weight_per_unit_g`
    is unchanged, candidate keys and ranking are unchanged."""
    candidates = [
        CandidateV3(
            candidate_key=c.candidate_key,
            rank=c.rank,
            source=c.source,
            library_case_id=c.library_case_id,
            arrangement=c.arrangement,
            units_per_case=c.units_per_case,
            inside_mm=c.inside_mm,
            outside_mm=c.outside_mm,
            blank_mm=c.blank_mm,
            board_area_m2=c.board_area_m2,
            board_weight_kg=c.board_weight_kg,
            gross_weight_kg=c.gross_weight_kg,
            case_fill=c.case_fill,
            pallet_case=c.pallet_case,
            pallet=c.pallet,
            units_per_pallet=c.units_per_pallet,
            upper_bound_units=c.upper_bound_units,
            board_area_per_unit_m2=c.board_area_per_unit_m2,
            board_weight_per_unit_g=c.board_weight_per_unit_g,
            best_tradeoff=c.best_tradeoff,
            warnings=list(c.warnings),
            inner=None,
            inners_per_case=c.units_per_case,
            case_arrangement=CaseArrangement(
                nx=c.arrangement.nx,
                ny=c.arrangement.ny,
                nz=c.arrangement.nz,
                inner_axes=list(c.arrangement.product_axes),
            ),
            paperboard_area_per_unit_m2=0.0,
            paperboard_weight_per_unit_g=0.0,
            corrugated_area_per_unit_m2=c.board_area_per_unit_m2,
            corrugated_weight_per_unit_g=c.board_weight_per_unit_g,
        )
        for c in result.candidates
    ]
    meta = result.meta
    return CaseDesignResultV3(
        schema_version=3,
        solver_version=result.solver_version,
        candidates=candidates,
        excluded=list(result.excluded),
        meta=CaseDesignMetaV3(
            search_complete=meta.search_complete,
            raw_candidates=meta.raw_candidates,
            distinct_candidates=meta.distinct_candidates,
            duplicates=meta.duplicates,
            solved=meta.solved,
            excluded_total=meta.excluded_total,
            not_solved=meta.not_solved,
            best_unsolved_bound=meta.best_unsolved_bound,
            pool_degraded=meta.pool_degraded,
            filtered=dict(meta.filtered),
            reason=meta.reason,
            timings_ms=dict(meta.timings_ms),
            inner_shapes_raw=0,
            inner_shapes_distinct=0,
        ),
    )


# --- with an inner: §5.1 steps 2-9 -----------------------------------------


@dataclass(frozen=True)
class _JointExtra:
    """Per-candidate values the joint sweep adds on top of what
    `case_stage` already computed, keyed by composite candidate key:
    the inner shape it was packed through, product units per case
    (§5.3), and the per-product-unit paperboard/corrugated split (§5.3)."""

    shape: InnerShape
    units_per_case: int
    paperboard_area_per_unit_m2: float
    paperboard_weight_per_unit_g: float
    corrugated_area_per_unit_m2: float
    corrugated_weight_per_unit_g: float
    board_weight_per_unit_g: float


def _joint_extra(shape: InnerShape, cand: Candidate_) -> _JointExtra:
    units_per_case = shape.units * cand.units_per_case
    paperboard_area = metrics.per_unit_area_m2(shape.derived.area_um2, shape.units)
    paperboard_weight = metrics.per_unit_weight_g(shape.derived.board_mg, shape.units)
    corrugated_area = metrics.per_unit_area_m2(cand.derived_case.board_area_um2, units_per_case)
    corrugated_weight = metrics.per_unit_weight_g(cand.derived_case.board_mg, units_per_case)
    return _JointExtra(
        shape=shape,
        units_per_case=units_per_case,
        paperboard_area_per_unit_m2=paperboard_area,
        paperboard_weight_per_unit_g=paperboard_weight,
        corrugated_area_per_unit_m2=corrugated_area,
        corrugated_weight_per_unit_g=corrugated_weight,
        board_weight_per_unit_g=round(paperboard_weight + corrugated_weight, 6),
    )


def _empty_result_v3(
    timings: dict[str, float],
    *,
    reason: str,
    inner_shapes_raw: int = 0,
    inner_shapes_distinct: int = 0,
) -> CaseDesignResultV3:
    return CaseDesignResultV3(
        schema_version=3,
        solver_version=SOLVER_VERSION,
        candidates=[],
        excluded=[],
        meta=CaseDesignMetaV3(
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
            reason=reason,
            timings_ms=timings,
            inner_shapes_raw=inner_shapes_raw,
            inner_shapes_distinct=inner_shapes_distinct,
        ),
    )


def _inner_shapes(inputs: CaseDesignInputsV3) -> tuple[list[InnerShape], int, int, dict[str, int]]:
    """§5.1 step 2: the Fixed or Designed inner shapes for this request.
    Returns `(shapes, inner_shapes_raw, inner_shapes_distinct, dropped)`."""
    inner = inputs.inner
    assert inner is not None
    if inner.sizing.kind == "fixed":
        shape = fixed_inner(inputs)
        if shape is None:
            return [], 0, 0, {}
        return [shape], 1, 1, {}
    raw, shapes, dropped = enumerate_designed(inputs)
    return shapes, raw, len(shapes), dropped


def _inner_record(shape: InnerShape, inner_spec) -> InnerRecord:
    derived = shape.derived
    return InnerRecord(
        inner_key=shape.key,
        source=shape.source,
        arrangement=InnerArrangement(
            nx=shape.grid[0],
            ny=shape.grid[1],
            nz=shape.grid[2],
            product_axes=list(shape.product_axes),
            units=shape.units,
        ),
        inside_mm=Dims3(
            length=mm(derived.inside[0]), width=mm(derived.inside[1]), height=mm(derived.inside[2])
        ),
        outside_mm=Dims3(
            length=mm(derived.outside[0]), width=mm(derived.outside[1]), height=mm(derived.outside[2])
        ),
        blank_mm=_BlankMm(length=mm(derived.blank[0]), height=mm(derived.blank[1])),
        board_area_m2=round(derived.area_um2 / _UM2_PER_M2, 6),
        board_weight_kg=round(kg(derived.board_mg), 6),
        gross_weight_kg=round(kg(derived.gross_mg), 6),
        inner_fill=shape.inner_fill,
        style=inner_spec.style,
        board_key=inner_spec.board.key,
    )


def _candidate_warnings(cand: Candidate_, inputs: CaseDesignInputsV3) -> list[CandidateWarningV3]:
    base = metrics.warnings(
        cand.gross_mg, inputs.limits.warn_case_gross_kg, cand.style, cand.pallet_summary.proven_optimal
    )
    warn: list[CandidateWarningV3] = list(base)  # type: ignore[arg-type]
    inner = inputs.inner
    assert inner is not None
    if inner.style in DERIVED_STYLES:
        warn.append("DERIVED_INNER_BLANK")
    if inner.board.derived:
        warn.append("DERIVED_PAPERBOARD")
    return warn


def _design_cases_v3_with_inner(
    inputs: CaseDesignInputsV3, *, executor: Executor | None
) -> CaseDesignResultV3:
    t_total0 = time.perf_counter()
    timings: dict[str, float] = {}

    t0 = time.perf_counter()
    shapes, inner_raw, inner_distinct, inner_dropped = _inner_shapes(inputs)
    timings["inner_enumerate"] = round((time.perf_counter() - t0) * 1000, 1)

    if not shapes:
        timings["total"] = round((time.perf_counter() - t_total0) * 1000, 1)
        return _empty_result_v3(
            timings,
            reason="INNER_DOES_NOT_FIT",
            inner_shapes_raw=inner_raw,
            inner_shapes_distinct=inner_distinct,
        )

    clearance_um = (
        q(inputs.clearance.length_mm),
        q(inputs.clearance.width_mm),
        q(inputs.clearance.height_mm),
    )

    t0 = time.perf_counter()
    case_raw_total = 0
    case_distinct_total = 0
    filtered_total: dict[str, int] = dict(inner_dropped)
    merged: list[tuple[str, Candidate_]] = []
    shape_by_key: dict[str, InnerShape] = {}

    for shape in shapes:
        product = as_product_like(shape)
        stage = case_stage(
            product,
            clearance_um,
            inputs.case,
            inputs.sizing,
            inputs.limits,
            inputs.library_cases,
            inputs.pallet,
            inputs.constraints,
        )
        case_raw_total += stage.raw
        case_distinct_total += stage.distinct
        for reason, count in stage.filtered.items():
            filtered_total[reason] = filtered_total.get(reason, 0) + count
        for case_key, cand in stage.survivors:
            # §5.1 step 4: bound in product units = units_per_inner x
            # (Phase 2 bound in inners, already on `cand` from `case_stage`).
            cand.upper_bound_units = shape.units * cand.upper_bound_units
            composite_key = f"{shape.key}#{case_key}"
            merged.append((composite_key, cand))
            shape_by_key[composite_key] = shape
    timings["enumerate"] = round((time.perf_counter() - t0) * 1000, 1)

    duplicates = case_raw_total - case_distinct_total

    if not merged:
        timings["solve"] = 0.0
        timings["exact"] = 0.0
        timings["total"] = round((time.perf_counter() - t_total0) * 1000, 1)
        return _empty_result_v3(
            timings,
            reason="PRODUCT_DOES_NOT_FIT",
            inner_shapes_raw=inner_raw,
            inner_shapes_distinct=inner_distinct,
        )

    # §5.1 step 5: one merged static solve set across every inner shape.
    solve_set, excluded_entries, not_solved_list = select_solve_set(merged, inputs.pallet, inputs.constraints)

    t0 = time.perf_counter()
    jobs = [(key, cand.pallet_inputs) for key, cand in solve_set]
    layer_caches: dict[str, LayerCache] = {}
    results, pool_degraded = solve_all(jobs, exact=False, executor=executor, layer_caches=layer_caches)
    for key, cand in solve_set:
        apply_solve_result(cand, results[key])
    timings["solve"] = round((time.perf_counter() - t0) * 1000, 1)

    no_pallet_fit_entries = [
        (key, cand, "NO_PALLET_FIT") for key, cand in solve_set if cand.pallet_summary is None
    ]
    excluded_entries = excluded_entries + no_pallet_fit_entries
    working = {key: cand for key, cand in solve_set if cand.pallet_summary is not None}

    t0 = time.perf_counter()
    run_exact_phase(working, executor=executor, layer_caches=layer_caches)
    timings["exact"] = round((time.perf_counter() - t0) * 1000, 1)

    # §5.3: `units_per_pallet` must be PRODUCT units per pallet
    # (units_per_inner x inners_per_case x cases_per_pallet), but
    # `apply_solve_result` (called above, and again inside
    # `run_exact_phase` for the top 10) sets `cand.units_per_pallet =
    # cand.units_per_case * cases_per_pallet` -- inners per pallet,
    # since `cand.units_per_case` means inners per case at this stage
    # (§5.1 step 3). Scale once, strictly after every `apply_solve_result`
    # call for this sweep has run, so a later exact-phase round never
    # re-overwrites it with the unscaled value.
    for key, cand in working.items():
        cand.units_per_pallet = shape_by_key[key].units * cand.units_per_pallet

    extra_by_key = {key: _joint_extra(shape_by_key[key], cand) for key, cand in working.items()}
    weight_by_id = {id(cand): extra_by_key[key].board_weight_per_unit_g for key, cand in working.items()}
    ranked = rank(working, lambda c: weight_by_id[id(c)])

    candidates_out: list[CandidateV3] = []
    for position, (key, flag) in enumerate(ranked, start=1):
        cand = working[key]
        extra = extra_by_key[key]
        shape = extra.shape
        warn = _candidate_warnings(cand, inputs)
        inner_record = _inner_record(shape, inputs.inner)
        case_arrangement = CaseArrangement(
            nx=cand.arrangement.nx,
            ny=cand.arrangement.ny,
            nz=cand.arrangement.nz,
            inner_axes=list(cand.arrangement.product_axes),
        )
        candidates_out.append(
            CandidateV3(
                candidate_key=key,
                rank=position,
                source=cand.source,
                library_case_id=cand.library_case_id,
                arrangement=cand.arrangement,
                units_per_case=extra.units_per_case,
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
                # §5.3: both area fields use the product-unit denominator,
                # just like the corresponding weight fields. The case-stage
                # value is per inner at this seam, so sum the per-product
                # paperboard and corrugated areas from _joint_extra.
                board_area_per_unit_m2=round(
                    extra.paperboard_area_per_unit_m2 + extra.corrugated_area_per_unit_m2, 6
                ),
                board_weight_per_unit_g=extra.board_weight_per_unit_g,
                best_tradeoff=flag,
                warnings=warn,
                inner=inner_record,
                inners_per_case=cand.units_per_case,
                case_arrangement=case_arrangement,
                paperboard_area_per_unit_m2=extra.paperboard_area_per_unit_m2,
                paperboard_weight_per_unit_g=extra.paperboard_weight_per_unit_g,
                corrugated_area_per_unit_m2=extra.corrugated_area_per_unit_m2,
                corrugated_weight_per_unit_g=extra.corrugated_weight_per_unit_g,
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
        for key, cand, reason in excluded_entries[:50]
    ]

    timings["total"] = round((time.perf_counter() - t_total0) * 1000, 1)

    meta = CaseDesignMetaV3(
        search_complete=search_complete,
        raw_candidates=case_raw_total,
        distinct_candidates=case_distinct_total,
        duplicates=duplicates,
        solved=len(working),
        excluded_total=len(excluded_entries),
        not_solved=not_solved_count,
        best_unsolved_bound=best_unsolved_bound,
        pool_degraded=pool_degraded,
        filtered=filtered_total,
        reason=None,
        timings_ms=timings,
        inner_shapes_raw=inner_raw,
        inner_shapes_distinct=inner_distinct,
    )
    return CaseDesignResultV3(
        schema_version=3,
        solver_version=SOLVER_VERSION,
        candidates=candidates_out,
        excluded=excluded_models,
        meta=meta,
    )


def design_cases_v3(inputs: CaseDesignInputsV3, *, executor: Executor | None = None) -> CaseDesignResultV3:
    """Spec §5.1: `inner is None` delegates to v2 (`to_v3_result`);
    otherwise the joint inner x case sweep (steps 2-9) through the S0
    stage API, never re-implementing `case_stage`, `select_solve_set`,
    `solve_all`, `run_exact_phase` or `rank`."""
    if inputs.inner is None:
        return to_v3_result(design_cases(inputs.as_v2(), executor=executor))
    return _design_cases_v3_with_inner(inputs, executor=executor)
