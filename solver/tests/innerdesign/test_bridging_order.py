"""I6 proposal 3: all three benchmark worst-legal mixes retain top-ten order."""

import pytest
from palletopt_solver import stacking
from palletopt_solver.geometry import rects_overlap
from palletopt_solver.innerdesign.models import CaseDesignInputsV3
from palletopt_solver.innerdesign.sweep import design_cases_v3

from .perf_fixtures import small_product_request


def _old_bridging_ratio(layer_a, layer_b):
    if not layer_b:
        return 0.0
    bridged = 0
    for rb in layer_b:
        overlaps = 0
        for ra in layer_a:
            if rects_overlap(ra, rb):
                overlaps += 1
                if overlaps >= 2:
                    break
        if overlaps >= 2:
            bridged += 1
    return round(bridged / len(layer_b), 6)


@pytest.mark.parametrize(
    "upright,units,count",
    [(["H", "W", "L"], 4, 240), (["H"], 48, 420), (["H", "W"], 8, 360)],
    ids=["HWL-29160", "H-29160", "HW-28800"],
)
def test_worst_legal_top_ten_keys_match_old_overlap_loop(upright, units, count, monkeypatch):
    # _DESIGNED_WORST_LEGAL_CANDIDATES actually has three entries, not two.
    # Exercise every entry, including the H-only fixture with no solved rows.
    data = small_product_request()
    data["product"].update(length_mm=40, width_mm=30, height_mm=20, weight_kg=0.05, allowed_upright=upright)
    data["case"]["allowed_upright"] = ["H", "W", "L"]
    data["sizing"]["counts"] = [count]
    data["inner"]["allowed_upright"] = upright
    data["inner"]["sizing"]["units_per_inner"] = [units]
    inputs = CaseDesignInputsV3.model_validate(data)
    vectorized = design_cases_v3(inputs)
    with monkeypatch.context() as patch:
        patch.setattr(stacking, "bridging_ratio", _old_bridging_ratio)
        old = design_cases_v3(inputs)
    assert [cand.candidate_key for cand in vectorized.candidates[:10]] == [
        cand.candidate_key for cand in old.candidates[:10]
    ]
