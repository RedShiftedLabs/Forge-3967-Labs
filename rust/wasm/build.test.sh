#!/bin/sh
set -eu

cd "$(dirname "$0")/.."

tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT

mkdir "$tmp/rustup"

if RUSTUP_HOME="$tmp/rustup" BUILD_STD=0 \
    sh wasm/build.sh > "$tmp/missing.log" 2>&1; then
    echo "FAIL: missing toolchain accepted" >&2
    exit 1
fi

grep -q "Missing pinned Rust toolchain:" "$tmp/missing.log"

test -z "$(find "$tmp/rustup" -mindepth 1 -print)"

echo "PASS missing toolchain rejected without provisioning"

host="$(rustup show | sed -n 's/^Default host: //p')"

targets="$(rustup target list \
    --installed --toolchain "1.101.0-$host")"

if printf '%s\n' "$targets" | grep -qx wasm32-unknown-unknown; then
    echo "SKIP missing-target test: target already installed"
else
    if BUILD_STD=0 sh wasm/build.sh \
        > "$tmp/target.log" 2>&1; then
        echo "FAIL: missing target accepted" >&2
        exit 1
    fi

    grep -q "Missing target." "$tmp/target.log"
    echo "PASS missing target rejected"
fi
