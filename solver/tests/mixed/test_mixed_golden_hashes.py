"""Golden identity test for the mixed-pallet solver (task S6-perf, R21
step 1): pins `build_mixed_pallets(...).model_dump_json(exclude={"meta"})`
SHA-256 for a fixed set of instances, measured at HEAD (commit f1ca50c,
before any S6-perf speed work). Every S6-perf commit re-runs this test;
every hash must still match -- R21's optimisations ("cache flush-overlap
pair lists ... reuse the top-of-stack crush loads ... run the portfolio's
5 plans concurrently") are explicitly required to change *only* how fast
`build_mixed_pallets` computes its result, never the result itself.
`meta` is excluded because it carries `timings_ms` (wall-clock, expected
to change) and `plans_tried`/`plan` selection is already covered by the
hash of the rest of the payload (the selected plan's pallets are what
`result.builds` etc. are built from).

Covers (R21): the spec criterion 7 six-instance set (`SPIKE_SIX`), the
S-I3 crush-limited instance, the two named §4.4 stress instances
(150-SKU near-cap, near-2,000-pallet low-repeat), the worst legal
request (`many_small_150(5, [100, 110, 120])`, the instance this whole
task exists to speed up), and 100 instances from the S5 property-test
generator (`mixed.instances.seeded_instances`) for broad coverage beyond
the bench set's own shapes.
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

# Hashes recorded at HEAD (f1ca50c, M-bench's committed instances/limits,
# before any S6-perf code change) via
# `build_mixed_pallets(inputs).model_dump_json(exclude={"meta"})` ->
# `hashlib.sha256(...).hexdigest()`. See task-S6-perf-report.md for the
# exact script and timings.
GOLDEN_HASHES: dict[str, str] = {
    "random_8": "3da80b33940ef9561c34e3036e5bf4c07cd46fa5c0109547d8f0a82fcc10669a",
    "random_20": "7dfd34976cf92bb4fcd9560b4aca2f9a0a6bbdcc3daaa28a1572e15af29b3b69",
    "random_40": "124b8b92ae63ba933232615cfd0305fbd0539ee76e89dd40d11de82e5064ad08",
    "random_60": "dcaeaea0b9a89063fba129962c3e4bb7694d76a14d26f6d25076e2caeb7df79f",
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
    "seeded_5": "f9a2b05dff2f7dc32bf7e59c9a7256a82237e8481abd756b2ff377552b21fc09",
    "seeded_6": "dfe91e80551361f81793f0c9ad712976c322d2d71f8696c89bb3c4d7cf178b3a",
    "seeded_7": "fe183e4bbee17101c3fb43ccab211bbe9f3c42c5548b33fc002a97bffa88d7db",
    "seeded_8": "8ecbf1cecd5b7f214794f3552c62050eccb3cd238fbc1bb3b6d6456130012693",
    "seeded_9": "af0e7d11e1212e5aa3bf377e9785d987bb423d03bf36035d46194e0c95c69809",
    "seeded_10": "dcca42858d7b544d01d1dc86919a0bce070abff242169c9d38406b927444a97f",
    "seeded_11": "44aff23e42b19a5e140f7ea2d2635bc44df959dc637383bd84eaa7e63d36c6fa",
    "seeded_12": "b6cce584ec11170f61cdb860752f8f42dcbfc78d48c0784a28b63ee796c3cd95",
    "seeded_13": "8687b267a0ab83cdf21a9f920172dd8207885a53a480d440f9bd215141125f5b",
    "seeded_14": "74262d6031b38d30b6ea60294c1feae0218094b2c8194d3afdb15f7316d7682b",
    "seeded_15": "bf5265774d0a4339e9128c507470a4f02dcdab6654396da97ac42baac57182f5",
    "seeded_16": "29340bf9c6e40133a5d2e0cfeb1cec6da2259f919891464e227d926842580003",
    "seeded_17": "53aa9b6296cb5e9f86e59c94013c93c7cff9a334ce084641638b42f08d121894",
    "seeded_18": "e41698d5258c10ca9163e274ae9cd0e1418196fe752d64631cb28d5035cc7c15",
    "seeded_19": "ffbd014ba01bb888a88d6d39f429cba87e548c21ea75fdf7307ea9e158c72689",
    "seeded_20": "2e9edd9f15f8641d1b063047dc21b152ae29a6ea880701119b6050f4a06f2938",
    "seeded_21": "d0a2ed9fc974eefb4e01983a8f8b9459414eefdd5f53acc7c919d08cc2456778",
    "seeded_22": "61e09fc4612abcb7e639c653056f04e0bd37e8655609ac07f7be5ec62d2c6712",
    "seeded_23": "e7102e984fc8bb8e445ac5281714c17cc6a839cb8a760d73fe660b169461786c",
    "seeded_24": "2b3bf90b738d691d9da1ca3ed37f35bf9e4de94ba182dffdef2217c22d5b1a33",
    "seeded_25": "3a9b2e718c34aed6a35953208933b819535a4c97629d8498332e1099362026b1",
    "seeded_26": "b32586c686ed290db7f03388a7d09352685afd1487508e7a5655f43a544750bd",
    "seeded_27": "09b27c6b635a629749e04cbed6ccb61f0571490dcc06f4e6246b799dc23b5126",
    "seeded_28": "e894438360264a4f0882de22f85ec2f0238ae3adedcb673790cb00f05f1ab26f",
    "seeded_29": "94622ed7706f1ca049f48b3b59f0adbd6c0477b9cdccf3ec6ad92bcf70c9186f",
    "seeded_30": "74995fe61c00839305391977e4ead5780ba8ec995e744a7833de562fba2b6cc6",
    "seeded_31": "8f5233e38346b86e76413b9a6b867bfe751fd0023423850668d9a7a872e054ea",
    "seeded_32": "28f7fe4a5dd9f51234d7b8fcb8d98eb9ffeda85a162b19d99d737481743e227f",
    "seeded_33": "9f3f23bc452bb7739d98d366b68b6f14e30500ef0e3b93d26d89c5fb14c5950b",
    "seeded_34": "364e4d0fd20ae4cd6e1d21b69ec71d185583be0fac14c88d274826defe644a12",
    "seeded_35": "31d67458bd0643a322b2f69b35dec7915b92fa440493ba79590002648626ed07",
    "seeded_36": "8f684c02bdb939b54d46759abc593b25f4f196008db553c9ef43a091c61723c2",
    "seeded_37": "1da10e1819adc93c296c41b105d814b1503c3cc75183bf4e6639876bb58ab35e",
    "seeded_38": "ea994d8237d4618631f0d77b4fc75a282bffb0bdf75156534bede3646ba26ff7",
    "seeded_39": "f7fdf5f015e9b7768e07ff1a267af49089e4ed5d5c2c38ccc8950fcfe36f2926",
    "seeded_40": "d68804db067d1773d749b47db71496637a396b5e27bf81727307b9e2a479ff60",
    "seeded_41": "ca9d96979563edcc0bf053ca648b70e28380d79c93f0241f3f73189268acf9ca",
    "seeded_42": "583e72f3f5c2e280fb10f3685104a128948529980a0acc91e3d7314d4229bf98",
    "seeded_43": "80af208f61f444166abde24cc009284f2b21728d363e9b75a1fa41485b335cd6",
    "seeded_44": "bbf403725aa0cce47b9b0c37e5d71f7602d960e03f89f40904941be177536e6a",
    "seeded_45": "38e9e93bc0b87a79c66438db898bd77fdd53a20598e25f2d1d884af96a7f4f05",
    "seeded_46": "fd60eaede611db1d74d03c063e2eb1f03fe2cada366f218ae6bdc473d2d75a3a",
    "seeded_47": "7682b053f83f0cf4445596141106c30c0c3a17da2a01262d3702977c9516ccbb",
    "seeded_48": "e092c7ec1d261c60d243cf2f20a8558bc6c9c7bdf8763eae52e28ff7b6f4f4d2",
    "seeded_49": "e1d86f87f593e17fb5b3fa02cff0b7e24f87b019c6613734b63d7508e240d6c6",
    "seeded_50": "50bb89f534d83c524d6377a6e8374dfa86e4484b800c6e79481e28de2ff0f130",
    "seeded_51": "371204a89e4d0f3dddbc70b64749b5da2ecf6d794898c31ae0815f6f27fbc9af",
    "seeded_52": "a9c0b76cc734fdc560e12486cf06deb9e36b4dea3560156289543d640e9695cc",
    "seeded_53": "478aebb01740fa309d1ee6d1eefa66ed31179961b4f436933f949831a1d29ddc",
    "seeded_54": "7c5d0504e1a0e5134ba1ef02efe8d68b59a6e94ff9c91cc55004852987cf7938",
    "seeded_55": "a6e7f5d7615878b79978344cefd39d7b6df999db500ebad72b963a5ba2c4a815",
    "seeded_56": "995be2bad5772cdc451f00e63f45bdb6590509a65508ee2b31bc2f4e0b8a34c5",
    "seeded_57": "a59bbf0eec2abcaca18056a457fedc081ca4a876a8b8d43fa267b31c6bae5fbe",
    "seeded_58": "3f854777dec05377db911fd24f67a789d9e9945453a197570146f29fb8815933",
    "seeded_59": "8d650fd9a2a322f9876f312860fb65004085c54960eabba1803cde5f491dcb25",
    "seeded_60": "3d59eecf5cddc645aaadb4e42c8f199b79d5671081a58f5495c67b4e28facc61",
    "seeded_61": "2d99854d9ea3b9ba3659c9d56b133d0e03338d19976f91279fdcb7b03e52a86b",
    "seeded_62": "adb58db08f33fbd61a8ffa48c27a7db7465f6d2231d1b3e4c99ef575a4393e75",
    "seeded_63": "f7febb0d787a2564f5a01dd91daca606d36d7833da8013e26e6cce4d4760c993",
    "seeded_64": "7aa22e35d81104e53eb282fdba9e4a2e65ac00519624f3ab20c9abdabdc51c31",
    "seeded_65": "341c6f5326e073a5218f967e5806c468f93a742c1ab9bce425ea7a923c62b03f",
    "seeded_66": "8d076ee0393506e47ef9d54c33d62553e869221a359099f3c24df557203110c8",
    "seeded_67": "0b60b43db2d35bb1ae63e6ff4579fb2b24b551293302893a662b6849767bb9ea",
    "seeded_68": "dcb670302b43c68354764361860e41da9ef576c0e0d0eb297defd1f6fdc1d491",
    "seeded_69": "cb1f91984f463d9794c54404b94569e334b26126dd81cb8e946007c0922b0e5c",
    "seeded_70": "2c5249542e9cc6274c08693c86b5679b8709687728f4ec96ebeee8fe0b639d6d",
    "seeded_71": "101dc39b42e83159f93fa2d4438f75ea1760aa466262398b560e806edf992e37",
    "seeded_72": "1dacd5a1d0780654236a5507e79180c5d353183c80da9464fb8934246fb696bf",
    "seeded_73": "570d09864639c350153355a81b70985ec57336b937473c0bfacc66b0feb4af36",
    "seeded_74": "0e94faa7b3463faf2e666c2bc0beb38dcbabb72ee760c232109e03c143a6e084",
    "seeded_75": "bf1c1b960b67922963ad49458791db4fb6f04d8f13c20b5b7f6712480502a4a8",
    "seeded_76": "dc53b1c77200516e2dfb3a8a12fcfa010012ab2f68ad877f49b1b9cef2dc0d9a",
    "seeded_77": "6451759286540c45c6b312ed72a26838bef0063efe8432215915aaca880add11",
    "seeded_78": "cda3c349558c54cee5a66f8746231728389d628e911c0e24844fdb6314e988bd",
    "seeded_79": "9d211a0ff4947798d85a0b6a62ad31095ebf46aa4fb1278eb85f3dceb66d87ee",
    "seeded_80": "f0097749c70698a11e18d6586bac8711a35f47794d6c171671290c3d84b99328",
    "seeded_81": "3061d04d782a8939c1f557cc1dd8180a9feb448ff06c566d0ed21cdf929eec47",
    "seeded_82": "b5a1664376e242df668856e4532397646718b2cd0710a5120ef9c17c7b509580",
    "seeded_83": "32004afb2c21fc6d1309be9581c73ba33f5c5228f8d4eee942e1d98b264cfa07",
    "seeded_84": "b2a3734b833a277113d37d3c0236393f7d631313292d6b84ccf0d7be6bb37e11",
    "seeded_85": "2d662c3c8373576c7c6e270ce17279861dbabf4c35c7e8c2a169751845a1892a",
    "seeded_86": "7229f9372d5bdac6822e3160bc91d47cd752fa9e9bbe5613789a9be09d639d9f",
    "seeded_87": "38a22c33c5502869ff47c241870d1734adf0e79b077cb8df84763f118bbc877b",
    "seeded_88": "1d0e791dbcc1a6d77b2b827f91222e4e62a153e90694f974acb8c8dad4607ab1",
    "seeded_89": "86259659190d34c31c333f008294cacf5bab28a5c2bc840f1b08ec3bad944403",
    "seeded_90": "38990571320c7c1f6cf907defeeae994f9086caf3415e6f7a2ce3c331bb1af7c",
    "seeded_91": "38b007ec7915ba00b51cb3cab61d802d1862b9983cb4840293923b378ef54104",
    "seeded_92": "cb0bfbf3cc38963de4267137dd7c4ed8aeeff96fbb6098949c489b8c9c662778",
    "seeded_93": "ac0e2fc547372b582611ab1f1ed94f7e630fdd520d563243542030748d697475",
    "seeded_94": "2c64484b13253392a6dc8780163f042379f31f66cee97d17e7084658633ba5d2",
    "seeded_95": "54a5bd9f071bc511c2762b5d3d0fc239c126df558a4d16737b2e922823b5414f",
    "seeded_96": "abad48a66be5daa616cc2dfe24846e0d6b36a0bcd4cd87af5d7015cd094a8f19",
    "seeded_97": "0034cfd2b85d5b86477e3f650151de599c13252b454ec649f0b320c6a0105c8a",
    "seeded_98": "78d7901f7438208149b005e776b994ce0919aeb27fe70f30320fd3f858c7a8f5",
    "seeded_99": "8f72575b67094fbdc5a9474feedc9fe76ebf602d179990f62ef087ad7f15d321",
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
