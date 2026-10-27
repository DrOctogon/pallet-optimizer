"""Controller-added: the typed build-time limit error (ruling R16)."""

from palletopt_solver.mixed.limits import MAX_PALLETS, MixedLimitError, all_plans_abandoned_message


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
