"""I6 cache regression fixtures; independent of the benchmark implementation."""


def small_product_request(all_uprights=False):
    upright = ["H", "W", "L"] if all_uprights else ["H"]
    return {
        "schema_version": 3,
        "mode": "case_design",
        "product": {
            "length_mm": 30.0,
            "width_mm": 20.0,
            "height_mm": 10.0,
            "weight_kg": 0.01,
            "allowed_upright": upright,
        },
        "case": {
            "style": "rsc",
            "board": {"key": "c", "name": "C flute single wall", "caliper_mm": 4.0, "grammage_gsm": 481.6},
            "allowed_upright": upright,
        },
        "sizing": {"kind": "search", "counts": [2, 4] if all_uprights else [4]},
        "pallet": {
            "name": "GMA 48×40 in",
            "length_mm": 1219.2,
            "width_mm": 1016.0,
            "height_mm": 152.4,
            "weight_kg": 21.8,
        },
        "constraints": {"max_load_height_mm": 1524.0, "max_gross_weight_kg": 997.9032},
        "inner": {
            "style": "rte",
            "board": {
                "key": "sbs-18",
                "name": "SBS 18 pt",
                "caliper_mm": 0.457,
                "grammage_gsm": 396.0,
                "derived": False,
            },
            "allowed_upright": upright,
            "sizing": {"kind": "designed", "units_per_inner": [2, 4] if all_uprights else [6]},
        },
    }
