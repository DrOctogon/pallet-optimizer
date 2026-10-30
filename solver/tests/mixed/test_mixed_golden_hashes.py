"""Golden identity test for the mixed-pallet solver (R21 step 1,
re-pinned for task S7/R25, then again for task S7-F1/R28). Pins
`build_mixed_pallets(...).model_dump_json(exclude={"meta"})` SHA-256 for
a fixed set of instances.

Re-pinned at R25 (task S7, commit `23d96f6`'s hashes were the pre-S7
baseline): adding the two support-aware `stack/...` plans to the
portfolio (`plans.PLAN_ORDER`) is explicitly meant to change results --
R25 step 5 requires it to change them *only* where a `stack` plan
strictly wins on `plans._score` (fewer pallets, or the same pallets
with fewer mixed layers / better volume use), and never increase a
pallet count. 30 of these 110 instances changed (all strict
improvements, several -1 pallet, several -1 to -1 on ties broken by the
new plan's better secondary score); see `task-S7-report.md` for the
full before/after table. Every *other* hash here (unaffected by S7)
still matches what R21 originally pinned, confirming S7 touched nothing
beyond the plans it was meant to improve.

Re-pinned again at R28 (task S7-F1, commit `25dcdeb`'s hashes were the
S7 baseline): bounding `_best_layer_for_region`'s candidate set to at
most `STACK_MAX_HEIGHTS = 6` height groups per continuation call (R28
step 1) changes results on instances with more than 6 distinct
remainder heights, where a group outside the top-6-by-area is no
longer tried. 6 of these 110 instances changed: `random_40` improved
*further* (-1 pallet past S7's own improvement); `sku150_near_20k_cases`
lost S7's -1 pallet improvement (back to its pre-S7 count -- allowed by
R28 step 5 only because it has > 10 pallets, and it still never exceeds
the pre-S7 floor); `random_60`, `seeded_6`, `seeded_58`, `seeded_62`
keep S7's own pallet count exactly, with only the winning plan name or
a tied secondary score differing (the bounded candidate set changed
which `stack/...` variant won an exact tie, never the pallet count).
None of the other 104 instances moved at all. See
`task-S7-F1-report.md` for the full three-way (pre-S7 / S7 / S7-F1)
table.

Re-pinned again at R36 (task S8, commit `37b5df7`'s hashes were the
S7-F1 baseline): `_pack_region` now translates every region-packed
stack-plan layer so its bbox centres on the deck as closely as
possible while staying inside its support region (`_centre_shift`),
instead of leaving it plastered at the region's own (0, 0) corner (the
controller's "staircase leaning to the back" finding). This moves
coordinates -- and therefore the hash -- of every instance whose
winning plan is a `stack/...` plan with more than one continuation
layer, but changes no plan's `_score` inputs (pallet count, mixed-layer
count and footprint-derived volume fraction are all translation-
invariant): 33 of these 110 instances changed hash, and **every one
keeps the exact same pallet count** as the S7-F1 baseline (none
regressed, none improved -- a pure repositioning). See
`task-S8-report.md` for the full three-way (pre-S7 / pre-S8 / S8)
table and the order-8 load centre-of-gravity before/after measurement.

Re-pinned again at task S9 (spec `2026-10-27-mixed-balance-design.md`,
B1-B7, baseline commit `6947d48` was the pre-S9 HEAD): adding the three
new wire fields (`summary.max_cog_offset_mm`,
`builds[].cog_offset_mm`, `builds[].cog_within_limit`) changes every
one of these 110 hashes, since all three are included in the
`exclude={"meta"}` dump below -- but **every instance's underlying
geometry is byte-identical to before** (none of these pinned instances
sets `constraints.max_cog_offset_mm`, so `stacking.can_add`'s new
balance check never fires, spec B2's own "no limit is the identity"
guarantee). That identity claim is checked independently and
permanently in `test_balance_identity.py` (criterion 1), which strips
the three new fields back out and compares against a frozen pre-S9
copy of this very dict -- so this re-pin is purely mechanical (new
field values appended to otherwise-unchanged output), not evidence of
a behaviour change. See `task-S9-report.md` for the before/after note.

`meta` is excluded because it carries `timings_ms` (wall-clock, expected
to change) and `plans_tried`/`plan` selection is already covered by the
hash of the rest of the payload (the selected plan's pallets are what
`result.builds` etc. are built from).

Covers: the spec criterion 7 six-instance set (`SPIKE_SIX`), the S-I3
crush-limited instance, the two named §4.4 stress instances (150-SKU
near-cap, near-2,000-pallet low-repeat), the worst legal request
(`many_small_150(5, [100, 110, 120])`), and 100 instances from the S5
property-test generator (`mixed.instances.seeded_instances`) for broad
coverage beyond the bench set's own shapes.
"""

