"""Criterion 1 identity harness for task S9 (load-balance, spec B1-B7).

Spec criterion 1: "No limit is the identity. For all 110 golden
instances, the result with the three new fields removed hashes exactly
to the Phase 4 golden hash at `736e7b3`."

This is deliberately a *separate* pinned dict from
`test_mixed_golden_hashes.py`'s own `GOLDEN_HASHES` -- that file's dict
is re-pinned by this same task to the new *full* hash (including the
three new wire fields, which is the right regression target going
forward), so it cannot also serve as "the Phase 4 golden hash" criterion
1 asks for. `PHASE4_STRIPPED_HASHES` below is a frozen copy of exactly
what `GOLDEN_HASHES` was before this task touched anything (commit
`736e7b3`, i.e. the current HEAD before any S9 code change -- the
design doc commit `6947d48` that preceded this task changed no code).
Stripping the three new fields (`summary.max_cog_offset_mm`,
`builds[].cog_offset_mm`, `builds[].cog_within_limit`) from a *fresh*
build and hashing what's left must still match that frozen copy, for
every instance, with no limit set anywhere (every pinned instance's
`constraints.max_cog_offset_mm` is `None`, the spec B2 default) -- this
is what proves B1-B7 changed nothing observable about Phase 4 behaviour
when the new constraint is absent, and it is written to keep passing
even after a later, unrelated task re-pins `test_mixed_golden_hashes.py`
again for its own reasons.
"""

import hashlib
import sys
from pathlib import Path

from palletopt_solver.mixed.build import build_mixed_pallets
from palletopt_solver.mixed.models import MixedPalletInputs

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

