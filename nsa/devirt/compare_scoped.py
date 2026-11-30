#!/usr/bin/env python3
"""Compare scoped variants of one subject against its unrewritten copy ('none').
usage: compare_scoped.py results/devirt/scoped/SUBJECT [GROUND_TRUTH.json]
Prints, per variant: sites rewritten / targets, Pulse null reports and functions with a null report,
functions gained/lost against 'none' (by file and procedure), Clang SA null warnings gained/lost,
times, and the CVE sinks with a report on the CVE's line. Writes compare.json."""
import json, os, re, sys, glob
root = sys.argv[1]; gt = json.load(open(sys.argv[2]))["bugs"] if len(sys.argv) > 2 else []
def rel(f): return re.sub(r"^.*?/worktrees/(?:devirt/)?[^/]+/", "", f)
def pulse(p):
    if not os.path.exists(p): return None
    return [(rel(i["file"]), i["procedure"], i["line"], i["qualifier"]) for i in json.load(open(p)) if "NULL" in i["bug_type"]]
def csa(p):
    out = set()
    if os.path.exists(p):
        for l in open(p, errors="replace"):
            m = re.match(r"(.*?):(\d+):\d+: warning: (.*) \[(core\.NullDereference|core\.NonNullParamChecker)\]", l)
            if m: out.add((rel(os.path.abspath(m.group(1))) if m.group(1).startswith("/") else m.group(1).split("/")[-1], m.group(3)[:70]))
    return out
res = {}
for d in sorted(glob.glob(root + "/*/")):
    v = os.path.basename(d.rstrip("/")); r = {}
    if os.path.exists(d + "applied.json"):
        ap = json.load(open(d + "applied.json"))
        r["sites_rewritten"] = sum(1 for x in ap if x["applied"]); r["targets"] = sum(len(x["applied"]) for x in ap)
    r["times"] = open(d + "times.txt").read().split("\n") if os.path.exists(d + "times.txt") else []
    for b in ("default", "large"): r[b] = pulse(d + "report-pulse-%s.json" % b)
    r["csa"] = csa(d + "clangsa.txt"); res[v] = r
base = res["none"]
out = {}
for v, r in res.items():
    o = {k: r.get(k) for k in ("sites_rewritten", "targets", "times")}
    for b in ("default", "large"):
        if r[b] is None or base[b] is None: continue
        f, f0 = {(x[0], x[1]) for x in r[b]}, {(x[0], x[1]) for x in base[b]}
        o[b] = {"reports": len(r[b]), "functions": len(f), "gained": sorted(f - f0), "lost": sorted(f0 - f)}
        hits = []
        for g in gt:
            if "function" not in g: continue
            for x in r[b]:
                if x[1] == g["function"] and x[2] in g.get("sink_lines", []): hits.append((g["cve"], x[2], x[3][:60]))
        o[b]["cve_sink_hits"] = sorted(set(hits))
    c, c0 = r["csa"], base["csa"]
    o["csa"] = {"warnings": len(c), "gained": sorted(c - c0), "lost": sorted(c0 - c)}
    out[v] = o
    print("== %-12s sites %s targets %s | %s" % (v, o.get("sites_rewritten", "-"), o.get("targets", "-"), " ".join(x for x in o["times"] if x)))
    for b in ("default", "large"):
        if b in o: print("   pulse %-7s reports %5d functions %4d gained %3d lost %3d  CVE sink hits %s" % (b, o[b]["reports"], o[b]["functions"], len(o[b]["gained"]), len(o[b]["lost"]), o[b]["cve_sink_hits"]))
    print("   clangsa warnings %d gained %d lost %d" % (o["csa"]["warnings"], len(o["csa"]["gained"]), len(o["csa"]["lost"])))
json.dump(out, open(root + "/compare.json", "w"), indent=1, default=list)
