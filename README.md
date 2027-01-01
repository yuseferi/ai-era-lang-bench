# ai-era-lang-bench

A small, reproducible benchmark kit comparing **Blood** with **C, Go and Rust**, plus a safety reproduction. It accompanies the article *"Would I Bet a Production Team on an AI-Era Language?"*.

Every number below can be regenerated with the commands in this README. Outputs are verified identical across languages before any timing is reported.

## What it measures

| Benchmark | What it tells you | Script |
|---|---|---|
| **spectral-norm** (CLBG, N=5500) | Tight floating-point loops: code generation quality | `scripts/bench.py` |
| **binary-trees** (CLBG, N=21) | Millions of small allocations: allocator and memory-management strategy | `scripts/bench.py` |
| **bgrep vs ripgrep** | A real CLI tool against a best-in-class peer, 15 searches instead of one headline case | `scripts/grep_bench.py` |
| **Edit loop on 1.05M lines** | One-line edit, then re-check and rebuild: the developer and AI-agent inner loop | `scripts/edit_loop.py` |
| **Bounds check on early exit** | Whether a memory-safety guarantee holds (anomalyco/blood#3996) | `safety/bounds-3996/` |

## Results

Apple M2 Pro (10 cores, 32 GB), macOS 26.7.3, 1 January 2027. Latest stable toolchains on that date: Blood 0.0.30, Go 1.27.5, Rust 1.101.0, Apple clang 21. Raw data is in [`results/`](results/).

### Kernels: median of 10 interleaved runs

| Kernel | Blood | C (`-O3`) | Go | Rust |
|---|---|---|---|---|
| spectral-norm, N=5500 | 1,580 ms | 2,055 ms | 2,051 ms | **1,558 ms** |
| binary-trees, N=21 | **8,856 ms** · 135 MB | 18,164 ms · 130 MB | **8,755 ms** · 207 MB | 18,665 ms · 130 MB |

Interquartile ranges are within ±2% of the median, except Go on binary-trees (−2%/+6%, GC pauses).

**How to read this:**
- **spectral-norm:** Blood's LLVM-based code generation is within 1.5% of Rust and beats C and Go on this machine. The C build uses portable `-O3` with no `-march`, as do the others. Treat the C/Go-vs-Rust/Blood gap as a code-generation difference on Apple silicon, not a language ranking.
- **binary-trees is an allocator benchmark.** Blood ships a thread-local slab allocator for small objects, and Go 1.27's allocator and GC tie it; the C and Rust ports call the system `malloc` once per node, which is slow on macOS. (On Go 1.26 the same Go code took 13.6 s: benchmark against current releases.) With an arena or `mimalloc`, C and Rust close the gap. Blood's default is genuinely good here, but the result says "great default allocator", not "faster than C".

### bgrep vs ripgrep 16.0: times faster than ripgrep, 15 searches

| Threads | Published case | Median | Worst |
|---|---|---|---|
| 1 | 2.41× | **1.24×** | 0.63× (`\w+`) |
| default | 3.03× | **1.50×** | 0.88× (source tree, ignore case) |

On a real source tree the two are within ±12%.

### Edit loop: one-line body edit in the leaf package of a 1.05M-line workspace, median of 5

| | Blood 0.0.30 | Go 1.27.5 | Rust 1.101 |
|---|---|---|---|
| Re-check | **189 ms** | n/a | n/a |
| Rebuild to a binary | 10,294 ms | 1,952 ms | **941 ms** |
| Peak memory of the rebuild | 2,756 MB | 517 MB | **315 MB** |

### How much of the seven tools sits behind FFI or unsafe (static scan, Blood 0.0.30 packages)

A checker only protects the code it can see. This counts, for each tool and each Blood package it
depends on, the lines that touch the C boundary (`extern service`, `@c_fn`, `@export`,
`std.os.Libc`, `std.Unsafe`, `allow_ffi`). Capability declarations and tests count too, so the FFI
column is an upper bound.

| Tool | Own lines | Own FFI lines | Blood dependencies: FFI lines / lines (`*` = granted `allow_ffi`) |
|---|---|---|---|
| hadolint port | 819 | 0 | none |
| actionlint port | 3,426 | 0 | regex 0 / 44,102 |
| apidiff | 698 | 0 | none |
| load generator | 507 | 0 | http 0 / 130,408, tls 0 / 27,370 |
| lychee port | 319 | 0 | walk\* 65 / 11,767, regex 0 / 44,102, md 0 / 11,044 |
| repocheck | 200 | 0 | walk\* 65 / 11,767 |
| watchexec port | 267 | 3 (capability declarations, no direct calls) | watch\* 125 / 16,220, walk\* 65 / 11,767 |

- No tool wraps a C library on its hot path. Regex, HTTP and TLS are pure Blood.
- `walk` makes one macOS call (`getattrlistbulk`); `watch` uses FSEvents on macOS and inotify/epoll on Linux.
- `tls/awslc` (AWS-LC bindings), `http/h3` and `watch/cabi` are separate opt-in packages. A plain
  `Dep` on the parent does not link them, and a fetched package cannot call C without `allow_ffi`.
- Pure-Blood TLS cuts both ways: the checker sees the crypto, but the crypto is new and unaudited.
- Below all of this sit the runtime and system calls, the same boundary as Go's runtime or Rust's std.
- This is a static scan of source and manifests, not a runtime profile of which paths are hot.

## Run it yourself

Requirements: current stable releases of Blood (`blood update` or a [release](https://github.com/anomalyco/blood/releases)), Go and Rust, a C compiler, Python 3.10+, and [ripgrep](https://github.com/BurntSushi/ripgrep) for the grep benchmark.

```sh
# 1. Kernels
scripts/build.sh                 # BLOOD=/path/to/blood to pick a toolchain
scripts/bench.py --runs 10       # writes results/kernels.json

# 2. bgrep vs ripgrep (generates a deterministic 50 MB log on first run)
git clone --depth 1 https://github.com/anomalyco/blood && (cd blood && blood build bgrep.main --release -o ../bgrep)
BGREP=./bgrep BLOOD_SRC=./blood scripts/grep_bench.py

# 3. Edit loop (needs about 4 GB of free RAM)
git clone --depth 1 https://github.com/anomalyco/blood-benchmarks
python3 blood-benchmarks/benches/compile-scale/gen_matrix.py --scale large --out ws
scripts/edit_loop.py ws --runs 5

# 4. Safety reproduction
(cd safety/bounds-3996 && blood test --dev app.blood && blood test --release app.blood)

# 5. FFI / unsafe scan of the seven tools (writes results/ffi-scan.json)
for t in hadolint lychee actionlint watchexec load apidiff repocheck; do git clone -q --depth 1 https://github.com/yuseferi/blood-$t; done
scripts/ffi_scan.py --blood-src ./blood blood-hadolint blood-lychee blood-actionlint blood-watchexec blood-load blood-apidiff blood-repocheck
```

## Methodology

- **Current toolchains only:** always compare against the latest stable release of every language. Go 1.26 → 1.27 alone changed binary-trees by 35%. If you use gvm, check that `GOROOT` matches `go version`.

- **Interleaving:** every implementation runs in a shuffled order, so background load affects all of them alike. One untimed warm-up run per binary.
- **Statistics:** medians with interquartile ranges, not means; a single fast run is never the headline.
- **Correctness first:** the kernel harness refuses to report a kernel whose outputs differ between languages; the grep harness hashes both tools' output for every case.
- **Portable flags:** no `-march=native` anywhere, so results transfer between machines of the same architecture.
- **Peak memory** is `ru_maxrss` from `wait4`, so it covers the process the harness starts.
- **Known limits:** one machine in normal use; the 1.05M-line workspace is a synthetic 50-deep linear chain of monomorphic functions (it favors neither side on leaf edits, but it is not a real codebase).

## Credits and licenses

- The Blood and C kernels come from [anomalyco/blood-benchmarks](https://github.com/anomalyco/blood-benchmarks) (MIT, Copyright 2026 Anomaly; see `THIRD_PARTY_LICENSE_anomaly.txt`). The Go and Rust ports are 1:1 translations written for this kit.
- Everything else: MIT. Corrections are welcome as issues; I will update the numbers publicly.
