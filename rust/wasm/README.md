# Offline budget binding

This optional Cargo example builds a standalone cdylib. It shares the native
`budget_lab::estimate_json` parser and engine. The MIT license and existing
[dependency inventory](../DEPENDENCIES.md) apply. No additional crates, npm
packages, wasm-bindgen, wasm-pack or generated glue. Cargo.lock pins the graph,
including serde 1.0.230 and serde_json 1.0.157.

## Reproduce from the repository root

Use Rust and Cargo 1.101.0, wasm32-unknown-unknown, Node 26.8.1 and Python
3.15.2. Provision the toolchain, target and Cargo cache before going offline.
For the usual prebuilt target, provision with
`rustup target add --toolchain 1.101.0 wasm32-unknown-unknown`.
The test runner uses Node's JSON source context and JSON.rawJSON to preserve
integral floats such as 1.0 in decoded fixtures.

```sh
set -eu
python3 -m unittest discover -s tests -v
(
  cd rust
  cargo fmt --check
  cargo test --locked --offline
  cargo clippy --locked --offline --all-targets -- -D warnings
  cargo build --release --locked --offline
  sh wasm/build.sh
)
python3 tests/test_cli_conformance.py --corpus-version 2
python3 tests/test_cli_conformance.py --corpus-version 2 --rust-cli rust/target/release/budget-lab
python3 tests/test_cli_conformance.py --corpus-version 2 --export-corpus | node rust/wasm/parity.mjs
```

**Actual local build.** On macOS 27.3.1 arm64 the prebuilt WASM target was
absent. Replace `sh wasm/build.sh` above with `BUILD_STD=1 sh wasm/build.sh`.
This opt-in fallback requires matching rust-src with its vendor directory.
It temporarily combines those sources with cargo vendor from the locked
offline cache and scopes RUSTC_BOOTSTRAP=1 to Cargo's unstable
`-Z build-std=std,panic_abort` build. Both paths use
`--release --locked --offline --target wasm32-unknown-unknown --example budget_wasm`.
The prebuilt path was not exercised. Two local fallback builds produced the same
WASM SHA-256 `2b2a210752f19ff83cb02101833f0da97a9e500dfc4750fe75db35cefe2f16ce`.

## Local results on upstream b2f68d7d plus this binding

| Check | Result |
| --- | --- |
| Python discovery | 33 passed |
| Native Rust | 28 passed, formatting and Clippy clean |
| Decoded vectors, Python / Rust / Node WASM | 24 each, 8 accepted and 16 rejected |
| Raw v2, Python CLI / Rust CLI / Node WASM | 188 each, 169 accepted and 19 rejected |

The Node runner verifies the inventory size, unique IDs, raw lengths and
SHA-256 digests before comparing classifications and full values. It prints
each ID and exits on the first mismatch. Changing the expected year of the
raw empty case in a temporary export produced exit 1. No browser, Linux VM,
Windows, hosted CI or independent qualification was run for this slice.

## Interface

`const estimate = await bind(wasmBytes)` from [bridge.mjs](bridge.mjs)
takes local bytes of the trusted module. Call `estimate(rawUint8Array, years)`
synchronously with UTF-8 JSON rows and a numeric 1 or 3. The result is the
native budget object or null for rejected input. A JS number cannot distinguish
1.0 from 1 once decoded. Preserve tokens before calling for strict JSON
duration checks, as the runner does. Type misuse, traps and invalid module
output propagate as errors. No imports, fetch, telemetry or runtime file access
are needed by the binding.

One instance owns a reusable 256 KiB input and a separate result buffer.
The wrapper signals oversize without copying and reads the result before
the next call. Use the wrapper for bounds and type checks. Shared memory,
concurrent calls and direct untrusted access to module memory are unsupported.
The largest allowed total is at most 36 trillion minor units per currency,
within JavaScript's safe integer range.

## Additional WASM boundary and reproducibility checks

Run the dedicated boundary suite from the repository root:

```sh
node rust/wasm/boundaries.mjs
```

All 15 boundary checks passed locally on macOS arm64, including malformed
JSON, invalid UTF-8, exact and oversized byte lengths, invalid durations,
direct ABI length rejection, and recovery after rejected input.

The repeated-call checks exercise 10,000 accepted and 10,000 rejected
calls per workload. The direct ABI memory-stability workload retained
1,441,792 bytes of linear memory before and after the loop.
This is workload-specific evidence, not a universal memory ceiling
or proof of the absence of all memory leaks.

Two fresh target-clean offline builds were performed using:

```sh
cd rust
cargo clean --target wasm32-unknown-unknown
BUILD_STD=1 sh wasm/build.sh
shasum -a 256 target/wasm32-unknown-unknown/release/examples/budget_wasm.wasm
```

Both builds produced SHA-256:

`2b2a210752f19ff83cb02101833f0da97a9e500dfc4750fe75db35cefe2f16ce`

The two artifacts were also compared with `cmp` and were byte-identical.
Real-browser testing, Linux reproducibility, the prebuilt target path,
Windows testing and independent qualification remain pending.
