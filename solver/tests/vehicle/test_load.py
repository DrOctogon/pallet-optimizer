"""Tests for `vehicle.load` (task T2): spec §6.4 floor packing with door,
height and payload checks, §6.5 pool dispatch, §6.6 measured counts.
"""

from concurrent.futures import Executor, Future, ProcessPoolExecutor
from concurrent.futures.process import BrokenProcessPool
from multiprocessing import get_context

import pytest
from palletopt_solver.vehicle.load import load_vehicle
from palletopt_solver.vehicle.models import UnitLoad, Vehicle, VehicleLoadInputs
from palletopt_solver.vehicle.presets import VEHICLE_PRESETS


def _preset(key: str) -> Vehicle:
    return next(p for p in VEHICLE_PRESETS if p.key == key)


def _custom_vehicle(
    *,
    length: float,
    width: float,
    height: float,
    door_width: float,
    door_height: float,
    payload: float,
    key: str = "custom",
) -> Vehicle:
    return Vehicle(
        key=key,
        name="Custom",
        kind="custom",
        inside_mm={"length": length, "width": width, "height": height},
        door_mm={"width": door_width, "height": door_height},
        max_payload_kg=payload,
        source="",
    )


def _load(
    *,
    key: str = "load-1",
    length: float,
    width: float,
    height: float = 1500.0,
    weight: float = 1.0,
    units: int = 1,
) -> UnitLoad:
    return UnitLoad(
        key=key, length_mm=length, width_mm=width, height_mm=height, gross_weight_kg=weight, units=units
    )


def _inputs(vehicle: Vehicle, loads: list[UnitLoad], *, gap_mm: float = 0.0, allow_rotation: bool = True):
    return VehicleLoadInputs(
        schema_version=1,
        mode="vehicle_load",
        vehicle=vehicle,
        loads=loads,
        gap_mm=gap_mm,
        allow_rotation=allow_rotation,
    )


GMA = (1219.2, 1016.0)
EUR1 = (1200.0, 800.0)
EUR2 = (1200.0, 1000.0)


# --- §6.6 criterion-4 table --------------------------------------------------

_TABLE = {
    "iso-20": (10, 11, 10),
    "iso-40": (21, 25, 22),
    "iso-40hc": (21, 25, 22),
    "iso-45hc": (24, 27, 24),
    "us-53-van": (30, 40, 32),
    "us-48-van": (28, 36, 28),
    "eu-136-curtain": (26, 34, 26),
    "eu-136-mega": (26, 34, 26),
}


@pytest.mark.parametrize(
    "vehicle_key,footprint",
    [(vk, pk) for vk in _TABLE for pk in ("gma", "eur1", "eur2")],
)
def test_criterion4_table(vehicle_key, footprint):
    pallets = {"gma": GMA, "eur1": EUR1, "eur2": EUR2}
    idx = {"gma": 0, "eur1": 1, "eur2": 2}[footprint]
    length, width = pallets[footprint]
    expected = _TABLE[vehicle_key][idx]

    inputs = _inputs(_preset(vehicle_key), [_load(length=length, width=width)])
    result = load_vehicle(inputs)

    load_result = result.loads[0]
    assert load_result.count == expected
    assert load_result.limiting == "floor"
    assert load_result.layout_key is not None
    assert result.layouts[load_result.layout_key].proven_optimal is True


# --- starter load (Review Focus baseline) -----------------------------------


def test_starter_53_van():
    load = _load(length=GMA[0], width=GMA[1], height=1524.0, weight=520.72, units=50)
    inputs = _inputs(_preset("us-53-van"), [load])

    result = load_vehicle(inputs)
    lr = result.loads[0]

    assert lr.count == 30
    assert lr.limiting == "floor"
    assert lr.turned_count == 30
    assert lr.payload_used_kg == 15621.6
    assert lr.payload_used_frac == round(15621.6 / 18143.6948, 6)
    assert lr.units_per_vehicle == 30 * 50


# --- exact phase on (C8) -----------------------------------------------------


def test_exact_phase_on():
    vehicle = _custom_vehicle(
        length=20000.0, width=3500.0, height=2600.0, door_width=2340.0, door_height=2577.0, payload=60000.0
    )
    load = _load(length=GMA[0], width=GMA[1])
    inputs = _inputs(vehicle, [load])

    result = load_vehicle(inputs)

    assert result.loads[0].count == 55


# --- height and door checks (§6.4 step 1-2) ----------------------------------


def test_height_too_tall():
    load = _load(length=GMA[0], width=GMA[1], height=2800.0)
    inputs = _inputs(_preset("us-53-van"), [load])

    result = load_vehicle(inputs)
    lr = result.loads[0]

    assert lr.count == 0
    assert lr.reason == "TOO_TALL"
    assert lr.limiting == "height"
    assert lr.layout_key is None


