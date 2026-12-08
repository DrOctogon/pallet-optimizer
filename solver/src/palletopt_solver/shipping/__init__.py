"""Shipping estimates that need no carrier account (Phase 6 spec §2).

Pure functions only: no I/O, no network, no clock except where a caller
passes `today` in. Carrier integration lives in `palletopt_api.quotes`.
"""