import hashlib
import sys
from pathlib import Path

from palletopt_solver.mixed.build import build_mixed_pallets
from palletopt_solver.mixed.models import MixedPalletInputs

# `solver/tests/bench` has no `__init__.py` (it isn't collected as a
# package when only `solver/tests/mixed` is run -- R5 resource rule), so
# `mixed_instances` is reached by path, the same way the controller's own
# profile/hash scripts do, rather than relying on pytest's own collection
# order inserting it onto `sys.path` as a side effect.
_BENCH_DIR = Path(__file__).resolve().parents[1] / "bench"
if str(_BENCH_DIR) not in sys.path:
    sys.path.insert(0, str(_BENCH_DIR))

from mixed_instances import (  # noqa: E402
    SPIKE_SIX,
    crush_limited,
    near_2000_pallets_low_repeat,
    sku150_near_20k_cases,
    worst_legal_request,
)

from mixed.instances import seeded_instances  # noqa: E402

# Hashes re-recorded at task S9, after adding the three new load-balance
# wire fields (`summary.max_cog_offset_mm`, `builds[].cog_offset_mm`,
# `builds[].cog_within_limit`) -- see the module docstring for the
# before/after note and `test_balance_identity.py` for the independent
# proof that no instance's underlying geometry changed.
GOLDEN_HASHES: dict[str, str] = {
    "random_8": "8e591e8d870769db808d4c57e9aa9eee43a056cc032155717d68373cad9c619c",
    "random_20": "8400a3a47a80afa9da1e676582bfa550ed37a88fe8c7e28204fd3d779454a931",
    "random_40": "0c759bdc7eccfc61056e917104d869be0e6cb5cb3a6e3583097ee5ea64162d02",
    "random_60": "9299f533efd552f2c3e8e01a9dbda0a086d019204c1b8bad5e5dd7288756a66e",
    "warehouse_12": "3b0bc02deaca076e40fa03acb6378adb5508dda02fe8436f2dad074f3a47c588",
    "many_small_50": "495fac24996ccd35ade4691552f5f323cc0927dc2463c65b3a8a29152de00894",
    "crush_limited": "b54509c9df281807ac2b996b1dd83e239628600a914476c58898adf6d94a2123",
    "sku150_near_20k_cases": "dc8b671110663c36569829020627e229f0c7ab0c5b6a0e1bc44f32efd0413d46",
    "near_2000_pallets_low_repeat": "179b2b260d61e68f8d2edc1033353511f9c62ce638afdcf85358ecce0f2157bf",
    "worst_legal_request": "17dfdab94548a79012eba09709bed23c736eeb6840ea4b6b24d78a016a7eb542",
    "seeded_0": "f742bd94083057876843fdee1383f4726d52237a214c50f5f744e1f3c4c7438e",
    "seeded_1": "9b154931626e4ea1feb3aa2052e7a0eed62bf392001b98a99104022389fc57e9",
    "seeded_2": "795eac1a5f571be20d5c0da6240f985638c6472ae33c0188993084c4983ffd87",
    "seeded_3": "379d214e177988456b72e7b9e0f7942b3fde29d152410d9cb893535a553b20be",
    "seeded_4": "917cd7ee442dd7e59769df4edc7ab7abce64fe4514992ae9fd3f1c4e07dca827",
    "seeded_5": "7f7d1fea0c02495c6193a3ec29151302077cd2e0413e0b00f0249b808ce2d9c2",
    "seeded_6": "cdeae74edae60271a55e2d12f5524ae32abe70995b960578006285abbaf4d0ef",
    "seeded_7": "55a1074fe09b0f2eba30e0d86dc98f3a2729d4171520188b98524466d2de5f04",
    "seeded_8": "147f0b5207a34000dfd390ad6914a4b0a2419edb796dd623c677e044b4a6b59a",
    "seeded_9": "e7c2105ba71d1a5eb375131ac161d5449beb8c2787b89e28efdfa52f83592866",
    "seeded_10": "35367f39d43b51ef5675fa5435bb4ceeb49a97d57002c5da82ba3bae62ab1f89",
    "seeded_11": "1ae10083f0a718dc6bbdea20bcd52243631f8785b46d45401e8acaaf01a842f5",
    "seeded_12": "2dad4efe1c3c4787fbdf6070ee8bf30d3c200ef7710b369477c9d7253ced1297",
    "seeded_13": "9bbce3961235578949db5d806f75ab921c3ab8b692ab07e4b4558f6e1b1dd459",
    "seeded_14": "e9ae68ed10672b20c496ac94283377085a94fa115bfe44897613030c5acd422a",
    "seeded_15": "88c50e4a2c38c9b14d61bbaa6a65c30263eefdae87e342a326c656fdf7795ec9",
    "seeded_16": "c8ded4314077d4afe9488951674c86630710ba55e9d6ea257cc6928e74415094",
    "seeded_17": "f28ac2df8f05c7f973079586fd4ff9eb1278fa38740994ce5e6523e9474898d5",
    "seeded_18": "166a7f6720b40cd7bc1aa4b6d313a9631547356df00a575a718e1041bd8546d1",
    "seeded_19": "37e50bac6c330791565ae940eff38c2eff7e984e57b87af5a271737a08c1d83e",
    "seeded_20": "0b70f32ea2b00a73be043e517f2d0719d63435bd43749d3cf67229a2ba04623b",
    "seeded_21": "6c888f0ae1e2276c93ad7afcc1863505a08a2fd8512471c263535d6e2bf2b2b6",
    "seeded_22": "931bab3645ff4b0139d5af2f13d7e6c5f4f786d82480b0d0ac5340563f3f1543",
    "seeded_23": "5bee44194e21e5542cd3a5d84e1aac9eb8838e2b1a9b8372d512e4915c751f01",
    "seeded_24": "fe958997c86d61f3c6b5704a364f6b1ba32ba254f3fe55f6b9db87b547a96084",
    "seeded_25": "b5d7b029421d998ddfbad96e931b5e276ea442f5c93e52607d0fea2fc9cda1be",
    "seeded_26": "93f58f3a652b946e2de1d88b0e1adbc8d3e66f5c3c2c598ecb9a0d1cdbe1e23b",
    "seeded_27": "fa443f2b078a99ec6bc66e951061396c36cf1a9024e218625ec30bd95e45eeb4",
    "seeded_28": "44efdb1b705bfb423c56b26ae04dfcd2a06597b4786e078ebdd85829a0ad9a6c",
    "seeded_29": "69fec3c67e974433e47e56bc43b7a90efc75442d36f239c67abc45053799f5f0",
    "seeded_30": "a0c0f3a5f1d8b8f7b537cda467240e7f79ecd4ec27febee78025263b4e7c41e6",
    "seeded_31": "41dd7ffba9cae993a3fa71373049045ba95b24266027fdbf7aee68e1a5ff2677",
    "seeded_32": "dc7703570032e3d2d22a4f0171815c660f5e978081aaaf453d81bd6a4f9c14be",
    "seeded_33": "84b25982c1e98cf1f48f3804c6938a8422f04b114d3613a12e6f6dfdca56a3c1",
    "seeded_34": "712c0c8b99a3b72b428a9ad0c8f4787883edb48ecbc609f7ee890633355fab51",
    "seeded_35": "2f72f2cf1e974ac05072276befeb9a8f985e86fa567618ffb3821e56ac9562cb",
    "seeded_36": "c3eb444bde7fe49b0b59b56ff2a565aa451399c04c69cf1826c3d8dcbcbf2e38",
    "seeded_37": "1603b38745e9fda7025b34c4c8c4705de5bb16803d0d57296f919dbc409e9864",
    "seeded_38": "3309eac23ea09a8a78d37072811e88dac97c8da3ad2e89dfe83bf12a0ee48f1c",
    "seeded_39": "7577fe3c234721e82fc2185ff99578be3076efc2e46677a9606c76c8038175c8",
    "seeded_40": "478e6cbf32ba113bf963d25f4b9c3d539a095f47d90ace603f0a0cf1c8fcc32a",
    "seeded_41": "95f03153b10c82938ebdd98fabe3fd3d42fbae381e6ec7b1a2453686cbaba3ca",
    "seeded_42": "2c886118bbc7825fe0a2289917128ead3b89b5f2f0d81040326a6f499aa9c98b",
    "seeded_43": "b16debaf7cc2b6e2d6e3bc66482f563ca65cb38936558ab319b4f0d361615985",
    "seeded_44": "d0d72614ae297f11e8e2b6678d71f564acca6fd71aa5a3fb18c829eeabe8da7a",
    "seeded_45": "42b8eab9adef4b0758a80e04c4f699392699e162f9e7cb08548cd4acb73a2942",
    "seeded_46": "63bce95a1ba857b46657763dc9a0e61498165ad15af196bdc7359cba88dc4178",
    "seeded_47": "97a7f8726bcd9e58c8e1a717f52fd2b6ce7cebf7f0f79e9ff214bfb127fbe956",
    "seeded_48": "ec976389789112d9490065d4fb9ad38a56980ff67b090c60e3989d7ad9a2d14a",
    "seeded_49": "5469628b26c1b0c8d1cb97061891097b3e5e3db3d8f37f5660622eb1c9c5ae45",
    "seeded_50": "ce4a45bbd83053a16f867058d3624df56861c3d3816305358ff826eb3047d402",
    "seeded_51": "601f9f743a3a9aaf96ce83b34c7f250f63ddba25729b6b7faac56c2cc1bafd3f",
    "seeded_52": "924802ce603a5a5595f09137cd5f46a87fd4c23dc992c76618535374f90785d2",
    "seeded_53": "932e60a45dad6a69bc2bd8cd46b0bfab68db1a2becae75fec31061176be7f333",
    "seeded_54": "c0c15f1134966faba4835ef4fff7b102273b5476ab376d4a1623be1a0a306da1",
    "seeded_55": "4aa9349571bbec6b1eb96af69702ac081342302f014259a9d8dcdfa98a35da49",
    "seeded_56": "61ddded7b8a76871d01ce0e14c8602c8f7457ac567758500ccfc5413809eb2d0",
    "seeded_57": "f9c8ad1afd7fb7313d289b45ea72cd7bb55099800981608b1e7a597c582b2184",
    "seeded_58": "e46b392d662a976c343dc057836655054886127f2755cba39a55fdd9b28b50e6",
    "seeded_59": "32245060bd74cc6b6a4e0e5c4fef054d9e88427dbc18d76f774721b6a874bbab",
    "seeded_60": "02d9cb13984771c3f322ca6573014fcda9eb2357681288e46d6cbbf2f8b4e564",
    "seeded_61": "850cf2cb0cdc4e413ac95db74028443797970f11af617a584f7809bae7b47907",
    "seeded_62": "d1cc3a05360452d4db7b49cd4f7de02b4a64e67500e9b846cec03e71fa986f23",
    "seeded_63": "ba764c82fd1db05b15962414f434d9463185de6d3ec53d37b21833e848bb1abd",
    "seeded_64": "29d7edd4466816decc77dd39b55441043bcf0150af5eb927bad4b59be710986d",
    "seeded_65": "ba53d64509f895d3d4c9be7a25f3b35ec2223de758fb93e70f9c5dfd32f1cf84",
    "seeded_66": "2d75e9e75aa5c8c9f544c90d9dff3188bedffab9efc72022252ec337b741288b",
    "seeded_67": "f5398dc6bf9fb04738eb33e58f73c5d1eb49ecb29938be07dbc872b160c4fc26",
    "seeded_68": "696763b0e7ef26f62a89ad56ccc1f387140fa2d99fa0d6c416a7d9ccae4d82f7",
    "seeded_69": "f8e1b23e098acd43e8dd756cc3a1c196d1464002f5a4f392d1de949b952f4a9c",
    "seeded_70": "f90d005adbc7ce9fc37563cb356cb879521d4e30d49ecacec5f0890f211b0f3e",
    "seeded_71": "97ba13a0d91360be07a02e2a1ba5dcaeae14f4d94b505f44de95af240be578d0",
    "seeded_72": "ce88c2af46cbc164b95111ca78f3fc894a9d57def7b76b196a8faa34144efcc7",
    "seeded_73": "5cbb6ecf628db6dcf42d80bf2f0ce0ec1139786dbed5f21f7cacf8a31b7187d1",
    "seeded_74": "f8a4743b0d9511246ce594e5d1f50c85606f25c1467f09ef8d45fde08d41cb7d",
    "seeded_75": "01b9150a3061e941d205ca7779fced3440bae264d064a93388d248ca5becbdbc",
    "seeded_76": "805ebbeb01167568826b95bf89dde07b7dfa883ca3a2f3e026c40f084ce762fe",
    "seeded_77": "64cc45de3e8a3940252561cc86471cadd85bb2ea37024a82d8d5c8a63dd3137f",
    "seeded_78": "d28676e2ae09f8f6d0bcd70b000b163511e02db8135da438ec8ac1829fe80bee",
    "seeded_79": "7bab212464fadf027516b0ba456e63614d9dc65e150ef9cb78f80d014dd5ecca",
    "seeded_80": "24c5f879cb16e0dc7a18a2ad9899b989c560a78724e48bb0abba1fc2550e321c",
    "seeded_81": "fc37ed51208045d32e154c82063144a97cf6ca7662126a93b43bc9125475b29c",
    "seeded_82": "4ce99207fe6cbfbef2347c102890ef625e175c0c26dc54bf17ad0e2e013ed59e",
    "seeded_83": "ac9d4d222f595eefeb5e55617a0c1d262e8210a2ffa83de2006c3c0faf212e58",
    "seeded_84": "c84b4dc209e0c50e20df2828634e086d992b9f9284f7362536c83e927dabb349",
    "seeded_85": "35ff7e51acbd9859d6e31da049bd52a27e9c9c445b3c8a28af41a1ee872fb0c9",
    "seeded_86": "dcd25cff6c9575863f0a775849cedc21b293dfb02098b345d6dfb98ca1badfb7",
    "seeded_87": "bb48ae8dff82437a51c5bd979a32f9c653b7af30e672ddf92ae00a1aff57a8df",
    "seeded_88": "e567b14c47ba770e0250826511ddc2472f520c2fd4a116f6f71223375bb6310d",
    "seeded_89": "0650ac05c629996c7d8a75aa199b05e4b81c7fb85093dd1ae57bd1343e5f40e3",
    "seeded_90": "5191d8a60199ca5d2240ed2dba01c233dca1e10d355e270f2a77b75c4ecb3672",
    "seeded_91": "b724c49373f68af63447f609f1ab78712fbf9a9e279c9a14dd3b8717cd19c107",
    "seeded_92": "9c4e56d1d8bae95192810010402e8aa8e9343f030eebb600d401f69b2ef0e4fd",
    "seeded_93": "35282ab7d804fb5461b0d12c297be43296554be5712387d9f470ea94096a202a",
    "seeded_94": "6e2c08f78ebef9ab7c57ad406283374b461c6ad19317d90e9f73014988324aa4",
    "seeded_95": "34cfecc8db896c6d9ca3f496333445c8eb3c471faedb7fc8144779ded7c90c0f",
    "seeded_96": "c0b3fe89db993fb15240bf5a5be8905813ee62081dddf036840ff550bf63b0f4",
    "seeded_97": "f8c36a737d43963f3bf42b94c3b779d0948c7d5de4a839a28bf92f97bfd88a93",
    "seeded_98": "ce2b21ccaac4ff3ec82acaa62c11d035af8b90daaa9981b92d0986367c3432ba",
    "seeded_99": "f3950756eb56890c7dffdc2d92b8565a5acbcdff70ee1046950821e464a4abd0",
}