def test_height_door_too_low():
    load = _load(length=GMA[0], width=GMA[1], height=2450.0)
    inputs = _inputs(_preset("us-53-van"), [load])

    result = load_vehicle(inputs)
    lr = result.loads[0]

    assert lr.count == 0
    assert lr.reason == "DOOR_TOO_LOW"
    assert lr.limiting == "door"
    assert lr.layout_key is None


def test_meta_distinct_footprints_excludes_too_tall_unique_footprint():
    # R6: a TOO_TALL load never reaches the floor solve, so its footprint
    # -- even though it is unique and not shared with any surviving load --
    # must not count toward `meta.distinct_footprints`.
    too_tall = _load(key="too-tall", length=2000.0, width=1800.0, height=2800.0)
    normal = _load(key="normal", length=GMA[0], width=GMA[1], height=1500.0)
    inputs = _inputs(_preset("us-53-van"), [too_tall, normal])

    result = load_vehicle(inputs)

    by_key = {lr.key: lr for lr in result.loads}
    assert by_key["too-tall"].reason == "TOO_TALL"
    assert by_key["normal"].count > 0
    assert result.meta.distinct_footprints == 1


def test_door_too_narrow():
    load = _load(length=2400.0, width=2450.0)
    inputs = _inputs(_preset("iso-40"), [load])

    result = load_vehicle(inputs)
    lr = result.loads[0]

    assert lr.count == 0
    assert lr.reason == "DOOR_TOO_NARROW"
    assert lr.limiting == "door"
    assert lr.layout_key is None
    assert lr.orientations is None


