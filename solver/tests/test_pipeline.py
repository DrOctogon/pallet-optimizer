"""Unit behaviour tests for `solve()` (task-10-brief.md): determinism,
dedup/key-uniqueness, infeasibility reasons, overhang/underhang handling,
ranking, truncation, the exact-phase flag, placement validity, and the
work-budget flag.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from conftest import c2, make_inputs  # noqa: E402
from palletopt_solver import q, solve  # noqa: E402
from palletopt_solver.geometry import rects_overlap  # noqa: E402


def test_determinism():
    a = solve(make_inputs()).model_dump()
    b = solve(make_inputs()).model_dump()
    a["meta"].pop("timings_ms")
    b["meta"].pop("timings_ms")
    assert a == b


def test_solution_keys_unique():
    keys = [s.solution_key for s in solve(make_inputs(**{"case.allowed_upright": ["H", "W", "L"]})).solutions]
    assert len(keys) == len(set(keys))


def test_cube_uprights_deduped():
    r = solve(
        make_inputs(
            **{
                "case.length_mm": 300,
                "case.width_mm": 300,
                "case.height_mm": 300,
                "case.allowed_upright": ["H", "W", "L"],
            }
        )
    )
    assert {s.upright for s in r.solutions} == {"H"}


def test_infeasible_reasons():
    tall = solve(make_inputs(**{"case.height_mm": 2000}))
    assert tall.solutions == [] and tall.meta.infeasible[0].reason == "CASE_TOO_TALL"
    heavy = solve(make_inputs(**{"case.weight_kg": 5000}))
    assert heavy.solutions == [] and heavy.meta.infeasible[0].reason == "LAYER_TOO_HEAVY"
    nofit = solve(make_inputs(**{"case.length_mm": 1500}))
    assert nofit.meta.infeasible[0].reason == "NO_FIT"


def test_overhang_extends_container():
    r = solve(
        make_inputs(
            **{
                "case.length_mm": 620,
                "case.width_mm": 510,
                "constraints.max_overhang_mm.length": 12,
                "constraints.max_overhang_mm.width": 5,
            }
        )
    )
    top = r.solutions[0]
    assert top.cases_per_layer == 4 and min(p.x_mm for p in top.layer_a) < 0
    assert top.overhang_mm.length <= 12


def test_underhang_filter_counts():
    r = solve(
        make_inputs(
            **{
                "constraints.max_underhang_mm.length": 0,
                "constraints.max_underhang_mm.width": 0,
            }
        )
    )
    assert r.meta.hidden_by_underhang > 0
    assert all(s.underhang_mm.length == 0 and s.underhang_mm.width == 0 for s in r.solutions)


def test_ranking_order():
    r = solve(make_inputs(**{"case.allowed_upright": ["H", "W", "L"]}))
    keys = [(-s.cases_per_pallet, s.load_height_mm) for s in r.solutions]
    assert keys == sorted(keys)


def test_max_50():
    # Deviation from the brief's literal call (flagged in task-10-report.md):
    # the default case.weight_kg (9.97903214 kg, sized for the much larger
    # 406.4x304.8x254mm starter case) makes every full layer of this much
    # smaller 120x80x60mm case too heavy for all three uprights (~120-240
    # cases/layer x ~9.98 kg > the 997.9 kg gross limit), which would make
    # this a LAYER_TOO_HEAVY infeasibility test, not a 50-cap test. A light
    # weight override restores the intended many-solutions truncation check.
    r = solve(
        make_inputs(
            **{
                "case.allowed_upright": ["H", "W", "L"],
                "case.length_mm": 120,
                "case.width_mm": 80,
                "case.height_mm": 60,
                "case.weight_kg": 0.05,
            }
        )
    )
    assert 0 < len(r.solutions) <= 50


def test_exact_phase_flag():  # criterion-2 construction for 42x26 / 9x4
    off = solve(c2(42, 26, 9, 4), exact_phase=False).solutions[0]
    on = solve(c2(42, 26, 9, 4)).solutions[0]
    assert (off.cases_per_layer, off.proven_optimal) == (29, False)
    assert (on.cases_per_layer, on.proven_optimal) == (30, True)


def test_placements_valid():
    for s in solve(make_inputs(**{"case.allowed_upright": ["H", "W", "L"]})).solutions:
        rs = [(q(p.x_mm), q(p.y_mm), q(p.dx_mm), q(p.dy_mm)) for p in s.layer_a]
        assert not any(rects_overlap(r, t) for i, r in enumerate(rs) for t in rs[i + 1 :])
        assert min(r[0] for r in rs) >= 0 and max(r[0] + r[2] for r in rs) <= q(1219.2)  # zero overhang


def test_search_incomplete_flag():
    r = solve(make_inputs(), budget_cells=1)
    assert r.meta.search_complete is False and r.solutions


def test_limits_quantized_down_not_to_nearest():
    """Upper limits are floored to whole µm/mg, so a limit with a sub-µm
    fraction can never be exceeded (5 layers = 1422.4 mm > 1422.3995 mm)."""
    r = solve(make_inputs(**{"constraints.max_load_height_mm": 1422.3995}))
    assert r.solutions and all(s.load_height_mm <= 1422.3995 for s in r.solutions)
    assert max(s.layers for s in r.solutions) == 4

    limit_kg = 21.77243376 + 5 * 16 * 9.97903214 - 0.0000004
    r = solve(make_inputs(**{"constraints.max_gross_weight_kg": limit_kg}))
    assert r.solutions and all(s.gross_weight_kg <= limit_kg for s in r.solutions)