def _named_instances() -> dict[str, MixedPalletInputs]:
    named: dict[str, MixedPalletInputs] = dict(SPIKE_SIX)
    named["crush_limited"] = crush_limited()
    named["sku150_near_20k_cases"] = sku150_near_20k_cases()
    named["near_2000_pallets_low_repeat"] = near_2000_pallets_low_repeat()
    named["worst_legal_request"] = worst_legal_request()
    for i, inputs in enumerate(seeded_instances(100)):
        named[f"seeded_{i}"] = inputs
    return named


def _hash(inputs: MixedPalletInputs) -> str:
    dumped = build_mixed_pallets(inputs).model_dump_json(exclude={"meta"})
    return hashlib.sha256(dumped.encode()).hexdigest()


def test_golden_hashes_cover_every_pinned_instance() -> None:
    """Sanity: the pinned dict and the instance set stay in lockstep (a
    renamed/added/removed instance must update `GOLDEN_HASHES` too)."""
    named = _named_instances()
    assert set(named) == set(GOLDEN_HASHES)
    assert len(GOLDEN_HASHES) == 110


def test_golden_hashes_match_head() -> None:
    """R21 step 1: `build_mixed_pallets`'s wire output (everything but
    `meta`, which carries wall-clock timings) is byte-identical, by
    SHA-256, to what it was at HEAD before any S6-perf speed work --
    across every pinned instance, not just the worst-legal one the task
    exists to speed up."""
    named = _named_instances()
    mismatches = []
    for name, inputs in named.items():
        got = _hash(inputs)
        want = GOLDEN_HASHES[name]
        if got != want:
            mismatches.append(f"{name}: got {got}, want {want}")
    assert mismatches == [], "golden hash mismatch(es):\n" + "\n".join(mismatches)
