#!/usr/bin/env python3
"""Run KallGraph (S&P'25, commit 058f9b5) as an indirect-call resolver baseline.

Compiles every translation unit to LLVM 14 bitcode (KallGraph is built on
LLVM 14.0.6 / SVF-2.5 and cannot read newer IR), runs KallGraph under a memory
cap and a wall-clock limit, and converts its output to the site format of
resolve_types.py (key "kallgraph"), so score_targets.py can score it.

usage: run_kallgraph.py --src TREE --out DIR (--compdb FILE | --cflags "..." PATH...)
                        [--sites resolve_types-output.json] [--threads N]
                        [--mem 80G] [--timeout SECONDS] [--scope PREFIX,...]
Files are passed to clang as absolute paths, so debug locations are absolute and
are made relative to TREE afterwards. Static targets are reported as name@file.
KallGraph prints sites that have at least one target; a listed site that it does
not print gets an empty set.
"""
import argparse, json, os, shlex, subprocess, sys, concurrent.futures, glob, time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
CLANG14 = os.path.join(ROOT, "tools/llvm14/bin/clang")
KG = os.path.join(ROOT, "tools/kallgraph-src/build/bin/KallGraph")

ap = argparse.ArgumentParser()
ap.add_argument("--src", required=True)
ap.add_argument("--out", required=True)
ap.add_argument("--compdb")
ap.add_argument("--cflags", default="")
ap.add_argument("--sites", help="resolve_types.py output; adds key 'kallgraph' to each of its sites")
ap.add_argument("--scope", default="", help="comma-separated path prefixes (relative to TREE) to compile")
ap.add_argument("--threads", type=int, default=16)
ap.add_argument("--jobs", type=int, default=32)
ap.add_argument("--mem", default="80G")
ap.add_argument("--timeout", type=int, default=6 * 3600)
ap.add_argument("paths", nargs="*")
a = ap.parse_args()
src = os.path.abspath(a.src)
out = os.path.abspath(a.out)
bcdir = os.path.join(out, "bc")
os.makedirs(bcdir, exist_ok=True)
scope = [p for p in a.scope.split(",") if p]

jobs = []                                   # (abs file, flags, cwd)
if a.compdb:
    seen = set()
    for e in json.load(open(a.compdb)):
        f = os.path.normpath(os.path.join(e["directory"], e["file"]))
        if f in seen or not f.endswith(".c") or not f.startswith(src + "/"): continue
        if scope and not any(os.path.relpath(f, src).startswith(p) for p in scope): continue
        seen.add(f)
        argv, keep, skip = e.get("arguments") or shlex.split(e["command"]), [], False
        for x in argv[1:]:
            if skip: skip = False; continue
            if x in ("-o", "-MF", "-MT", "-MQ"): skip = True; continue
            if x in ("-c", "-MD", "-MMD", "-MP", "-pie") or x.startswith("-O") or x.startswith("-W") \
               or os.path.normpath(os.path.join(e["directory"], x)) == f: continue
            keep.append(x)
        jobs.append((f, keep, e["directory"]))
else:
    for p in a.paths:
        p = os.path.abspath(p)
        fs = [os.path.join(d, x) for d, _, xs in os.walk(p) for x in xs if x.endswith(".c")] if os.path.isdir(p) else [p]
        jobs += [(f, [*a.cflags.split(), "-I", os.path.dirname(f)], os.path.dirname(f)) for f in fs]
jobs.sort()

def emit(n):
    f, flags, cwd = jobs[n]
    bc = os.path.join(bcdir, "%05d.bc" % n)
    # IR flags of the authors' irgen.sh (minus their IRDumper plugin, which only writes the .bc)
    cmd = [CLANG14, "-c", "-emit-llvm", "-g", "-O0", "-w", "-fno-discard-value-names", "-finline-functions",
           "-Xclang", "-disable-O0-optnone",
           "-Wno-error=implicit-function-declaration", "-Wno-error=int-conversion",
           "-Wno-error=incompatible-function-pointer-types", "-Wno-error=implicit-int",
           "-Wno-error=incompatible-pointer-types", *flags, f, "-o", bc]
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    return n, r.returncode == 0, r.stderr[-400:]

