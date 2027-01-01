#!/usr/bin/env python3
"""Edit-loop benchmark: one-line body edit in the leaf package of a 1.05M-line workspace,
then re-check (Blood) and rebuild (Blood, Go, Rust). Medians of RUNS edits after one priming build.

The workspace comes from anomalyco/blood-benchmarks (MIT):
  git clone --depth 1 https://github.com/anomalyco/blood-benchmarks
  python3 blood-benchmarks/benches/compile-scale/gen_matrix.py --scale large --out ws

usage: scripts/edit_loop.py WORKSPACE_DIR [--blood PATH] [--runs N] [--out results/edit-loop.json]
"""
import argparse
import json
import os
import pathlib
import re
import statistics as st
import subprocess
import sys
import tempfile
import time

ap = argparse.ArgumentParser()
ap.add_argument("workspace")
ap.add_argument("--blood", default="blood")
ap.add_argument("--runs", type=int, default=5)
ap.add_argument("--out", default=str(pathlib.Path(__file__).resolve().parent.parent / "results" / "edit-loop.json"))
args = ap.parse_args()
W = pathlib.Path(args.workspace).resolve()
scratch = pathlib.Path(tempfile.mkdtemp(prefix="edit-loop-"))
env = dict(os.environ, NO_COLOR="1", BLOOD_DAEMON="0", BLOOD_CACHE_DIR=str(scratch / "blood-cache"))

ARMS = {
    "blood": {"cwd": W / "blood", "src": W / "blood/pkg_49/src/f00.blood",
              "check": [args.blood, "--db", str(scratch / "bdb"), "check"],
              "build": [args.blood, "--db", str(scratch / "bdb"), "build", "--dev", "app.main", "-o", str(scratch / "app-blood")]},
    "go": {"cwd": W / "go", "src": W / "go/pkg_49/f00.go",
           "build": ["go", "build", "-o", str(scratch / "app-go"), "./cmd/..."]},
    "rust": {"cwd": W / "rust", "src": W / "rust/pkg_49/src/lib.rs",
             "build": ["cargo", "build", "-q"]},
}
# Matches `let salt: u64 = 100001u64` (Blood, Rust) and `salt := uint64(100001)` (Go).
MARKER = re.compile(r"(let salt: u64 = |salt := uint64\()(\d+)([^\n]*EDIT_BODY_MARKER)")


def edit(src, seq):
    text, n = MARKER.subn(lambda m: f"{m[1]}{int(m[2]) + 2 * seq}{m[3]}", src.read_text(), count=1)
    assert n == 1, f"no EDIT_BODY_MARKER in {src}"
    src.write_text(text)


def timed(cmd, cwd):
    with tempfile.TemporaryFile() as out:
        t0 = time.perf_counter()
        p = subprocess.Popen(cmd, cwd=cwd, env=env, stdout=out, stderr=out)
        _, status, ru = os.wait4(p.pid, 0)
        ms = (time.perf_counter() - t0) * 1000
        if os.waitstatus_to_exitcode(status):
            out.seek(0)
            sys.exit(f"{' '.join(cmd)} failed:\n{out.read().decode(errors='replace')[-2000:]}")
        return ms, ru.ru_maxrss / (1048576 if sys.platform == "darwin" else 1024)


results = {}
for lang, arm in ARMS.items():
    original = arm["src"].read_text()
    try:
        if "check" in arm:
            timed(arm["check"], arm["cwd"])
        timed(arm["build"], arm["cwd"])  # priming build, not reported
        checks, builds = [], []
        for i in range(args.runs):
            if "check" in arm:
                edit(arm["src"], 2 * i + 1)
                checks.append(timed(arm["check"], arm["cwd"]))
            edit(arm["src"], 2 * i + 2)
            builds.append(timed(arm["build"], arm["cwd"]))
    finally:
        arm["src"].write_text(original)
    row = {"build_ms": st.median(b[0] for b in builds), "build_peak_mb": st.median(b[1] for b in builds),
           "build_min_ms": min(b[0] for b in builds), "build_max_ms": max(b[0] for b in builds)}
    if checks:
        row.update(check_ms=st.median(c[0] for c in checks), check_min_ms=min(c[0] for c in checks),
                   check_max_ms=max(c[0] for c in checks))
    results[lang] = row
    print(lang, {k: round(v, 1) for k, v in row.items()}, flush=True)

pathlib.Path(args.out).parent.mkdir(parents=True, exist_ok=True)
pathlib.Path(args.out).write_text(json.dumps({"runs": args.runs, "results": results}, indent=1))
print(f"wrote {args.out}")
