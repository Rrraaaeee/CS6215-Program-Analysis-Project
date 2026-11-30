#!/usr/bin/env python3
"""Per-pattern breakdown of the 99 ground-truth call sites: exact resolution per resolver (incl. KallGraph, results/devirt/kallgraph/) and
whether the site was rewritten with struct-field targets (K=8).
usage (from the repository root): python3 nsa/devirt/score_by_pattern.py [--shape]
--shape: classify run-time-filled interface records as operation records (the labeller's
alternative rule: use `secondary` when the category is registered-callback)."""
import json, sys, collections
shape = "--shape" in sys.argv
def norm(L):
    items = {(t.partition("@")[0], t.partition("@")[2] or None) for t in L}
    return {(n, f) for n, f in items if f or not any(m == n and g for m, g in items)}
def match(R, G):
    G, tp = set(G), 0
    for n, f in sorted(R, key=lambda x: x[1] is None):
        hit = next((g for g in G if g[0] == n and (g[1] == f or f is None or g[1] is None)), None)
        if hit: G.discard(hit); tp += 1
    return tp
def load(p):
    d = json.load(open(p)); return d["sites"] if isinstance(d, dict) else d
S = {"a": ("benchmarks/realworld/indirect-calls-jasper.json", "results/devirt/types/jasper-4549e05.json",
           ("nsa/work/subject-a/devirt/llm-targets.json", "targets"), "results/devirt/jasper/field/applied.json"),
     "b": ("benchmarks/realworld/indirect-calls-radare2-sample.json", "results/devirt/types/radare2-59a9dfb.json",
           ("nsa/work/subject-b/devirt/llm-targets-raw.json", "targets"), "results/devirt/radare2-59a9dfb/field8/applied.json"),
     "c": ("benchmarks/realworld/indirect-calls-gpac-sample.json", "results/devirt/types/gpac-24c0988.json",
           ("nsa/work/subject-c/devirt/llm-targets.json", "llm"), "results/devirt/gpac-24c0988/field8/applied.json")}
pat = collections.defaultdict(dict)
for x in json.load(open("results/labels/site-patterns.json")):
    c = x["category"]
    if shape and c == "registered-callback" and x.get("secondary") == "operation-record": c = "operation-record"
    pat[x["subject"]][(x["file"], x["line"], x["col"])] = c
T = collections.defaultdict(lambda: collections.Counter())
for s, (gtf, typ, (llmf, llmk), appf) in S.items():
    gt = load(gtf); ty = {(x["file"], x["line"], x["col"]): x for x in load(typ)}
    ll = {(x["file"], x["line"], x["col"]): x for x in load(llmf)}
    ap = {(x["file"], x["line"]): x for x in load(appf)}
    kgf = "results/devirt/kallgraph/%s/sites-with-kallgraph.json" % {"a": "jasper", "b": "radare2", "c": "gpac"}[s]
    kg = {(x["file"], x["line"], x["col"]): x for x in load(kgf)}
    for g in gt:
        k = (g["file"], g["line"], g["col"]); c = pat[s].get(k, "unclassified"); G = norm(g["targets"])
        T[c]["n"] += 1; T[(c, s)]["n"] += 1
        for name, src, key in (("flta", ty, "flta"), ("field", ty, "field"), ("llm", ll, llmk), ("kallgraph", kg, "kallgraph")):
            R = norm((src.get(k) or {}).get(key) or [])
            T[c][name] += (match(R, G) == len(R) == len(G))
        a = ap.get((g["file"], g["line"]))
        T[c]["rewritten"] += bool(a and a.get("applied"))
        T[c]["status:" + (a["status"] if a else "not in applied.json")] += 1
order = ["dispatch-table", "operation-record", "registered-callback", "interpreter-dispatch", "argument", "other", "unclassified"]
print("%-22s %4s  %-9s %5s %5s %5s %5s %9s" % ("pattern", "n", "a/b/c", "flta", "field", "llm", "kg", "rewritten"))
tot = collections.Counter()
for c in order:
    if not T[c]["n"]: continue
    t = T[c]; tot.update({k: v for k, v in t.items() if not k.startswith("status")})
    print("%-22s %4d  %-9s %5d %5d %5d %5d %9d   %s" % (c, t["n"], "/".join(str(T[(c, s)]["n"]) for s in "abc"), t["flta"], t["field"], t["llm"], t["kallgraph"], t["rewritten"],
          {k[7:]: v for k, v in t.items() if k.startswith("status")}))
print("%-22s %4d  %-9s %5d %5d %5d %5d %9d" % ("total", tot["n"], "", tot["flta"], tot["field"], tot["llm"], tot["kallgraph"], tot["rewritten"]))
