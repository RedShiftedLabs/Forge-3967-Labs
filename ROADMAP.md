# Public roadmap / Feuille de route

- [x] Independent synthetic budget example, local Python unit tests, MIT license, contributor guide.
- [x] Public JSON schema and strict parser contract ([#6](https://github.com/suvorovpravda/Forge-3967-Labs/issues/6)).
- [x] Shared synthetic test vectors (`tests/fixtures/budget_vectors.json`) and Python runner ([#2](https://github.com/suvorovpravda/Forge-3967-Labs/issues/2)).
- [x] Rust implementation using the same synthetic test vectors and bounded integer arithmetic ([`rust/README.md`](rust/README.md), [#1](https://github.com/suvorovpravda/Forge-3967-Labs/issues/1)): contributor macOS and independent Linux qualification completed; Windows reproduction ([#7](https://github.com/suvorovpravda/Forge-3967-Labs/issues/7)) pending.
- [ ] WASM binding parity with the public reference; no network and deterministic outputs ([#11](https://github.com/suvorovpravda/Forge-3967-Labs/issues/11)).
- [ ] Optional standalone accessible mobile interface: Elyx tokens, keyboard navigation, explicit currency labels.
- [x] Version 1 raw Python CLI conformance bank: 26 synthetic byte cases, deterministic JSON reporting, independently checked with 11 mutations ([PR #12](https://github.com/suvorovpravda/Forge-3967-Labs/pull/12)).
- [ ] Seeded independent oracle and reusable CLI adapter/report contract for #4; Rust/WASM parity on shared corpus only after actual execution.
- [ ] French/English docs, reproducible setup and accessibility notes.
- [ ] Independent Windows and macOS reproduction; Linux verified ([#7](https://github.com/suvorovpravda/Forge-3967-Labs/issues/7)).

No deadlines or production promises are implied. All data in this public lab are synthetic.
