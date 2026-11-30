#!/usr/bin/env python3
"""Run the static baselines on Juliet CWE-476 and score them per test case.

Every file is analysed twice: with -DOMITGOOD (only the flawed code remains) and
with -DOMITBAD (only the flaw-free code remains). A test case counts as
  TP if a null-dereference report appears in any of its files in the OMITGOOD pass,
  FP if a null-dereference report appears in any of its files in the OMITBAD pass.

Usage: run_juliet_baselines.py <benchmarks-dir> <infer-binary> <results-dir>
"""
import collections, json, os, re, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor

bench, infer, out = (os.path.abspath(p) for p in sys.argv[1:4])
tc = os.path.join(bench, "juliet-cwe476", "testcases")
support = os.path.join(bench, "juliet-cwe476", "testcasesupport")
cases = json.load(open(os.path.join(bench, "juliet-cwe476", "cases.json")))
file2case = {f: c["id"] for c in cases for f in c["files"]}
files = sorted(file2case)
os.makedirs(out, exist_ok=True)

LATENT = ["NULLPTR_DEREFERENCE_LATENT", "COMPARED_TO_NULL_AND_DEREFERENCED", "NULL_ARGUMENT_LATENT",
          "CONSTANT_ADDRESS_DEREFERENCE", "CONSTANT_ADDRESS_DEREFERENCE_LATENT"]
CONFIGS = {
    "pulse-default": ["--pulse-only"],
    "pulse-all": ["--pulse-only"] + [a for t in LATENT for a in ("--enable-issue-type", t)],
}


def clangsa(mode):
    def one(f):
        r = subprocess.run(["clang", "--analyze", "-Xclang", "-analyzer-output=text", "-I", support,
                            "-D" + mode, "-o", "/dev/null", f], cwd=tc, capture_output=True, text=True)
        return f, "core.NullDereference" in r.stderr
    with ThreadPoolExecutor(32) as ex:
        return {f for f, hit in ex.map(one, files) if hit}


def pulse(mode, name, flags, capture_dir):
    res = os.path.join(out, f"infer-{mode}")
    if not os.path.exists(os.path.join(res, "capture.db")) and not os.path.exists(os.path.join(res, "results.db")):
        cdb = [{"directory": tc, "file": f,
                "command": f"clang -c -I{support} -D{mode} -o /dev/null {f}"} for f in files]
        cdb_path = os.path.join(out, f"cdb-{mode}.json")
        json.dump(cdb, open(cdb_path, "w"))
        subprocess.run([infer, "capture", "-j", "32", "-o", res, "--compilation-database", cdb_path],
                       check=True, capture_output=True)
    subprocess.run([infer, "analyze", "-j", "32", "-o", res] + flags, check=True, capture_output=True)
    rep = json.load(open(os.path.join(res, "report.json")))
    json.dump(rep, open(os.path.join(out, f"report-{name}-{mode}.json"), "w"))
    return {os.path.basename(r["file"]) for r in rep if "NULL" in r["bug_type"] or "CONSTANT_ADDRESS" in r["bug_type"]}


results, timing = {}, {}
for mode in ("OMITGOOD", "OMITBAD"):
    t = time.time()
    results[("clangsa", mode)] = clangsa(mode)
    timing[("clangsa", mode)] = time.time() - t
    for name, flags in CONFIGS.items():
        t = time.time()
        results[(name, mode)] = pulse(mode, name, flags, out)
        timing[(name, mode)] = time.time() - t

summary = {}
for tool in ["clangsa"] + list(CONFIGS):
    bad = {file2case[f] for f in results[(tool, "OMITGOOD")] if f in file2case}
    good = {file2case[f] for f in results[(tool, "OMITBAD")] if f in file2case}
    n = len(cases)
    tp, fp = len(bad), len(good)
    fn, tn = n - tp, n - fp
    prec = tp / (tp + fp) if tp + fp else 0.0
    rec = tp / n
    by_variant = collections.Counter()
    for c in cases:
        by_variant[(c["functional_variant"].split("_")[0] if c["functional_variant"] in
                    ("char", "int", "int64_t", "long", "struct", "wchar_t") else c["functional_variant"],
                    c["id"] in bad, c["id"] in good)] += 1
    summary[tool] = {
        "cases": n, "TP": tp, "FN": fn, "FP": fp, "TN": tn,
        "precision": round(prec, 3), "recall": round(rec, 3),
        "f1": round(2 * prec * rec / (prec + rec), 3) if prec + rec else 0.0,
        "seconds": round(timing[(tool, "OMITGOOD")] + timing[(tool, "OMITBAD")], 1),
        "detected_cases": sorted(bad), "false_alarm_cases": sorted(good),
    }
    print(tool, {k: v for k, v in summary[tool].items() if not k.endswith("_cases")})
json.dump(summary, open(os.path.join(out, "summary.json"), "w"), indent=1)

# Recall by flow variant (the two-digit suffix), to show which code shapes are missed.
flow = collections.defaultdict(lambda: collections.Counter())
for c in cases:
    for tool in summary:
        flow[c["flow_variant"]][tool] += c["id"] in summary[tool]["detected_cases"]
    flow[c["flow_variant"]]["n"] += 1
json.dump({k: dict(v) for k, v in sorted(flow.items())}, open(os.path.join(out, "recall-by-flow-variant.json"), "w"), indent=1)
