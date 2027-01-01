#!/usr/bin/env python3
"""Interleaved benchmark of the kernels built by scripts/build.sh.

For every kernel, each implementation runs RUNS times in a shuffled, interleaved order
(so background load affects all languages alike). Reports median wall time, the
interquartile range, the fastest run and peak RSS, and refuses to report a kernel whose
implementations disagree on output.

usage: scripts/bench.py [--runs N] [--out results/kernels.json]
"""
import argparse
import json
import os
import pathlib
import platform
import random
import statistics as st
import subprocess
import sys
import tempfile
import time

ROOT = pathlib.Path(__file__).resolve().parent.parent
BIN = ROOT / "bin"
LANGS = ["blood", "c", "go", "rust"]
KERNELS = {"spectral-norm": ["5500"], "binary-trees": ["21"]}  # CLBG standard N


def run(cmd):
    with tempfile.TemporaryFile() as out:
        t0 = time.perf_counter()
        p = subprocess.Popen(cmd, stdout=out, stderr=subprocess.DEVNULL)
        _, status, ru = os.wait4(p.pid, 0)
        ms = (time.perf_counter() - t0) * 1000
        if os.waitstatus_to_exitcode(status):
            sys.exit(f"{cmd[0]} exited with {os.waitstatus_to_exitcode(status)}")
        out.seek(0)
        rss = ru.ru_maxrss / (1048576 if sys.platform == "darwin" else 1024)  # bytes on macOS, KiB on Linux
        return ms, rss, out.read()


def quartiles(xs):
    q = st.quantiles(xs, n=4)
    return q[0], q[2]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=10)
    ap.add_argument("--out", default=str(ROOT / "results" / "kernels.json"))
    args = ap.parse_args()

    results = {"machine": f"{platform.machine()} {platform.platform()}", "runs": args.runs, "kernels": {}}
    for kernel, kargs in KERNELS.items():
        cmds = {lang: [str(BIN / f"{kernel}-{lang}"), *kargs] for lang in LANGS}
        outputs = {lang: run(cmd)[2] for lang, cmd in cmds.items()}  # warm-up + correctness
        if len(set(outputs.values())) != 1:
            sys.exit(f"{kernel}: outputs differ between languages; refusing to report")

        samples = {lang: [] for lang in LANGS}
        order = [lang for lang in LANGS for _ in range(args.runs)]
        random.shuffle(order)
        for lang in order:
            ms, rss, _ = run(cmds[lang])
            samples[lang].append((ms, rss))

        rows = {}
        for lang, xs in samples.items():
            wall = [x[0] for x in xs]
            q1, q3 = quartiles(wall)
            rows[lang] = {"median_ms": st.median(wall), "q1_ms": q1, "q3_ms": q3,
                          "min_ms": min(wall), "peak_rss_mb": max(x[1] for x in xs)}
        base = rows["c"]["median_ms"]
        print(f"\n{kernel} (N={' '.join(kargs)}), median of {args.runs}, relative to C:")
        for lang, r in sorted(rows.items(), key=lambda kv: kv[1]["median_ms"]):
            r["vs_c"] = r["median_ms"] / base
            print(f"  {lang:6} {r['median_ms']:9.1f} ms  IQR {r['q1_ms']:.0f}-{r['q3_ms']:.0f}  "
                  f"{r['peak_rss_mb']:7.1f} MB  {r['vs_c']:.2f}x C")
        results["kernels"][kernel] = {"args": kargs, "results": rows}

    pathlib.Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    pathlib.Path(args.out).write_text(json.dumps(results, indent=1))
    print(f"\nwrote {args.out}")


if __name__ == "__main__":
    main()
