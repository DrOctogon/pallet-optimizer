"""Controller-added: the typed build-time limit error (ruling R16) and the
R28 stack-plan remainder-pool gate constant."""

from palletopt_solver.mixed.limits import (
    MAX_PALLETS,
    STACK_MAX_REMAINDER_CASES,
    MixedLimitError,
    all_plans_abandoned_message,
)


def test_mixed_limit_error_is_value_error_with_message():
    err = MixedLimitError("boom")
    assert isinstance(err, ValueError)
    assert err.message == "boom"
    assert str(err) == "boom"


def test_all_plans_abandoned_message_names_the_limit():
    assert MAX_PALLETS == 2_000
    assert all_plans_abandoned_message() == (
        "This order needs more than 2,000 pallets (limit 2,000). "
        "Remove rows or reduce quantities and build the rest as a second order."
    )


def test_stack_max_remainder_cases_is_the_pinned_r28_default():
    """R28 step 3: the stack-plan gate constant, in `[1_000, 5_000]`
    (R28 step 7's tuning range)."""
    assert STACK_MAX_REMAINDER_CASES == 1_500
    assert 1_000 <= STACK_MAX_REMAINDER_CASES <= 5_000
