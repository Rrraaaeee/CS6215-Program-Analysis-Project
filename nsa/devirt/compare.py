#!/usr/bin/env python3
"""Compare the rewritten variants of one subject against the unrewritten one.
usage: compare.py RESULTS_DIR [--known FUNC ...]   (RESULTS_DIR holds one subdirectory per variant, incl. 'none')
Prints, per variant and Pulse budget: null-dereference reports, distinct functions,
functions gained/lost relative to 'none', Clang SA null warnings, and times; writes compare.json."""
import json, os, re, sys
root = sys.argv[1]
known = sys.argv[sys.argv.index("--known") + 1:] if "--known" in sys.argv else []
def pulse(p):
    if not os.path.exists(p): return None
    return [(i["procedure"], os.path.basename(i["file"]), i["line"], i["bug_type"]) for i in json.load(open(p)) if "NULL" in i["bug_type"]]
def csa(p):
    if not os.path.exists(p): return None
    out = set()
    for l in open(p, errors="replace"):
        m = re.match(r"(.*?):(\d+):\d+: warning: (.*) \[(core\.NullDereference|core\.NonNullParamChecker)\]", l)
        if m: out.add((os.path.basename(m.group(1)), m.group(3)[:60], m.group(4)))
    return out
res = {}
for v in sorted(os.listdir(root)):
    d = os.path.join(root, v)
    if not os.path.isdir(d) or not os.path.exists(d + "/times.txt"): continue
    r = {"times": {l.split()[0]: round(float(l.split()[1]), 1) for l in open(d + "/times.txt") if len(l.split()) == 2}}
    if os.path.exists(d + "/applied.json"):
        ap = json.load(open(d + "/applied.json"))
        r["sites_rewritten"] = sum(1 for x in ap if x["applied"]); r["targets_applied"] = sum(len(x["applied"]) for x in ap)
    for b in ("default", "large"):
        r["pulse_" + b] = pulse(d + "/report-pulse-%s.json" % b)
    r["csa"] = sorted(csa(d + "/clangsa.txt") or [])
    res[v] = r
base = res["none"]
for v, r in res.items():
    print("== %s  sites %s targets %s  times %s" % (v, r.get("sites_rewritten", "-"), r.get("targets_applied", "-"), r["times"]))
    for b in ("default", "large"):
        k = "pulse_" + b
        if r[k] is None: continue
        f, f0 = {x[0] for x in r[k]}, {x[0] for x in base[k]}
        r[k + "_gained"], r[k + "_lost"] = sorted(f - f0), sorted(f0 - f)
        print("  pulse %-7s reports %3d functions %3d  gained %s  lost %s" % (b, len(r[k]), len(f), sorted(f - f0), sorted(f0 - f)))
        if known: print("     known-bug functions reported:", sorted(f & set(known)))
    c, c0 = {(x[0], x[1]) for x in r["csa"]}, {(x[0], x[1]) for x in base["csa"]}
    print("  clang sa null warnings %d  gained %s  lost %s" % (len(r["csa"]), sorted(c - c0), sorted(c0 - c)))
json.dump(res, open(os.path.join(root, "compare.json"), "w"), indent=1)