# Frozen copy of `test_mixed_golden_hashes.GOLDEN_HASHES` exactly as it
# stood at commit `736e7b3` (HEAD before this task's first code edit) --
# see the module docstring for why this must never be re-pinned to track
# `GOLDEN_HASHES`'s own future changes.
PHASE4_STRIPPED_HASHES: dict[str, str] = {
    "random_8": "e34f8bb025feef69acd50b5eb58e697de670a330ed0b9a7fddb72085744190fc",
    "random_20": "7dfd34976cf92bb4fcd9560b4aca2f9a0a6bbdcc3daaa28a1572e15af29b3b69",
    "random_40": "b9c70241e13ae426b2da01ce07fa20620113f63d1124973d1847b0d36f63bc88",
    "random_60": "a5b85c692dbc650a3e5653657d3819e5c65aebd323602863901a223e30e04a6d",
    "warehouse_12": "4757ef482ac21c8aaf0c4b82fe00dea2d08ae989a9c30434b32dd66fae660405",
    "many_small_50": "f665a0fc6a70c1dfb14401a18a1c62ca35ed55abada511e21bc703a99d182b87",
    "crush_limited": "775ca2362572e82e70e99e0840bfbe24b85d0c4b6cf2ad05d715a7183e7e2fcb",
    "sku150_near_20k_cases": "2e41ccf646299c09437c99c9eda9ac99befebb4ef68ac15bb779c00477e32196",
    "near_2000_pallets_low_repeat": "9de954318477255036da1b09294e4171df545ed34b2ae39b2177d0f9a6e1ea09",
    "worst_legal_request": "0abb0e14b3273a534b483edad5598cd5a7d8bba8452581a428d716f362f6ee0a",
    "seeded_0": "492b5da5cbecde97bfb700451e5d6f116330c6edaa91938a728513ed85ec163a",
    "seeded_1": "bdea48c6a6744dea00798c0bcfce6bb626a46f81bbc35d965be5b3d947e7c5c2",
    "seeded_2": "f795369fd008328f2f7e64db65771c3519579efe159bcc9579271a0cc0a11bfd",
    "seeded_3": "1835ce3c09a265b41aa8ea540f10d8c822ba081d566bedbb09e792a0a7014c75",
    "seeded_4": "1fa7195644483d72ff0b96f2a55e98a7a2dc38d48a2ccfb1e8149d0730c39b43",
    "seeded_5": "ff75fad2719e18a31ff178affc678336601dc219e0517d6ee2434a41e4c2ab25",
    "seeded_6": "45c2130ed2bd0a60c13089c0827ccda814fff711698e26d31f29a66ae8057f68",
    "seeded_7": "fe183e4bbee17101c3fb43ccab211bbe9f3c42c5548b33fc002a97bffa88d7db",
    "seeded_8": "8ecbf1cecd5b7f214794f3552c62050eccb3cd238fbc1bb3b6d6456130012693",
    "seeded_9": "03dbb1e8d6aa8cf9b6138bebaa05a02d084bc7b03d6a22094362154cb95078b4",
    "seeded_10": "dcca42858d7b544d01d1dc86919a0bce070abff242169c9d38406b927444a97f",
    "seeded_11": "44aff23e42b19a5e140f7ea2d2635bc44df959dc637383bd84eaa7e63d36c6fa",
    "seeded_12": "64de3baae2a43bd015c89be8da7c33f369ba1b29db7c6c20610b7776ca9f5b56",
    "seeded_13": "8687b267a0ab83cdf21a9f920172dd8207885a53a480d440f9bd215141125f5b",
    "seeded_14": "74262d6031b38d30b6ea60294c1feae0218094b2c8194d3afdb15f7316d7682b",
    "seeded_15": "bf5265774d0a4339e9128c507470a4f02dcdab6654396da97ac42baac57182f5",
    "seeded_16": "29340bf9c6e40133a5d2e0cfeb1cec6da2259f919891464e227d926842580003",
    "seeded_17": "53aa9b6296cb5e9f86e59c94013c93c7cff9a334ce084641638b42f08d121894",
    "seeded_18": "e41698d5258c10ca9163e274ae9cd0e1418196fe752d64631cb28d5035cc7c15",
    "seeded_19": "7391d58bbf2bf12029b73b5261e68eb62f7f535bc2faf8b48b74ad316412f9f9",
    "seeded_20": "2e9edd9f15f8641d1b063047dc21b152ae29a6ea880701119b6050f4a06f2938",
    "seeded_21": "d0a2ed9fc974eefb4e01983a8f8b9459414eefdd5f53acc7c919d08cc2456778",
    "seeded_22": "61e09fc4612abcb7e639c653056f04e0bd37e8655609ac07f7be5ec62d2c6712",
    "seeded_23": "e7102e984fc8bb8e445ac5281714c17cc6a839cb8a760d73fe660b169461786c",
    "seeded_24": "b59aeef9088eadf896a7e18188f740f8f76f9512d32a443471f0609ed083d28b",
    "seeded_25": "3a9b2e718c34aed6a35953208933b819535a4c97629d8498332e1099362026b1",
    "seeded_26": "86352ee3289939672e60b24e2d42dd813e5832ae298c8219e347989af211bef5",
    "seeded_27": "aa4f5a4ad032751b0eaff8e23a47e7a8936ec946761fa41b72bd4fba26741cf7",
    "seeded_28": "e894438360264a4f0882de22f85ec2f0238ae3adedcb673790cb00f05f1ab26f",
    "seeded_29": "25d9b6e9b9c01358125802ddc2b147e32617f3d108f6eb78992f1c2254a748e0",
    "seeded_30": "74995fe61c00839305391977e4ead5780ba8ec995e744a7833de562fba2b6cc6",
    "seeded_31": "8f5233e38346b86e76413b9a6b867bfe751fd0023423850668d9a7a872e054ea",
    "seeded_32": "28f7fe4a5dd9f51234d7b8fcb8d98eb9ffeda85a162b19d99d737481743e227f",
    "seeded_33": "9f3f23bc452bb7739d98d366b68b6f14e30500ef0e3b93d26d89c5fb14c5950b",
    "seeded_34": "c38fe9bf099d7e5a744af144909ae369ea6e546ba94283709f94f09728449c22",
    "seeded_35": "31d67458bd0643a322b2f69b35dec7915b92fa440493ba79590002648626ed07",
    "seeded_36": "8f684c02bdb939b54d46759abc593b25f4f196008db553c9ef43a091c61723c2",
    "seeded_37": "1da10e1819adc93c296c41b105d814b1503c3cc75183bf4e6639876bb58ab35e",
    "seeded_38": "31c237390156889cd455e162367631fc6af34f68cf7d28896ce2eaf1e121252c",
    "seeded_39": "f7fdf5f015e9b7768e07ff1a267af49089e4ed5d5c2c38ccc8950fcfe36f2926",
    "seeded_40": "8121393916c003dea77579bcd7ab771a8d8a0c71b118e4f1ac85c227e199ebc3",
    "seeded_41": "ca9d96979563edcc0bf053ca648b70e28380d79c93f0241f3f73189268acf9ca",
    "seeded_42": "5a0934e44b8939366587edf3d6d076c8fb5aef27149e4d53a53323b48b37b18a",
    "seeded_43": "80af208f61f444166abde24cc009284f2b21728d363e9b75a1fa41485b335cd6",
    "seeded_44": "bbf403725aa0cce47b9b0c37e5d71f7602d960e03f89f40904941be177536e6a",
    "seeded_45": "5c7235895184fcb55e7e705826c7576c817c4474cf37ed8795803bec6edfe93a",
    "seeded_46": "fd60eaede611db1d74d03c063e2eb1f03fe2cada366f218ae6bdc473d2d75a3a",
    "seeded_47": "7682b053f83f0cf4445596141106c30c0c3a17da2a01262d3702977c9516ccbb",
    "seeded_48": "c8b26cbfa6a3f67afa596e0a97dbe1c74adc9c931bd60aef53975ec2ab498d9b",
    "seeded_49": "e1d86f87f593e17fb5b3fa02cff0b7e24f87b019c6613734b63d7508e240d6c6",
    "seeded_50": "50bb89f534d83c524d6377a6e8374dfa86e4484b800c6e79481e28de2ff0f130",
    "seeded_51": "371204a89e4d0f3dddbc70b64749b5da2ecf6d794898c31ae0815f6f27fbc9af",
    "seeded_52": "95e54ec2161d9de3a446366c90e6f56df95c5bd01b315bf486e1ac1a160413bf",
    "seeded_53": "478aebb01740fa309d1ee6d1eefa66ed31179961b4f436933f949831a1d29ddc",
    "seeded_54": "7c5d0504e1a0e5134ba1ef02efe8d68b59a6e94ff9c91cc55004852987cf7938",
    "seeded_55": "a6e7f5d7615878b79978344cefd39d7b6df999db500ebad72b963a5ba2c4a815",
    "seeded_56": "995be2bad5772cdc451f00e63f45bdb6590509a65508ee2b31bc2f4e0b8a34c5",
    "seeded_57": "a59bbf0eec2abcaca18056a457fedc081ca4a876a8b8d43fa267b31c6bae5fbe",
    "seeded_58": "e54f8316dfd5fa266a24a0991bd172e68d6761b92e8d07084685d12aa4d23986",
    "seeded_59": "8d650fd9a2a322f9876f312860fb65004085c54960eabba1803cde5f491dcb25",
    "seeded_60": "b6492796104f86b4282465c7668e4fc7f825b54e7b4f7736f9a407dc492b0e74",
    "seeded_61": "2d99854d9ea3b9ba3659c9d56b133d0e03338d19976f91279fdcb7b03e52a86b",
    "seeded_62": "c97372b9849e2b3e2935adb0d75b16dd970d7de391d907a40fdbd2ca75b3416b",
    "seeded_63": "b7dc71a32dfcb85b8619478387cfe9502f0bd8bdd706d9a234ea77239a7100d6",
    "seeded_64": "7aa22e35d81104e53eb282fdba9e4a2e65ac00519624f3ab20c9abdabdc51c31",
    "seeded_65": "341c6f5326e073a5218f967e5806c468f93a742c1ab9bce425ea7a923c62b03f",
    "seeded_66": "8d076ee0393506e47ef9d54c33d62553e869221a359099f3c24df557203110c8",
    "seeded_67": "0b60b43db2d35bb1ae63e6ff4579fb2b24b551293302893a662b6849767bb9ea",
    "seeded_68": "187ea5b37f1e20c2e9488af586e1e3694f4cea8cff337b276150a5390716e431",
    "seeded_69": "f8a9d9fd61575f4240f840ef30064a042e2f3c71c19e7e56b4564d291e664274",
    "seeded_70": "2c5249542e9cc6274c08693c86b5679b8709687728f4ec96ebeee8fe0b639d6d",
    "seeded_71": "9df5658880bec765f9f225ae27eb425f976d579c51b40e20348c51db80674c9f",
    "seeded_72": "1dacd5a1d0780654236a5507e79180c5d353183c80da9464fb8934246fb696bf",
    "seeded_73": "570d09864639c350153355a81b70985ec57336b937473c0bfacc66b0feb4af36",
    "seeded_74": "a63098c35f9900f5121acb85e924b009a969da824fd5e5ffa3efe9bb6aaaf35e",
    "seeded_75": "e42d1a116f3c8d9b708cd555c2b4ea9e185235e4b6fc3b29cb287305c24ae409",
    "seeded_76": "dc53b1c77200516e2dfb3a8a12fcfa010012ab2f68ad877f49b1b9cef2dc0d9a",
    "seeded_77": "6451759286540c45c6b312ed72a26838bef0063efe8432215915aaca880add11",
    "seeded_78": "cda3c349558c54cee5a66f8746231728389d628e911c0e24844fdb6314e988bd",
    "seeded_79": "9d211a0ff4947798d85a0b6a62ad31095ebf46aa4fb1278eb85f3dceb66d87ee",
    "seeded_80": "f0097749c70698a11e18d6586bac8711a35f47794d6c171671290c3d84b99328",
    "seeded_81": "c6d50655e3c896e8654d2253db2e509722a5d7b9972500f9aad8555b924a1a19",
    "seeded_82": "b5a1664376e242df668856e4532397646718b2cd0710a5120ef9c17c7b509580",
    "seeded_83": "32004afb2c21fc6d1309be9581c73ba33f5c5228f8d4eee942e1d98b264cfa07",
    "seeded_84": "e87984c7c91a4c4366c1bca6e89a5c6165de59047b22a780e3f3508bf4f0324f",
    "seeded_85": "2d662c3c8373576c7c6e270ce17279861dbabf4c35c7e8c2a169751845a1892a",
    "seeded_86": "7229f9372d5bdac6822e3160bc91d47cd752fa9e9bbe5613789a9be09d639d9f",
    "seeded_87": "38a22c33c5502869ff47c241870d1734adf0e79b077cb8df84763f118bbc877b",
    "seeded_88": "03752e96dc763c7a908a7a35f351672c246de3fea3e8e0d8705992bb1d9eb1e8",
    "seeded_89": "86259659190d34c31c333f008294cacf5bab28a5c2bc840f1b08ec3bad944403",
    "seeded_90": "38990571320c7c1f6cf907defeeae994f9086caf3415e6f7a2ce3c331bb1af7c",
    "seeded_91": "38b007ec7915ba00b51cb3cab61d802d1862b9983cb4840293923b378ef54104",
    "seeded_92": "cb0bfbf3cc38963de4267137dd7c4ed8aeeff96fbb6098949c489b8c9c662778",
    "seeded_93": "ac0e2fc547372b582611ab1f1ed94f7e630fdd520d563243542030748d697475",
    "seeded_94": "b05e955cecc27884de1d161638bb820045cb4e23145d7cfa7e8a9dc4c2cc06e1",
    "seeded_95": "54a5bd9f071bc511c2762b5d3d0fc239c126df558a4d16737b2e922823b5414f",
    "seeded_96": "abad48a66be5daa616cc2dfe24846e0d6b36a0bcd4cd87af5d7015cd094a8f19",
    "seeded_97": "0034cfd2b85d5b86477e3f650151de599c13252b454ec649f0b320c6a0105c8a",
    "seeded_98": "5d4f33c8b6497999996a57d79468e5d38dfb2aef3761ec04c02206d3e10cd98d",
    "seeded_99": "8f72575b67094fbdc5a9474feedc9fe76ebf602d179990f62ef087ad7f15d321",
}

