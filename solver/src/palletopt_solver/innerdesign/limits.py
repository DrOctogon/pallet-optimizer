"""Request-size checks and constants for inner cartons (spec §4.6; task
I1). `joint_raw` is pure, closed-form (no enumeration) -- the same
O(1)-before-enumeration discipline as
`casedesign.limits.raw_candidate_count`, reusing its
`ordered_factorizations_count` combinatorics (never reimplemented).
"""

from typing import TYPE_CHECKING

from palletopt_solver.casedesign.limits import ordered_factorizations_count

if TYPE_CHECKING:
    from palletopt_solver.innerdesign.models import CaseDesignInputsV3

# §4.6 constants (provisional, like Phase 2's).
MAX_JOINT_RAW = 30_000
MAX_UNITS_PER_INNER = 200
MAX_UNITS_LIST = 30


def joint_raw(inputs: "CaseDesignInputsV3") -> int:
    """§4.6 closed-form joint cap for a Designed inner with case Search
    sizing:

        joint_raw = (sum_u F(u) * O_p) * (sum_c F(c) * O_i)

    where `F` is `ordered_factorizations_count`, `u` ranges over
    `inner.sizing.units_per_inner`, `c` ranges over `sizing.counts` (the
    case-level Search sizing), `O_p = 2 * |product.allowed_upright|` and
    `O_i = 2 * |inner.allowed_upright|`.

    Callers (`CaseDesignInputsV3`'s cross-field validator) only reach this
    once a Designed inner paired with case Search sizing is already
    confirmed (spec §4.6 rule 2), so `inputs.inner` is present with
    Designed sizing and `inputs.sizing` is Search.
    """
    inner = inputs.inner
    assert inner is not None and inner.sizing.kind == "designed"
    assert inputs.sizing.kind == "search"
    product_orientations = 2 * len(inputs.product.allowed_upright)
    inner_orientations = 2 * len(inner.allowed_upright)
    units_side = (
        sum(ordered_factorizations_count(u) for u in inner.sizing.units_per_inner) * product_orientations
    )
    inners_side = sum(ordered_factorizations_count(c) for c in inputs.sizing.counts) * inner_orientations
    return units_side * inners_side
