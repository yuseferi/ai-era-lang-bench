#!/usr/bin/env bash
# Builds every kernel in Blood, C, Go and Rust into ./bin.
# Usage: scripts/build.sh            (uses `blood`, `cc`, `go`, `cargo` from PATH)
#        BLOOD=/path/to/blood scripts/build.sh
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
BIN="$ROOT/bin"
BLOOD="${BLOOD:-blood}"
CC="${CC:-cc}"
mkdir -p "$BIN"

# Portable, comparable flags: -O3 for C, thin LTO + codegen-units=1 for Rust (see Cargo.toml),
# Go defaults, Blood --release. No -march=native anywhere, so results transfer between machines.
for kernel in spectral-norm binary-trees; do
  dir="$ROOT/kernels/$kernel"
  entry="$(printf '%s' "$kernel" | tr '-' '_').main"
  echo "==> $kernel"

  (cd "$dir/blood" && "$BLOOD" --db "$BIN/.blood-db-$kernel" build --release "$entry" -o "$BIN/$kernel-blood" >/dev/null)
  "$CC" -O3 "$dir/c/main.c" -lm -o "$BIN/$kernel-c"
  (cd "$dir/go" && go build -trimpath -o "$BIN/$kernel-go" .)
  (cd "$dir/rust" && CARGO_TARGET_DIR="$BIN/.cargo-$kernel" cargo build --release -q \
     && cp "$BIN/.cargo-$kernel/release/$(printf '%s' "$kernel" | tr '-' '_')" "$BIN/$kernel-rust")
done

echo "Toolchains:"
"$BLOOD" --version
"$CC" --version | head -1
go version
rustc --version
