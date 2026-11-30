#!/usr/bin/env python3
"""Turn tracer logs into observed targets per call site.
Usage: symbolize.py <src-root>[,<src-root>...] <out.json> <log>[=<executable>] ...
Output: [{"file", "line", "col", "targets": ["function@defining-file", ...]}], files relative to the source root."""
import json, os, subprocess, sys, collections
roots = [os.path.realpath(r) + "/" for r in sys.argv[1].split(",")]
sites = collections.defaultdict(set)
pairs = set()
for arg in sys.argv[3:]:
    # "<log>=<executable>": module "?" (static executables, where dladdr finds nothing) means that executable
    log, _, exe = arg.partition("=")
    for l in open(log):
        p = l.split()
        if len(p) == 4: pairs.add(tuple(exe if x == "?" and exe else x for x in p))
bymod = collections.defaultdict(set)
for m1, c, m2, t in pairs:
    bymod[m1].add(int(c, 16) - 1); bymod[m2].add(int(t, 16))
sym = {}
for mod, addrs in bymod.items():
    if not os.path.exists(mod): continue
    addrs = sorted(addrs)
    out = subprocess.run(["llvm-symbolizer", "-e", mod, "--output-style=JSON", "--no-inlines"],
                         input="\n".join(hex(a) for a in addrs) + "\n", capture_output=True, text=True).stdout
    res = [json.loads(l) for l in out.splitlines() if l.strip()]
    assert len(res) == len(addrs), (mod, len(res), len(addrs))
    for a, r in zip(addrs, res): sym[(mod, a)] = r["Symbol"][0] if r.get("Symbol") else None
for m1, c, m2, t in pairs:
    cs, ts = sym.get((m1, int(c, 16) - 1)), sym.get((m2, int(t, 16)))
    if not cs or not cs.get("FileName"): continue
    f = os.path.realpath(cs["FileName"])
    for root in roots:
        if f.startswith(root): f = f[len(root):]; break
    # callee as name@defining-file: static functions of different files share names
    tf = os.path.realpath(ts["FileName"]) if ts and ts.get("FileName") else ""
    for root in roots:
        if tf.startswith(root): tf = tf[len(root):]; break
    tn = (ts or {}).get("FunctionName") or "?"
    sites[(f, cs["Line"], cs["Column"])].add(tn + "@" + tf if tf else tn)
json.dump([{"file": f, "line": l, "col": c, "targets": sorted(t)} for (f, l, c), t in sorted(sites.items())],
          open(sys.argv[2], "w"), indent=1)
print("sites observed:", len(sites), "pairs:", sum(len(t) for t in sites.values()))
