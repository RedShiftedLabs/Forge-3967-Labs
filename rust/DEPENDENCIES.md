# Dependencies and provenance

The native Rust implementation uses two direct dependencies: `serde` for typed serialization and deserialization, and `serde_json` for strict JSON parsing and deterministic JSON output.

All external dependencies are obtained from crates.io. Resolved versions and registry checksums are recorded in `Cargo.lock`.

## Dependency inventory

| Dependency    | Version | Relationship | Declared license                    |
| ------------- | ------- | ------------ | ----------------------------------- |
| serde         | 1.0.230 | Direct       | MIT OR Apache-2.0                   |
| serde_json    | 1.0.157 | Direct       | MIT OR Apache-2.0                   |
| serde_core    | 1.0.230 | Transitive   | MIT OR Apache-2.0                   |
| serde_derive  | 1.0.230 | Transitive   | MIT OR Apache-2.0                   |
| proc-macro2   | 1.0.112 | Transitive   | MIT OR Apache-2.0                   |
| quote         | 1.0.47  | Transitive   | MIT OR Apache-2.0                   |
| syn           | 3.0.10  | Transitive   | MIT OR Apache-2.0                   |
| unicode-ident | 1.0.27  | Transitive   | (MIT OR Apache-2.0) AND Unicode-3.0 |
| itoa          | 1.0.19  | Transitive   | MIT OR Apache-2.0                   |
| memchr        | 2.8.4   | Transitive   | Unlicense OR MIT                    |
| zmij          | 1.0.23  | Transitive   | MIT                                 |

The dependency licenses listed above are the SPDX expressions reported by Cargo package metadata. Upstream copyright notices and applicable license terms remain in effect.

## Reproduce the inventory

From the `rust/` directory:

```sh
cargo tree --locked --offline
cargo metadata --locked --offline --format-version 1
```

## Network access

Initial toolchain and dependency installation may require network access. Once installed, compilation and testing can be performed using Cargo's `--locked --offline` options.

The budget library and executable do not perform runtime network requests.

The native implementation is distributed under the repository's MIT license. External dependencies retain their respective licenses.
