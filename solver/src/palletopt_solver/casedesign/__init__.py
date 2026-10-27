"""Case Designer (Phase 2 spec 2026-10-22). Pure library; see sweep.design_cases.

Spec §5 "Seam in casedesign" (Phase 3 task S0, behaviour-neutral): the
sweep stages are also re-exported here as primitives-only building blocks
for `innerdesign`'s joint sweep (`ProductLike`, `case_stage`,
`select_solve_set`, `solve_all`, `apply_solve_result`, `run_exact_phase`,
`rank`, `Candidate_`).
"""

from palletopt_solver.casedesign.sweep import (
    Candidate_,
    CaseStageOut,
    ProductLike,
    apply_solve_result,
    case_stage,
    design_cases,
    product_like,
    rank,
    run_exact_phase,
    select_solve_set,
    solve_all,
)

__all__ = [
    "Candidate_",
    "CaseStageOut",
    "ProductLike",
    "apply_solve_result",
    "case_stage",
    "design_cases",
    "product_like",
    "rank",
    "run_exact_phase",
    "select_solve_set",
    "solve_all",
]
