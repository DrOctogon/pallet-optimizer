"""Vehicle presets (spec §6.3; task T1): the conservative end of each
published range, in spec table order. Values and `name`/`source` strings
mirror `web/src/lib/vehicleDefaults.ts` (task W1, commit 2acaced)
verbatim, so later cross-stack catalog-equality tests pass.
"""

from palletopt_solver.vehicle.models import Vehicle

_US_VAN_PAYLOAD_KG = 40000 * 0.45359237  # 40,000 lb exactly, in kg: 18,143.6948 (§6.3)

_IN = 25.4  # US vans: inches x 25.4 exactly (§6.3)

VEHICLE_PRESETS: tuple[Vehicle, ...] = (
    Vehicle(
        key="iso-20",
        name="20' container",
        kind="container",
        inside_mm={"length": 5898, "width": 2352, "height": 2393},
        door_mm={"width": 2340, "height": 2274},
        max_payload_kg=28200,
        source="Maersk and Hapag-Lloyd spec sheets; payload: the lower of the two",
    ),
    Vehicle(
        key="iso-40",
        name="40' container",
        kind="container",
        inside_mm={"length": 12032, "width": 2352, "height": 2393},
        door_mm={"width": 2340, "height": 2274},
        max_payload_kg=26700,
        source="Maersk and Hapag-Lloyd spec sheets; lower of Hapag-Lloyd 26,700 vs Maersk 28,800",
    ),
    Vehicle(
        key="iso-40hc",
        name="40' high cube",
        kind="container",
        inside_mm={"length": 12032, "width": 2352, "height": 2698},
        door_mm={"width": 2340, "height": 2577},
        max_payload_kg=26460,
        source="Maersk and Hapag-Lloyd spec sheets; lower ends",
    ),
    Vehicle(
        key="iso-45hc",
        name="45' high cube",
        kind="container",
        inside_mm={"length": 13556, "width": 2352, "height": 2698},
        door_mm={"width": 2340, "height": 2585},
        max_payload_kg=25660,
        source="Hapag-Lloyd published ranges, lower ends",
    ),
    Vehicle(
        key="us-53-van",
        name="53' dry van",
        kind="trailer",
        inside_mm={"length": 630 * _IN, "width": 98 * _IN, "height": 108 * _IN},
        door_mm={"width": 94 * _IN, "height": 94 * _IN},
        max_payload_kg=_US_VAN_PAYLOAD_KG,
        source="migway, repackify, otrucking, cargo-planner; door: majority view",
    ),
    Vehicle(
        key="us-48-van",
        name="48' dry van",
        kind="trailer",
        inside_mm={"length": 570 * _IN, "width": 98 * _IN, "height": 108 * _IN},
        door_mm={"width": 94 * _IN, "height": 94 * _IN},
        max_payload_kg=_US_VAN_PAYLOAD_KG,
        source="migway, repackify, otrucking, cargo-planner",
    ),
    Vehicle(
        key="eu-136-curtain",
        name="13.6 m curtainsider",
        kind="trailer",
        inside_mm={"length": 13600, "width": 2450, "height": 2600},
        door_mm={"width": 2450, "height": 2600},
        max_payload_kg=24000,
        source="loadoptima, calcargo, loadplan; side loading, so the door equals the inside cross-section",
    ),
    Vehicle(
        key="eu-136-mega",
        name="13.6 m mega trailer",
        kind="trailer",
        inside_mm={"length": 13600, "width": 2480, "height": 3000},
        door_mm={"width": 2480, "height": 3000},
        max_payload_kg=22000,
        source="loadoptima, calcargo, loadplan",
    ),
)
