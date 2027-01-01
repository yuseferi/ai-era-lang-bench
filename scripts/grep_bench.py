"""bgrep vs ripgrep: the published "2.37x" case plus a fixed set of everyday searches.

The log is a Python port of cli_gen_log in blood/apps/bdev/bench/cli/corpus.blood.

usage: BGREP=/path/to/bgrep BLOOD_SRC=/path/to/blood/checkout scripts/grep_bench.py
  bgrep: from a Blood checkout, `blood build bgrep.main --release -o bgrep`
  BLOOD_SRC: its compiler/ directory is the "code tree" searched in three cases"""
import hashlib, json, os, pathlib, random, shutil, statistics as st, subprocess, tempfile, time

H = pathlib.Path(__file__).resolve().parent.parent / "results"
LOG = pathlib.Path(__file__).resolve().parent.parent / "corpus" / "log50m.txt"
TREE = pathlib.Path(os.environ["BLOOD_SRC"]) / "compiler"
BG = os.environ["BGREP"]
RG = shutil.which("rg")
RUNS = 15


def gen_log():
    words = "alpha beta gamma delta epsilon zeta eta theta iota kappa lambda mu".split()
    s1, s2, out = 7, 11, []
    for i in range(500000):
        s1, s2 = (s1 * 251 + 11) % 32749, (s2 * 241 + 7) % 32719
        r = s1 * 32719 + s2
        lvl = {0: "ERROR", 1: "WARN", 2: "DEBUG"}.get(r % 20, "INFO")
        out.append(f"2026-12-10T12:{i // 60 % 60:02}:{i % 60:02}Z level={lvl} svc=svc-{r % 32:02} "
                   f"host=node-{r % 128:03} req={i:07} ms={r % 900 + 1:03} trace={r:08x} msg={words[r % 12]}"
                   + (" NEEDLE_A" if i % 997 == 0 else "") + "\n")
    LOG.parent.mkdir(parents=True, exist_ok=True)
    LOG.write_text("".join(out))


if not LOG.exists():
    gen_log()

CLAIM = "svc-(0[0-9]|1[0-5]).*ms=[89][0-9]{2}"
log, tree = [str(LOG)], [str(TREE)]
CASES = [
    ("published case: regex, print lines", [CLAIM], log),
    ("same regex, count only", ["-c", CLAIM], log),
    ("literal ERROR, print lines", ["ERROR"], log),
    ("rare literal", ["NEEDLE_A"], log),
    ("no match", ["ZZZ_NOT_HERE"], log),
    ("ignore case", ["-i", "error"], log),
    ("whole word", ["-w", "alpha"], log),
    ("alternation", ["ERROR|WARN"], log),
    ("leading class regex", [r"[0-9]{3} trace=[0-9a-f]{8} msg=mu"], log),
    (r"\w+ regex", [r"host=\w+-12\d\b"], log),
    ("invert match", ["-v", "INFO"], log),
    ("line numbers", ["-n", "gamma"], log),
    ("code tree: literal", ["-n", "Lineage"], tree),
    ("code tree: regex", ["-n", r"fn \w+_of\("], tree),
    ("code tree: ignore case", ["-n", "-i", "error"], tree),
]

sink = tempfile.NamedTemporaryFile(delete=False).name


def once(cmd):
    with open(sink, "wb") as out:
        t = time.perf_counter()
        p = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.DEVNULL)
        _, status, ru = os.wait4(p.pid, 0)
        ms = (time.perf_counter() - t) * 1000
    assert os.waitstatus_to_exitcode(status) in (0, 1), cmd
    return ms, (ru.ru_utime + ru.ru_stime) * 1000, ru.ru_maxrss / 1048576


def digest(cmd):
    once(cmd)
    lines = pathlib.Path(sink).read_bytes().splitlines()
    return hashlib.sha256(b"\n".join(sorted(lines))).hexdigest(), len(lines)


random.seed(1)
results = []
for threads in (["-j1"], []):
    for name, args, target in CASES:
        cmds = {"bgrep": [BG, *threads, *args, *target], "rg": [RG, "--no-config", *threads, *args, *target]}
        a, b = digest(cmds["bgrep"]), digest(cmds["rg"])
        got = {k: [] for k in cmds}
        for _ in range(RUNS):
            for k in random.sample(list(cmds), 2):
                got[k].append(once(cmds[k]))
        row = {"name": name, "threads": "1" if threads else "default", "same": a == b, "lines": [a[1], b[1]]}
        for k, v in got.items():
            row[k] = {m: st.median(x[i] for x in v) for i, m in enumerate(("ms", "cpu_ms", "mb"))}
        row["rg_over_bgrep"] = row["rg"]["ms"] / row["bgrep"]["ms"]
        results.append(row)
        print(f"j={row['threads']:7} {name:36} bgrep {row['bgrep']['ms']:7.1f} ms {row['bgrep']['mb']:5.1f}MB | "
              f"rg {row['rg']['ms']:7.1f} ms {row['rg']['mb']:5.1f}MB | {row['rg_over_bgrep']:5.2f}x | same={row['same']} {a[1]}", flush=True)
os.unlink(sink)
(H / "grep-vs-ripgrep.json").write_text(json.dumps(results, indent=1))
