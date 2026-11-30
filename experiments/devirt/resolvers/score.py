#!/usr/bin/env python3
"""Score every resolver on the nine synthetic programs against the targets observed
when each program's driver is executed (complete here: the drivers reach every stored function).
usage (repository root): python3 experiments/devirt/resolvers/score.py"""
import json, os, sys, subprocess
sys.path.insert(0, "benchmarks/scripts"); import run_svf_jasper as J
E_, R = "experiments/devirt/resolvers", "results/devirt/synthetic"
nm = lambda ts: {t.partition("@")[0] for t in ts}
llm = {s["file"].split("/")[0]: s for s in json.load(open(f"{R}/llm-answers.json"))}
svf_lib = json.load(open(f"{R}/svf.json"))
rows, tot = [], {}
for n in sorted(os.listdir(f"{E_}/src")):
    obs = json.load(open(f"{R}/observed/{n}.json")); assert len(obs) == 1
    truth = nm(obs[0]["targets"])
    ty = json.load(open(f"{R}/types-{n}.json"))["sites"][0]
    old = json.load(open(f"{R}/types-before-fix/{n}.json"))["sites"][0]
    kg = json.load(open(f"{R}/kallgraph/{n}.json"))["sites"][0]
    svf_main = J.parse(open(f"{R}/svf-with-driver/{n}.txt").read(), f"{E_}/src/{n}")
    svf_main = [s for s in svf_main if s["line"] == ty["line"] and s["file"] == n + ".c"]; assert len(svf_main) == 1
    raw = nm(llm[n]["targets"])
    ans = {"Signature": nm(ty["flta"]), "Struct field": nm(ty["field"]),
           "SVF (program only)": nm(svf_lib[n]["sites"][0]["targets"]), "SVF (with driver)": nm(svf_main[0]["targets"]),
           "KallGraph": nm(kg["kallgraph"]), "LLM (raw)": raw, "LLM (after check)": raw & nm(ty["flta"]),
           "Signature (before fix)": nm(old["flta"]), "Struct field (before fix)": nm(old["field"])}
    row = {"program": n, "line": ty["line"], "truth": sorted(truth)}
    for k, a in ans.items():
        row[k] = {"returned": sorted(a), "found": len(a & truth), "false": sorted(a - truth)}
        t = tot.setdefault(k, {"found": 0, "returned": 0, "false": 0, "exact_sites": 0})
        t["found"] += len(a & truth); t["returned"] += len(a); t["false"] += len(a - truth); t["exact_sites"] += a == truth
    rows.append(row)
n_truth = sum(len(r["truth"]) for r in rows)
json.dump({"sites": len(rows), "true_targets": n_truth, "totals": tot, "rows": rows}, open(f"{R}/scores.json", "w"), indent=1)
print(f"{len(rows)} sites, {n_truth} true targets")
for k, t in tot.items(): print(f"{k:28s} found {t['found']:2d}  returned {t['returned']:2d}  false {t['false']}  exact sites {t['exact_sites']}")
for r in rows:
    for k in tot:
        if set(r[k]["returned"]) != set(r["truth"]): print("  ", r["program"], k, "returned", r[k]["returned"])