t0 = time.time()
with concurrent.futures.ThreadPoolExecutor(a.jobs) as ex:
    res = list(ex.map(emit, range(len(jobs))))
ok = [os.path.join(bcdir, "%05d.bc" % n) for n, good, _ in res if good]
failed = [os.path.relpath(jobs[n][0], src) for n, good, _ in res if not good]
open(os.path.join(out, "bc.list"), "w").write("\n".join(ok) + "\n")
open(os.path.join(out, "compile-failed.txt"), "w").write("\n".join(failed) + ("\n" if failed else ""))
print("compiled %d of %d translation units with clang 14 (%.0f s)" % (len(ok), len(jobs), time.time() - t0), file=sys.stderr)

# Memory cap: address-space limit (stricter than resident memory; no user systemd
# here for a cgroup cap), plus a wall-clock limit.
kgout = os.path.join(out, "kg")
os.makedirs(kgout, exist_ok=True)
cmd = ["prlimit", "--as=%d" % (int(a.mem.rstrip("G")) << 30),
       "timeout", str(a.timeout), "/usr/bin/time", "-v", KG, "@" + os.path.join(out, "bc.list"),
       "-OutputDir=" + kgout, "-ThreadNum=%d" % a.threads]
t0 = time.time()
with open(os.path.join(out, "kallgraph.stdout"), "w") as so, open(os.path.join(out, "kallgraph.stderr"), "w") as se:
    rc = subprocess.run(cmd, stdout=so, stderr=se).returncode
wall = time.time() - t0
runs = sorted(glob.glob(os.path.join(kgout, "*/")))
tsv = os.path.join(runs[-1], "callgraph-qualified.tsv") if runs else ""
status = {"returncode": rc, "wall_s": round(wall, 1), "tus": len(jobs), "tus_compiled": len(ok),
          "finished": bool(tsv) and os.path.exists(tsv)}
print(json.dumps(status), file=sys.stderr)

rel = lambda p: os.path.relpath(p, src) if os.path.isabs(p) else p
cg = {}
if status["finished"]:
    for l in open(tsv):
        f, line, col, name = l.rstrip("\n").split("\t")
        n, _, df = name.partition("@")
        cg.setdefault((rel(f), int(line), int(col)), set()).add(n + ("@" + rel(df) if df else ""))
status["sites_with_targets"] = len(cg)
status["edges"] = sum(map(len, cg.values()))
json.dump(status, open(os.path.join(out, "status.json"), "w"), indent=1)
json.dump([{"file": f, "line": l, "col": c, "kallgraph": sorted(t)} for (f, l, c), t in sorted(cg.items())],
          open(os.path.join(out, "kallgraph-sites.json"), "w"), indent=0)

if a.sites and status["finished"]:
    d = json.load(open(a.sites)); sites = d["sites"] if isinstance(d, dict) else d
    byline = {}
    for (f, l, c), t in cg.items(): byline.setdefault((f, l), []).append((c, t))
    exact = line_only = included = 0
    listed = {(s["file"], s["line"], s["col"]) for s in sites}
    incl = {}                                         # dir -> (line, col) -> targets, for non-.c files
    for (f, l, c), t in cg.items():
        if not f.endswith(".c") and (f, l, c) not in listed:
            incl.setdefault(os.path.dirname(f), {}).setdefault((l, c), set()).update(t)
    for s in sites:
        k = (s["file"], s["line"], s["col"])
        if k in cg: s["kallgraph"] = sorted(cg[k]); exact += 1
        elif len(byline.get(k[:2], [])) == 1:          # column differs between clang 14 and 21
            s["kallgraph"] = sorted(byline[k[:2]][0][1]); line_only += 1
        elif k[1:] in incl.get(os.path.dirname(k[0]), {}):
            # a site in a file #included into this TU: resolve_types.py lists it under the TU's name
            s["kallgraph"] = sorted(incl[os.path.dirname(k[0])][k[1:]]); included += 1
        else: s["kallgraph"] = []
    json.dump(d, open(os.path.join(out, "sites-with-kallgraph.json"), "w"), indent=0)
    print("matched %d sites by file:line:col, %d by file:line only, %d in included files; %d listed sites, %d KallGraph sites with targets"
          % (exact, line_only, included, len(sites), len(cg)), file=sys.stderr)
