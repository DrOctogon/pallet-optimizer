"""Read-only pallet presets (design spec §4.4). Height/weight are editable
defaults the user can override per project, not industry facts.
"""

from .models import PresetPallet

PRESET_PALLETS: list[PresetPallet] = [
    PresetPallet(
        key="gma-48x40",
        name="GMA 48\u00d740 in",
        length_mm=1219.2,
        width_mm=1016,
        height_mm=152.4,
        weight_kg=21.8,
    ),
    PresetPallet(
        key="eur-1",
        name="EUR 1 (EPAL) 1200\u00d7800",
        length_mm=1200,
        width_mm=800,
        height_mm=144,
        weight_kg=25.0,
    ),
    PresetPallet(
        key="iso-1200x1000",
        name="ISO 1200\u00d71000",
        length_mm=1200,
        width_mm=1000,
        height_mm=144,
        weight_kg=30.0,
    ),
    PresetPallet(
        key="au-1165",
        name="Australian 1165\u00d71165",
        length_mm=1165,
        width_mm=1165,
        height_mm=150,
        weight_kg=30.0,
    ),
    PresetPallet(
        key="us-half-48x20",
        name="US half 48\u00d720 in",
        length_mm=1219.2,
        width_mm=508,
        height_mm=152.4,
        weight_kg=11.0,
    ),
    PresetPallet(
        key="us-quarter-24x20",
        name="US quarter 24\u00d720 in",
        length_mm=609.6,
        width_mm=508,
        height_mm=152.4,
        weight_kg=6.0,
    ),
    PresetPallet(
        key="eur-6",
        name="EUR 6 half 800\u00d7600",
        length_mm=800,
        width_mm=600,
        height_mm=144,
        weight_kg=10.0,
    ),
    PresetPallet(
        key="eur-quarter",
        name="Quarter 600\u00d7400",
        length_mm=600,
        width_mm=400,
        height_mm=144,
        weight_kg=5.0,
    ),
]