def test_one_orientation_matches_brute_force():
    length, width = 2350.0, 1200.0
    load = _load(length=length, width=width)
    inputs = _inputs(_preset("iso-40"), [load])

    result = load_vehicle(inputs)
    lr = result.loads[0]

    vehicle = _preset("iso-40")
    brute = int(vehicle.inside_mm.length // length) * int(vehicle.inside_mm.width // width)

    assert lr.orientations == "width_across"
    assert lr.count == brute
    assert lr.count == 5
    assert result.layouts[lr.layout_key].proven_optimal is True
    assert result.layouts[lr.layout_key].family == "column"


# --- payload checks (Review Focus 3) -----------------------------------------


def test_payload_below_one_pallet():
    load = _load(length=GMA[0], width=GMA[1], weight=30000.0)
    inputs = _inputs(_preset("iso-20"), [load])

    result = load_vehicle(inputs)
    lr = result.loads[0]

    assert lr.count == 0
    assert lr.limiting == "payload"
    assert lr.layout_key is None


def test_payload_exact_boundary_inclusive():
    vehicle = _custom_vehicle(
        length=16002.0, width=2489.2, height=2743.2, door_width=2387.6, door_height=2387.6, payload=7000.0
    )
    load = _load(length=GMA[0], width=GMA[1], weight=1000.0)
    inputs = _inputs(vehicle, [load])

    result = load_vehicle(inputs)
    lr = result.loads[0]

    assert lr.payload_count == 7
    assert lr.count == 7
    assert lr.limiting == "payload"


def test_payload_trimming_keeps_front_positions():
    vehicle = _preset("us-53-van")
    heavy = _load(key="heavy", length=GMA[0], width=GMA[1], weight=2500.0)
    light = _load(key="light", length=GMA[0], width=GMA[1], weight=1.0)
    inputs = _inputs(vehicle, [heavy, light])

    result = load_vehicle(inputs)
    by_key = {lr.key: lr for lr in result.loads}
    heavy_r, light_r = by_key["heavy"], by_key["light"]

    assert light_r.count == 30  # full floor, untrimmed layout
    assert heavy_r.count < light_r.count

    kept = result.layouts[heavy_r.layout_key].placements
    full = result.layouts[light_r.layout_key].placements
    kept_set = {(p.x_mm, p.y_mm) for p in kept}
    removed = [p for p in full if (p.x_mm, p.y_mm) not in kept_set]

    assert removed, "expected some placements trimmed away"
    assert max(p.x_mm for p in kept) <= min(p.x_mm for p in removed)


# --- gap behaviour (§6.6) -----------------------------------------------------


def test_gap_eur_curtainsider_zero_gap_all_turned():
    load = _load(length=EUR1[0], width=EUR1[1])
    inputs = _inputs(_preset("eu-136-curtain"), [load], gap_mm=0.0)

    result = load_vehicle(inputs)
    lr = result.loads[0]

    assert lr.count == 34
    assert lr.turned_count == 34


def test_gap_eur_curtainsider_25mm_drops_to_33_straight():
    load = _load(length=EUR1[0], width=EUR1[1])
    inputs = _inputs(_preset("eu-136-curtain"), [load], gap_mm=25.0)

    result = load_vehicle(inputs)
    lr = result.loads[0]

    assert lr.count == 33
    assert lr.turned_count == 0

    placements = result.layouts[lr.layout_key].placements
    rows: dict[float, list] = {}
    for p in placements:
        rows.setdefault(p.y_mm, []).append(p)
    for row in rows.values():
        row_sorted = sorted(row, key=lambda p: p.x_mm)
        for a, b in zip(row_sorted, row_sorted[1:], strict=False):
            gap = b.x_mm - (a.x_mm + a.dx_mm)
            assert gap == pytest.approx(25.0, abs=1e-6)


def test_gap_gma_53_van_stays_30():
    load = _load(length=GMA[0], width=GMA[1])
    inputs = _inputs(_preset("us-53-van"), [load], gap_mm=25.0)

    result = load_vehicle(inputs)

    assert result.loads[0].count == 30


# --- FOOTPRINT_TOO_FINE (§6.4 step 3, §6.5a) ---------------------------------


def test_footprint_too_fine_next_to_normal_load():
    too_fine = _load(key="too-fine", length=300.0, width=301.3)
    gma = _load(key="gma", length=GMA[0], width=GMA[1])
    inputs = _inputs(_preset("us-53-van"), [too_fine, gma])

    result = load_vehicle(inputs)
    by_key = {lr.key: lr for lr in result.loads}

    assert by_key["too-fine"].count == 0
    assert by_key["too-fine"].reason == "FOOTPRINT_TOO_FINE"
    assert by_key["too-fine"].limiting is None
    assert by_key["too-fine"].layout_key is None

    assert by_key["gma"].count == 30


# --- footprint dedup: one solve per distinct footprint -----------------------


def test_footprint_dedup_one_solve_call(monkeypatch):
    import palletopt_solver.vehicle.load as load_mod

    calls = []
    real_solve = load_mod.solve

    def spy(*args, **kwargs):
        calls.append(1)
        return real_solve(*args, **kwargs)

    monkeypatch.setattr(load_mod, "solve", spy)

    loads = [_load(key=f"load-{i}", length=GMA[0], width=GMA[1], weight=float(i + 1)) for i in range(3)]
    inputs = _inputs(_preset("us-53-van"), loads)

    result = load_vehicle(inputs)

    assert len(calls) == 1
    assert all(lr.count == 30 for lr in result.loads)


# --- pool dispatch (§6.5) ----------------------------------------------------

_MANY_SHAPES = [
    (600.0, 400.0),
    (650.0, 420.0),
    (700.0, 450.0),
    (750.0, 480.0),
    (800.0, 500.0),
    (850.0, 530.0),
    (900.0, 560.0),
    (950.0, 580.0),
    (1000.0, 600.0),
]


def _many_footprint_inputs():
    loads = [
        _load(key=f"load-{i}", length=length, width=width, weight=100.0)
        for i, (length, width) in enumerate(_MANY_SHAPES)
    ]
    return _inputs(_preset("us-53-van"), loads)


def test_pool_vs_serial():
    inputs = _many_footprint_inputs()

    serial_result = load_vehicle(inputs, executor=None)
    ctx = get_context("spawn")
    with ProcessPoolExecutor(max_workers=2, mp_context=ctx) as executor:
        pool_result = load_vehicle(inputs, executor=executor)

    serial_json = serial_result.model_dump(mode="json")
    pool_json = pool_result.model_dump(mode="json")
    serial_json["meta"]["timings_ms"] = {}
    pool_json["meta"]["timings_ms"] = {}

    assert serial_json == pool_json


class _FakeBrokenExecutor:
    """A fake executor whose `submit` (used by the base `Executor.map`
    implementation) raises `BrokenProcessPool` after 2 successful jobs
    (Phase 2 P6 pattern, casedesign/test_sweep.py)."""

    def __init__(self):
        self._count = 0

    def submit(self, fn, *args):
        self._count += 1
        if self._count > 2:
            raise BrokenProcessPool("fake pool crash")
        future: Future = Future()
        future.set_result(fn(*args))
        return future

    def map(self, fn, *iterables):
        return Executor.map(self, fn, *iterables)


def test_pool_degraded_fallback():
    inputs = _many_footprint_inputs()

    serial_result = load_vehicle(inputs, executor=None)
    degraded_result = load_vehicle(inputs, executor=_FakeBrokenExecutor())

    assert degraded_result.meta.pool_degraded is True

    serial_json = serial_result.model_dump(mode="json")
    degraded_json = degraded_result.model_dump(mode="json")
    serial_json["meta"]["timings_ms"] = {}
    degraded_json["meta"]["timings_ms"] = {}
    serial_json["meta"]["pool_degraded"] = False
    degraded_json["meta"]["pool_degraded"] = False

    assert serial_json == degraded_json
