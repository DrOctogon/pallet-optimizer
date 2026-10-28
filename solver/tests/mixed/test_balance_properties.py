"""Criterion-3 property test for the max off-centre limit (task T2, spec
§3.3, §4 T2): 300 seeded instances (task S5's generator), each re-requested
with a random `max_cog_offset_mm` limit in {25, 50, 100, 200} mm, built
through the real solver's public entry point and checked against the
independent oracle's balance checks (task T2, spec §2 B1-B6):

- oracle-clean (every build's `cog_offset_mm`/`cog_within_limit` match the
  independent recomputation, and every multi-layer build is within the
  limit at every bottom-up prefix);
- pallet counts are >= the no-limit count;
- no case is lost.

This only exercises the real solver through its public
`build_mixed_pallets` entry point and the already-public
`MixedPalletInputs`/`MixedConstraints` models -- never `stacking.py`,
`builds.py`, `build.py`, `plans.py`, `stack.py` or `layers.py` directly
(same independence rule as `oracle.py`).
"""

from __future__ import annotations

import random
import time

import pytest
from palletopt_solver.mixed.build import build_mixed_pallets
from palletopt_solver.mixed.models import MixedConstraints, MixedPalletInputs

from mixed.instances import seeded_instances
from mixed.oracle import check_result

INSTANCE_COUNT = 300
LIMIT_CHOICES_MM = (25.0, 50.0, 100.0, 200.0)
_SEED = 20261027  # fixed, for a reproducible limit assignment per instance


def _with_limit(inputs: MixedPalletInputs, limit_mm: float) -> MixedPalletInputs:
    """Re-request `inputs` with `constraints.max_cog_offset_mm` set to
    `limit_mm` (B2/B6) -- ordinary pydantic construction against the
    public wire model, not a workaround fixture."""
    constraints = MixedConstraints(
        max_load_height_mm=inputs.constraints.max_load_height_mm,
        max_gross_weight_kg=inputs.constraints.max_gross_weight_kg,
        min_support_frac=inputs.constraints.min_support_frac,
        max_cog_offset_mm=limit_mm,
    )
    return MixedPalletInputs(
        schema_version=inputs.schema_version,
        mode=inputs.mode,
        skus=inputs.skus,
        pallet=inputs.pallet,
        constraints=constraints,
    )


@pytest.mark.xfail(
    strict=False,
    reason=(
        "needs S9: MixedConstraints.max_cog_offset_mm / stacking.can_add's B3 "
        "enforcement not committed on this branch yet (task T2 writes this "
        "test against the spec per the brief; see task-T2-report.md)"
    ),
)
def test_property_300_seeded_instances_balance_limit_holds():
    """Criterion 3: for 300 seeded instances, each with a random limit in
    {25, 50, 100, 200} mm -- every build with >= 2 layers is within the
    limit (oracle-clean at every bottom-up prefix), pallet counts never
    drop below the no-limit count, and no case is lost."""
    instances = seeded_instances(INSTANCE_COUNT)
    assert len(instances) == INSTANCE_COUNT

    rng = random.Random(_SEED)
    start = time.perf_counter()
    for i, base_inputs in enumerate(instances):
        limit_mm = rng.choice(LIMIT_CHOICES_MM)
        limited_inputs = _with_limit(base_inputs, limit_mm)

        no_limit_result = build_mixed_pallets(base_inputs)
        limited_result = build_mixed_pallets(limited_inputs)

        violations = check_result(limited_inputs, limited_result)
        assert violations == [], f"instance {i} (limit {limit_mm} mm): oracle violations: {violations}"

        for build in limited_result.builds:
            if len(build.layers) >= 2:
                assert build.cog_within_limit is True, (
                    f"instance {i} build {build.build_id}: {len(build.layers)}-layer build "
                    f"not within the {limit_mm} mm limit"
                )

        assert limited_result.summary.pallets >= no_limit_result.summary.pallets, (
            f"instance {i}: limited pallets {limited_result.summary.pallets} < "
            f"no-limit pallets {no_limit_result.summary.pallets}"
        )

        requested_total = sum(sku.qty for sku in base_inputs.skus)
        placed_total = sum(t.placed for t in limited_result.sku_totals)
        unplaceable_total = sum(t.unplaceable for t in limited_result.sku_totals)
        assert placed_total + unplaceable_total == requested_total, (
            f"instance {i}: {placed_total} placed + {unplaceable_total} unplaceable != "
            f"{requested_total} requested (a case was lost)"
        )

    elapsed_s = time.perf_counter() - start
    print(f"\n{INSTANCE_COUNT} balance instances in {elapsed_s:.2f}s")
    # Same ~60s single-process budget as test_build_properties.py's 200
    # instances (this test does ~2x the solver work per instance: one
    # no-limit build plus one limited build). Not yet measured against
    # the real S9 code (see task-T2-report.md) -- re-time this once S9
    # lands and re-mark `bench` if it is ever found to exceed 60s.
    assert elapsed_s < 60.0, f"property test took {elapsed_s:.1f}s, over the ~60s single-process budget"
