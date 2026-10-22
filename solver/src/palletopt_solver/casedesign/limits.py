"""Request-size checks and constants for Case Designer (spec §4.4; task
P1). `ordered_factorizations_count` and `raw_candidate_count` are pure,
closed-form (no enumeration) — the same O(1)-before-enumeration discipline
as slice 1's `limits.check_problem_size`.
"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from palletopt_solver.casedesign.models import CaseDesignInputs

# §4.4 / plan "Wire Format v2" constants (provisional, like slice 1's).
MAX_RAW_CANDIDATES = 20_000
MAX_PALLET_SOLVES = 200
EXACT_TOP_K = 10
EXACT_ROUNDS = 3
EXCLUDED_LIST_MAX = 50
MAX_COUNTS = 60
MAX_COUNT = 500
MAX_LIBRARY = 200


def ordered_factorizations_count(n: int) -> int:
    """Number of ordered triples `(a, b, c)` of positive integers with
    `a*b*c == n` (spec §4.4: "a sum of divisor counts").

    Multiplicative over `n`'s prime factorization: distributing a prime's
    exponent `e` among 3 ordered factors has `C(e+2, 2) = (e+1)(e+2)/2`
    ways (stars and bars), and the three factors' exponent choices are
    independent across primes.
    """
    if n < 1:
        raise ValueError("n must be a positive integer")
    result = 1
    remaining = n
    divisor = 2
    while divisor * divisor <= remaining:
        if remaining % divisor == 0:
            exponent = 0
            while remaining % divisor == 0:
                remaining //= divisor
                exponent += 1
            result *= (exponent + 1) * (exponent + 2) // 2
        divisor += 1
    if remaining > 1:
        result *= 3  # exponent 1 for the one remaining prime factor: C(3,2) = 3
    return result


def raw_candidate_count(inputs: "CaseDesignInputs") -> int:
    """Upper-bound raw candidate count before canonicalization (spec
    §4.4), computed up front so the request can be rejected before any
    enumeration runs.

    - **Search:** `Σ_counts ordered_factorizations_count(n) × orientations`.
    - **Library:** `1 per case × orientations`.
    - **Fixed:** a single case size, so just `orientations`.

    `orientations = 2 × |product.allowed_upright|` (spec §4.4: "allowed
    product orientations"; P3 dedups physically identical ones later, so
    this cap deliberately uses the upper, pre-dedup count).
    """
    orientations = 2 * len(inputs.product.allowed_upright)
    sizing = inputs.sizing
    if sizing.kind == "search":
        return sum(ordered_factorizations_count(n) for n in sizing.counts) * orientations
    if sizing.kind == "library":
        return len(sizing.case_ids) * orientations
    return orientations  # "fixed": one case size
