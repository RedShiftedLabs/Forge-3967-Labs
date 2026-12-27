#!/bin/sh
# Run from rust/ with cached dependencies.
set -eu
toolchain=1.101.0
target=wasm32-unknown-unknown
set -- --release --locked --offline --target "$target" --example budget_wasm

if rustup "+$toolchain" target list --installed | grep -qx "$target"; then
    exec cargo "+$toolchain" build "$@"
fi

# Opt in explicitly because building std from rust-src uses unstable Cargo.
if [ "${BUILD_STD:-0}" != 1 ]; then
    echo "Missing target. Provision with rustup target add --toolchain $toolchain $target" >&2
    exit 1
fi
sources="$(rustc "+$toolchain" --print sysroot)/lib/rustlib/src/rust/library/vendor"
test -d "$sources" || { echo "Missing matching rust-src vendor directory" >&2; exit 1; }
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
cargo "+$toolchain" vendor --locked --offline --versioned-dirs "$tmp/vendor" > "$tmp/config.toml"
for dep in "$sources"/*; do
    if [ ! -e "$tmp/vendor/${dep##*/}" ]; then
        ln -s "$dep" "$tmp/vendor/"
    fi
done
RUSTFLAGS="--remap-path-prefix=$tmp/vendor=/vendor" RUSTC_BOOTSTRAP=1 cargo "+$toolchain" -Z build-std=std,panic_abort \
    --config "$tmp/config.toml" build "$@"
