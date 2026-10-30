"""Task 0: the dated rule set (spec §2.4, C2)."""

import dataclasses
from datetime import date, timedelta

from palletopt_solver.shipping import rules
from palletopt_solver.shipping.rules import REVIEW_AFTER_DAYS, RULES_2026, current_rules


def _leaf_paths(obj, prefix=""):
    for f in dataclasses.fields(obj):
        if f.name in {"sources", "effective_from"}:
            continue
        value = getattr(obj, f.name)
        path = f"{prefix}{f.name}"
        if dataclasses.is_dataclass(value):
            yield from _leaf_paths(value, path + ".")
        else:
            yield path


def test_every_rule_value_has_a_source():
    missing = [p for p in _leaf_paths(RULES_2026) if p not in RULES_2026.sources]
    assert missing == []


def test_no_orphan_sources():
    leaves = set(_leaf_paths(RULES_2026))
    assert set(RULES_2026.sources) <= leaves


def test_2026_values_from_research():
    assert RULES_2026.effective_from == date(2026, 7, 12)
    assert (RULES_2026.fedex.dim_divisor, RULES_2026.ups.dim_divisor, RULES_2026.usps.dim_divisor) == (
        139,
        139,
        139,
    )
    assert RULES_2026.usps.dim_threshold_in3 == 1728
    assert RULES_2026.usps.dim_cap_lb == 70
    assert RULES_2026.ups.large_min_billable_lb == 90
    bands = RULES_2026.freight.nmfc_bands
    assert len(bands) == 12 and RULES_2026.freight.nmfc_top_class == "50"  # 13 classes in all
    assert [u for u, _ in bands] == sorted(u for u, _ in bands)
    assert [c for _, c in bands] == [
        "400",
        "300",
        "250",
        "175",
        "125",
        "100",
        "92.5",
        "85",
        "70",
        "65",
        "60",
        "55",
    ]


def test_current_rules_picks_by_date():
    assert current_rules(date(2026, 10, 29)) is RULES_2026
    # before every rule set: the oldest one, never an error
    assert current_rules(date(2020, 1, 1)) is RULES_2026


def test_rules_not_stale():
    """Fails REVIEW_AFTER_DAYS after the newest rule set took effect, so a
    developer re-checks carrier rules (spec §10 risk 3). To fix: add the
    new year's RuleSet to rules.py after checking every source."""
    newest = max(rules._ALL, key=lambda r: r.effective_from)
    assert date.today() <= newest.effective_from + timedelta(days=REVIEW_AFTER_DAYS), (
        "shipping rules are over 400 days old: re-check every source in rules.py and add a new RuleSet"
    )
