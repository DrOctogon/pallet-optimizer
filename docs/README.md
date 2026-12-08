# Docs

Everything behind the app: what each phase was meant to do, how it was built, and the research
that shaped it. Start with the [root README](../README.md) for what the app does and how to run it.

## Phases

Each phase has a **spec** (the source of truth for behaviour, with a shipped note at the top) and
an **implementation plan** (the task list it was built from, kept as a record).

| Phase | What it added | Spec | Plan | Merged |
|---|---|---|---|---|
| 1. Pallet | One case size on a pallet: solver, API, web app, projects, share links, PDF | [spec](superpowers/specs/2026-10-21-pallet-optimizer-design.md) | [plan](superpowers/plans/2026-10-21-pallet-optimizer-slice1.md) | 2026-10-22 |
| 2. Case Designer | Product → shipping case, ranked by pallet fill; case presets | [spec](superpowers/specs/2026-10-22-case-designer-design.md) | [plan](superpowers/plans/2026-10-22-case-designer.md) | 2026-10-22 |
| 3. Inner cartons and vehicles | Folding-carton inners; identical pallets in trucks and containers | [spec](superpowers/specs/2026-10-22-inner-cartons-vehicles-design.md) | [plan](superpowers/plans/2026-10-22-inner-cartons-vehicles.md) | 2026-10-27 |
| 4. Mixed pallet | Many SKUs onto as few pallets as possible, with a build list | [spec](superpowers/specs/2026-10-26-mixed-pallet-design.md) | [plan](superpowers/plans/2026-10-26-mixed-pallet.md) | 2026-10-27 |
| 4.1 Load balance | Off-centre metric and an optional max off-centre limit | [spec](superpowers/specs/2026-10-27-mixed-balance-design.md) | in the spec, §4 | 2026-10-29 |
| 6. Shipping quotes | Estimates with no account; parcel, LTL and truckload quotes from your own carrier accounts | [spec](superpowers/specs/2026-10-29-shipping-quotes-design.md) | [plan](superpowers/plans/2026-10-29-shipping-quotes.md) | 2026-12-08 (`v0.6.0`) |

Phase 5 (accounts, organisations, billing, hosting) is planned but not specced yet; see
*Roadmap* in the root README.

## Spec reviews

Each spec was reviewed by independent architect, product and solver (or maths) reviewers
before it was built. Findings and their triage live in [`superpowers/specs/reviews/`](superpowers/specs/reviews/):

- Phase 1: `architect-review.md`, `architect-review-2.md`, `product-review.md`, `solver-review.md`
- Phase 2: `p2-*-review.md` · Phase 3: `p3-*-review.md` · Phase 6: `p6-*-review.md`
- Phase 4's reviews were kept with its working notes, outside the repo.

## Wire contracts

[`contract/`](contract/) holds one example request and response per API endpoint and schema
version (`solve` v1, `case-design` v2–v3, `vehicle-load` v1, `mixed-pallet` v4, and the v1
shipping estimate, parcel quote and freight quote). They are generated, not hand-written:

```sh
env -u PYTHONPATH uv run python scripts/gen_contract.py          # regenerate
env -u PYTHONPATH uv run python scripts/gen_contract.py --check  # verify they match the code
```

API tests and web contract tests both read these files, so the two sides can't drift apart.

## Research

[`research/`](research/) holds the background notes written before each phase: feature surveys,
algorithm options, integration seams and feasibility spikes. They are clean-room notes in our own
words, kept as a record of why things were built the way they were.

| Folder | For |
|---|---|
| top level | Phase 1: feature digest and the two solver spikes (`spike_layer.py`, `spike_exact.py`) |
| [`phase2/`](research/phase2/) | Case Designer |
| [`inner-vehicles/`](research/inner-vehicles/) | Inner cartons and vehicles |
| [`mixed-sku/`](research/mixed-sku/) | Mixed pallet, including the layer-builder spike |
| [`shipping-quotes/`](research/shipping-quotes/) | Carrier APIs, 2026 shipping rules, wire contracts, and the USPS OpenAPI files |

## Images

[`images/`](images/) holds the README screenshots. They were taken from a local run with the
fake test carrier, so the prices in `freight-quotes.png` are test values, not real rates.
