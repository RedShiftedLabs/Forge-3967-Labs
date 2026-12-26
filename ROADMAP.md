# Public roadmap / Feuille de route

- [x] Independent synthetic budget example, local Python unit tests, MIT license, contributor guide.
- [ ] Public JSON schema and strict parser contract ([#6](https://github.com/suvorovpravda/Forge-3967-Labs/issues/6)).
- [x] Shared synthetic test vectors (`tests/fixtures/budget_vectors.json`) and Python runner ([#2](https://github.com/suvorovpravda/Forge-3967-Labs/issues/2)).
- [ ] Rust implementation using the same synthetic test vectors and bounded integer arithmetic ([`rust/README.md`](rust/README.md), [#1](https://github.com/suvorovpravda/Forge-3967-Labs/issues/1)): qualified locally on macOS; independent Linux/Windows reproduction ([#7](https://github.com/suvorovpravda/Forge-3967-Labs/issues/7)) and future WASM pending.
- [ ] WASM binding parity with the public reference; no network and deterministic outputs.
- [ ] Optional standalone accessible mobile interface: Elyx tokens, keyboard navigation, explicit currency labels.
- [ ] Boundary and negative test bank: invalid values, unknown cost, mixed currencies, and precision.
- [ ] French/English docs, reproducible setup and accessibility notes.
- [ ] Independent Windows, macOS and Linux reproduction ([#7](https://github.com/suvorovpravda/Forge-3967-Labs/issues/7)).

No deadlines or production promises are implied. All data in this public lab are synthetic.
