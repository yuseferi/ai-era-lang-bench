#!/usr/bin/env python3
"""Static scan: how much of each Blood tool (and its Blood deps) sits behind FFI or unsafe.

Counts non-blank, non-comment lines of Blood source, then the lines that declare or use the
C boundary: `extern service`, `@c_fn`, `@export`, `abi.C`, `std.os.Libc`, `std.Unsafe`, an
`ffi:` manifest block, or an `allow_ffi` grant. Capability declarations (`needs { std.os.Libc }`)
and test files count too, so the FFI figure is an upper bound on code that crosses into C.
Nested folders with their own package.blood (e.g. tls/awslc, which links AWS-LC) are separate
opt-in packages: they are listed, not counted, because a plain `Dep` on the parent does not link
them. It reads source and manifests only; it does not profile which paths are hot at runtime.

Usage:
  python3 -I scripts/ffi_scan.py --blood-src /path/to/blood TOOL_DIR [TOOL_DIR ...]
Writes results/ffi-scan.json and prints a table.
"""
import argparse
import json
import pathlib
import re

FFI = re.compile(
    r"extern\s+service|@c_fn\b|@export\b|\babi\.C\b|std\.os\.Libc|\bLibc\b|std\.Unsafe|\bUnsafe\b"
    r"|^\s*ffi\s*:|allow_ffi\s*:\s*true"
)
DEP = re.compile(r'Dep\s*\{\s*name:\s*"([^"]+)"[^}]*?source:\s*\.Blood[^}]*\}')
SKIP_DIRS = {".blood", "target", "vendor", "deps", ".git", "node_modules"}


def subpackages(root: pathlib.Path):
    """Nested folders with their own package.blood are separate, opt-in packages."""
    return sorted(p.parent for p in root.rglob("package.blood") if p.parent != root)


def blood_files(root: pathlib.Path):
    nested = subpackages(root)
    for p in sorted(root.rglob("*.blood")):
        if SKIP_DIRS.intersection(p.relative_to(root).parts):
            continue
        if any(n in p.parents for n in nested):
            continue
        yield p


def code_lines(path: pathlib.Path):
    for n, line in enumerate(path.read_text(errors="replace").splitlines(), 1):
        s = line.strip()
        if s and not s.startswith("//"):
            yield n, line


def scan(root: pathlib.Path, skip_manifest: bool = False):
    loc, hits = 0, []
    for f in blood_files(root):
        if skip_manifest and f.name == "package.blood":
            continue
        for n, line in code_lines(f):
            loc += 1
            if FFI.search(line):
                hits.append(f"{f.relative_to(root)}:{n}: {line.strip()[:140]}")
    return loc, hits


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--blood-src", required=True, help="Blood source checkout (for pkg/<dep>)")
    ap.add_argument("--out", default="results/ffi-scan.json")
    ap.add_argument("tools", nargs="+")
    a = ap.parse_args()
    src = pathlib.Path(a.blood_src)

    dep_cache, results = {}, []
    for t in map(pathlib.Path, a.tools):
        manifest = (t / "package.blood").read_text() if (t / "package.blood").exists() else ""
        code_loc, code_hits = scan(t, skip_manifest=True)
        _, manifest_hits = (0, [h for h in scan(t)[1] if h.startswith("package.blood")])
        deps = []
        for m in DEP.finditer(manifest):
            name, grant = m.group(1), "allow_ffi: true" in m.group(0)
            if name not in dep_cache:
                d = src / "pkg" / name
                if d.is_dir():
                    dloc, dhits = scan(d, skip_manifest=True)
                    opt = [str(s.relative_to(src / "pkg")) for s in subpackages(d)]
                else:
                    dloc, dhits, opt = None, [], []
                dep_cache[name] = (dloc, dhits, opt)
            dloc, dhits, opt = dep_cache[name]
            deps.append({"name": name, "allow_ffi": grant, "loc": dloc, "ffi_lines": len(dhits),
                         "hits": dhits, "optional_subpackages_not_linked": opt})
        results.append({
            "tool": t.name, "loc": code_loc, "ffi_lines": len(code_hits), "hits": code_hits,
            "manifest": manifest_hits, "blood_deps": deps,
        })

    out = pathlib.Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"method": __doc__.strip().splitlines()[0], "tools": results}, indent=2) + "\n")

    print(f"{'tool':<18}{'own LOC':>8}{'own FFI':>9}  Blood deps (FFI lines / LOC, * = allow_ffi)")
    for r in results:
        ds = ", ".join(
            f"{d['name']}{'*' if d['allow_ffi'] else ''} {d['ffi_lines']}/{d['loc']}" for d in r["blood_deps"]
        ) or "-"
        print(f"{r['tool']:<18}{r['loc']:>8}{r['ffi_lines']:>9}  {ds}")
    print(f"\ntotal own LOC {sum(r['loc'] for r in results)}, own FFI lines {sum(r['ffi_lines'] for r in results)}")
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