# What's stripped before hashing, on top of `meta` (wall-clock, already
# excluded by the pre-S9 test): the three new wire fields this task
# adds (spec criterion 1's own wording), nested through pydantic's
# `exclude` mapping (`__all__` applies to every list element).
_STRIPPED_EXCLUDE = {
    "meta": True,
    "summary": {"max_cog_offset_mm"},
    "builds": {"__all__": {"cog_offset_mm", "cog_within_limit"}},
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


def _stripped_hash(inputs: MixedPalletInputs) -> str:
    dumped = build_mixed_pallets(inputs).model_dump_json(exclude=_STRIPPED_EXCLUDE)
    return hashlib.sha256(dumped.encode()).hexdigest()


def test_stripped_hashes_cover_every_pinned_instance() -> None:
    named = _named_instances()
    assert set(named) == set(PHASE4_STRIPPED_HASHES)
    assert len(PHASE4_STRIPPED_HASHES) == 110


def test_every_instance_has_no_cog_limit_set() -> None:
    """Sanity for criterion 1's own premise: none of these pinned
    instances sets `constraints.max_cog_offset_mm` (the spec B2
    default), so B1-B7 must change nothing about their output."""
    for name, inputs in _named_instances().items():
        assert inputs.constraints.max_cog_offset_mm is None, name


def test_criterion_1_no_limit_is_the_identity() -> None:
    """Criterion 1: stripping the three new fields from a fresh build
    (no limit set) reproduces the exact Phase 4 hash, for all 110 golden
    instances."""
    named = _named_instances()
    mismatches = []
    for name, inputs in named.items():
        got = _stripped_hash(inputs)
        want = PHASE4_STRIPPED_HASHES[name]
        if got != want:
            mismatches.append(f"{name}: got {got}, want {want}")
    assert mismatches == [], "criterion-1 identity mismatch(es):\n" + "\n".join(mismatches)
