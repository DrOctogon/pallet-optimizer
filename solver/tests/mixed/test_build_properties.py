"""Property test for the mixed-pallet solver's public entry point
`build_mixed_pallets` (task S5): >= 200 seeded instances, each checked
against T1's independent oracle (criterion 5) and against the separate
plan's own pallet count recorded in `meta.plans_tried` (criterion 4).
Spec: §4.2, §5.1 steps 1 and 6, §5.5, C8, C10; criteria 4, 5, 9.
"""

import time

from palletopt_solver.mixed.build import build_mixed_pallets

from mixed.instances import seeded_instances
from mixed.oracle import check_result

INSTANCE_COUNT = 200


def test_property_200_seeded_instances_oracle_clean_and_never_worse_than_separate():
    instances = seeded_instances(INSTANCE_COUNT)
    assert len(instances) == INSTANCE_COUNT

    start = time.perf_counter()
    checked_never_worse = 0
    for i, inputs in enumerate(instances):
        result = build_mixed_pallets(inputs)

        violations = check_result(inputs, result)
        assert violations == [], f"instance {i}: oracle violations: {violations}"

        separate_entry = next(p for p in result.meta.plans_tried if p.plan == "separate")
        if not separate_entry.abandoned:
            assert result.summary.pallets <= separate_entry.pallets, (
                f"instance {i}: {result.summary.pallets} pallets > separate plan's {separate_entry.pallets}"
            )
            checked_never_worse += 1
    elapsed_s = time.perf_counter() - start

    # At this instance scale (1-3 SKUs, qty <= 24) the separate plan should
    # essentially never be abandoned (MAX_PALLETS = 2,000); a generous
    # sanity floor rather than requiring every single seed.
    assert checked_never_worse >= INSTANCE_COUNT - 5

    print(
        f"\n{INSTANCE_COUNT} instances in {elapsed_s:.2f}s "
        f"({elapsed_s / INSTANCE_COUNT * 1000:.1f} ms/instance)"
    )
    assert elapsed_s < 60.0, f"property test took {elapsed_s:.1f}s, over the ~60s single-process budget"
