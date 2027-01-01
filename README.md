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

Apple M2 Pro (10 cores, 32 GB), macOS 26.7.3, 1 January 2027. Blood 0.0.30, Apple clang 21, Go 1.26.1, Rust 1.92.0. Raw data is in [`results/`](results/).

### Kernels: median of 10 interleaved runs

| Kernel | Blood | C (`-O3`) | Go | Rust |
|---|---|---|---|---|
| spectral-norm, N=5500 | **1,573 ms** | 2,036 ms | 2,040 ms | **1,569 ms** |
| binary-trees, N=21 | **8,820 ms** · 135 MB | 17,984 ms · 130 MB | 13,563 ms · 206 MB | 18,098 ms · 130 MB |

Interquartile ranges are within ±1% of the median for every cell.

**How to read this:**
- **spectral-norm:** Blood's LLVM-based code generation matches Rust and beats C and Go on this machine. The C build uses portable `-O3` with no `-march`, as do the others. Treat the C/Go-vs-Rust/Blood gap as a code-generation difference on Apple silicon, not a language ranking.
- **binary-trees is an allocator benchmark.** Blood ships a thread-local slab allocator for small objects; the C and Rust ports call the system `malloc` once per node, which is slow on macOS; Go uses its garbage collector. With an arena or `mimalloc`, C and Rust close the gap. Blood's default is genuinely good here, but the result says "great default allocator", not "faster than C".

### bgrep vs ripgrep 16.0: times faster than ripgrep, 15 searches

| Threads | Published case | Median | Worst |
|---|---|---|---|
| 1 | 2.41× | **1.24×** | 0.63× (`\w+`) |
| default | 3.03× | **1.50×** | 0.88× (source tree, ignore case) |

On a real source tree the two are within ±12%.

### Edit loop: one-line body edit in the leaf package of a 1.05M-line workspace, median of 5

| | Blood 0.0.30 | Go 1.26.1 | Rust 1.92 |
|---|---|---|---|
| Re-check | **192 ms** | n/a | n/a |
| Rebuild to a binary | 10,048 ms | 1,995 ms | **948 ms** |
| Peak memory of the rebuild | 2,753 MB | 513 MB | **315 MB** |

## Run it yourself

Requirements: Blood (`blood update` or a [release](https://github.com/anomalyco/blood/releases)), a C compiler, Go, Rust, Python 3.10+, and [ripgrep](https://github.com/BurntSushi/ripgrep) for the grep benchmark.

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
```

## Methodology

- **Interleaving:** every implementation runs in a shuffled order, so background load affects all of them alike. One untimed warm-up run per binary.
- **Statistics:** medians with interquartile ranges, not means; a single fast run is never the headline.
- **Correctness first:** the kernel harness refuses to report a kernel whose outputs differ between languages; the grep harness hashes both tools' output for every case.
- **Portable flags:** no `-march=native` anywhere, so results transfer between machines of the same architecture.
- **Peak memory** is `ru_maxrss` from `wait4`, so it covers the process the harness starts.
- **Known limits:** one machine in normal use; the 1.05M-line workspace is a synthetic 50-deep linear chain of monomorphic functions (it favors neither side on leaf edits, but it is not a real codebase).

## Credits and licenses

- The Blood and C kernels come from [anomalyco/blood-benchmarks](https://github.com/anomalyco/blood-benchmarks) (MIT, Copyright 2026 Anomaly; see `THIRD_PARTY_LICENSE_anomaly.txt`). The Go and Rust ports are 1:1 translations written for this kit.
- Everything else: MIT. Corrections are welcome as issues; I will update the numbers publicly.
