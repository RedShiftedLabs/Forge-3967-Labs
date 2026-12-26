# FORGE 3967 LABS

**Construire. Moderniser. Pérenniser.**
**Build. Modernize. Sustain.**

Un espace de collaboration ouvert consacré aux outils numériques locaux, sobres et vérifiables. Nous explorons des composants indépendants pour simplifier la vie des particuliers et des petites structures : interfaces accessibles, assistants locaux et logiciel de confiance.

An open collaboration space for small, verifiable, local-first software components. The focus is accessibility, predictable computation, and practical tooling for everyday work.

> **Sandbox only.** The initial example uses invented data. It is not a deployed product, a customer quote, or a financial service. This project has its own independent source history.

## Why contribute? / Pourquoi contribuer ?

| Area / Domaine | Help wanted / Nous recherchons |
|---|---|
| Rust & WebAssembly | An independent Rust implementation of the small example below, checked against shared synthetic vectors. |
| Elyx & UI | Accessible design-system components, a mobile-friendly budget preview and keyboard navigation. |
| Quality & security | Edge cases, strict input validation, reproducible regression tests, dependency review. |
| Docs & localization | Clear examples and documentation in French and English. |

**Open work / Missions ouvertes** (choose a topic and coordinate in its issue):

- [#1 Rust port](https://github.com/suvorovpravda/Forge-3967-Labs/issues/1), [#2 shared test vectors](https://github.com/suvorovpravda/Forge-3967-Labs/issues/2), [#6 JSON contract](https://github.com/suvorovpravda/Forge-3967-Labs/issues/6).
- [#3 accessible mobile preview](https://github.com/suvorovpravda/Forge-3967-Labs/issues/3), [#4 validation review](https://github.com/suvorovpravda/Forge-3967-Labs/issues/4).
- [#5 bilingual documentation](https://github.com/suvorovpravda/Forge-3967-Labs/issues/5), [#7 cross-platform reproduction](https://github.com/suvorovpravda/Forge-3967-Labs/issues/7).

Contributors have expressed interest in #2 and #6; please coordinate before starting overlapping work. Proposed work is not yet a merged or independently verified contribution.

**Start here:** [open issues](https://github.com/suvorovpravda/Forge-3967-Labs/issues) · [contribution guide](CONTRIBUTING.md) · [roadmap](ROADMAP.md) · [Ardoise & Associés](https://ardoise-associes.ch)

No proprietary systems, user documents, production access, credentials or real customer data are required to contribute.

## First lab: deterministic budget buckets

A small Python 3 standard-library-only model groups invented one-time and monthly costs by currency, lets unknown costs remain unknown, and calculates estimates for 1 or 3 years. Amounts are integer minor units; EUR and CHF are never added to one another. The design is deliberately independent of actual supplier or service pricing.

```sh
python3 -m unittest discover -s tests -v
python3 budget_lab.py examples/synthetic.json --years 3
```

Shared synthetic vectors for Python, Rust, and WASM live in `tests/fixtures/budget_vectors.json` and are replayed by `tests/test_budget_vectors.py` (schema coordination is tracked in [issue #6](https://github.com/suvorovpravda/Forge-3967-Labs/issues/6)).

See the [JSON contract / contrat JSON](schemas/README.md) for the input and output schemas, parsing rules and synthetic examples.

An independent native Rust implementation and CLI are in [`rust/README.md`](rust/README.md) (qualified on macOS by the contributor and independently on Linux at [PR #10](https://github.com/suvorovpravda/Forge-3967-Labs/pull/10): 28 native tests including 24 shared vectors; 28 separate CLI parity controls; Windows reproduction [#7](https://github.com/suvorovpravda/Forge-3967-Labs/issues/7) and WASM [#11](https://github.com/suvorovpravda/Forge-3967-Labs/issues/11) remain pending).

The code above is a public educational prototype, not a promise of professional readiness. Contributions should preserve the contract, provide tests, document limits and avoid assuming network access.

## Comment participer / How to help

1. Choose an issue marked `good first issue` or `help wanted`, or propose an independent improvement.
2. Fork this repository. Create a focused branch.
3. Run the tests locally and open a pull request with expected and observed results.
4. Review together before merging. Never attach private data, credentials, or unaudited third-party assets.

All original code in this repository is licensed under [MIT](LICENSE). Contributions are welcome in French and English.
