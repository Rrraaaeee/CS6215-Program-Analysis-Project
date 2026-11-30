#!/usr/bin/env python3
"""Recompute Tables 2, 3 and 4 of the report from the raw outputs and check them.

Run from the root of the artifact (normally through ./reproduce.sh). Inputs are only raw
outputs: resolver target sets, execution traces, analyzer reports. Each recomputed number is
compared with the value printed in the report; the script prints PASS or FAIL per number and
exits with status 1 if any number differs.
"""
import collections, glob, json, os, re, shutil, subprocess, sys, tempfile

fails = []
def check(what, got, want):
    ok = got == want
    print("  %-4s %-58s got %-18s report %s" % ("PASS" if ok else "FAIL", what, got, want))
    if not ok: fails.append(what)

# ---------------------------------------------------------------- Table 2
print("Table 2: indirect-call resolution, TP/FN/FP against observed targets")
T = "results/devirt/types-fixed/"; K = "results/devirt/kallgraph/%s/sites-with-kallgraph.json"
N = "results/devirt/nolimit/llm-targets-%s.json"
runs = {
 "jasper": ("results/devirt/dyntrace/jasper/observed.json", None,
            {"Signature": T + "jasper-4549e05.json:flta", "Struct field": T + "jasper-4549e05.json:field",
             "KallGraph": K % "jasper" + ":kallgraph", "LLM": "nsa/work/subject-a/devirt/llm-targets.json:targets"}),
 "radare2": ("results/devirt/dyntrace/radare2/observed.json", N % "radare2",
            {"Signature": T + "radare2-59a9dfb.json:flta", "Struct field": T + "radare2-59a9dfb.json:field",
             "KallGraph": K % "radare2" + ":kallgraph", "LLM": N % "radare2" + ":checked"}),
 "gpac": ("results/devirt/dyntrace/gpac/observed.json", N % "gpac",
            {"Signature": T + "gpac-24c0988.json:flta", "Struct field": T + "gpac-24c0988.json:field",
             "KallGraph": K % "gpac" + ":kallgraph", "LLM": N % "gpac" + ":checked"}),
}
want2 = {  # (TP, FN, FP) as printed in Table 2
 "jasper": {"Signature": (90, 0, 437), "Struct field": (90, 0, 101), "KallGraph": (71, 19, 42), "LLM": (90, 0, 51)},
 "radare2": {"Signature": (830, 7, 14871), "Struct field": (830, 7, 11654), "KallGraph": (482, 355, 381), "LLM": (836, 1, 197)},
 "gpac": {"Signature": (455, 77, 9309), "Struct field": (453, 79, 4782), "KallGraph": (527, 5, 1215), "LLM": (531, 1, 1194)},
}
tmp = tempfile.mkdtemp()
for proj, (obs, scope, res) in runs.items():
    d = os.path.join(tmp, proj); os.makedirs(d); shutil.copy(obs, d + "/observed.json")   # score_dyn writes next to its input
    cmd = [sys.executable, "nsa/devirt/score_dyn.py", d + "/observed.json"]
    if scope: cmd += ["--sites", scope]
    cmd += ["%s=%s" % (k.replace(" ", "_"), v) for k, v in res.items()]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL)
    rows = {r["resolver"].replace("_", " "): r for r in json.load(open(d + "/scores.json"))}
    for k in res:
        r = rows[k]; check("%s, %s" % (proj, k), (r["found"], r["missed"], r["unobserved"]), want2[proj][k])
shutil.rmtree(tmp)
# SVF finished only on JasPer; its row is scored by the same script and stored with the traces.
svf = [r for r in json.load(open("results/devirt/dyntrace/jasper/scores.json")) if r["resolver"] == "SVF"][0]
check("jasper, SVF (stored score)", (svf["found"], svf["missed"], svf["unobserved"]), (79, 11, 605))
syn = json.load(open("results/devirt/synthetic/scores.json"))["totals"]
for k, name, w in [("Signature", "Signature", (19, 0)), ("Struct field", "Struct field", (19, 0)),
                   ("SVF (with driver)", "SVF", (14, 0)), ("KallGraph", "KallGraph", (19, 0)), ("LLM (after check)", "LLM", (19, 0))]:
    check("synthetic, %s (found, false)" % name, (syn[k]["found"], syn[k]["false"]), w)

# ---------------------------------------------------------------- Table 3
print("\nTable 3: synthetic programs, bug reported before/after the rewrite (Pulse, CSA)")
def pulse(d, kinds):
    p = d + "/report.json"
    return os.path.exists(p) and any(r["bug_type"].startswith(kinds) for r in json.load(open(p)))
def csa(p):
    return os.path.exists(p) and "warning:" in open(p).read()
P = "experiments/devirt/patterns/out/"; B = "experiments/devirt/bugtypes/out/"
for f in ["p1_table", "p2_record", "p3_callback", "p4_interp"]:
    got = tuple(x for v in ("before", "after") for x in [pulse(P + "infer-%s-%s" % (v, f), "NULLPTR")]) + \
          tuple(csa(P + "csa2-%s-%s.txt" % (v, f)) for v in ("before", "after"))
    check(f + " (Pulse before, after; CSA before, after)", got, (False, True, False, True))
kinds = {"b1_use_after_free": "USE_AFTER_FREE", "b2_double_free": "USE_AFTER_FREE", "b3_memory_leak": "MEMORY_LEAK",
         "b4_uninitialised": "PULSE_UNINITIALIZED_VALUE"}
for f, k in kinds.items():
    got = tuple(pulse(B + "infer-%s-%s" % (v, f), k) for v in ("before", "after")) + \
          tuple(csa(B + "csa-%s-%s.txt" % (v, f)) for v in ("before", "after"))
    check(f + " (Pulse before, after; CSA before, after)", got, (False, True, False, True))

# ---------------------------------------------------------------- Table 4
print("\nTable 4: rewrite on real code against the unaugmented analyzer")
norm = lambda f: re.sub(r".*(scoped-[^/]*|devirt/jasper-[^/]*|worktrees/[^/]*)/", "", f)
def nulls(root, v, rep):
    return [r for r in json.load(open("%s/%s/%s" % (root, v, rep))) if r["bug_type"].startswith("NULLPTR")]
def sink(r):
    acc = [(norm(x["filename"]), x["line_number"]) for x in r.get("bug_trace", []) if "invalid access" in x["description"]]
    return acc[-1] if acc else (norm(r["file"]), r["line"])
fn = lambda r: (norm(r["file"]), r["procedure"])
def csa_nulls(root, v):
    p = "%s/%s/clangsa.txt" % (root, v); c = collections.Counter()
    for l in open(p, errors="replace"):
        m = re.match(r"(?:.*/)?([^/:]+):\d+:\d+: warning: (.*) \[(core\.NullDereference|core\.NonNullParamChecker)\]", l)
        if m: c[(m.group(1), m.group(2)[:60])] += 1
    return c
def row(root, base, v, rep="report-pulse-default.json"):
    b = nulls(root, base, rep); d = nulls(root, v, rep)
    bfn = {fn(r) for r in b}; vfn = {fn(r) for r in d}; bs = {sink(r) for r in b}
    new = sorted({sink(r) for r in d if fn(r) not in bfn and sink(r) not in bs})
    cb, cv = csa_nulls(root, base), csa_nulls(root, v)
    return (len(vfn - bfn), len(bfn - vfn), len(new), sum((cv - cb).values()), sum((cb - cv).values())), new
R = "results/devirt/scoped/"
want4 = [  # Pulse functions gained, lost, new dereference sites; CSA warnings gained, lost
 ("JasPer, KallGraph (large budget)", "results/devirt/jasper", "none", "kallgraph", "report-pulse-large.json", (1, 1, 0, 1, 0)),
 ("JasPer, LLM (large budget)", "results/devirt/jasper", "none", "llm", "report-pulse-large.json", (1, 1, 0, 2, 0)),
 ("radare2, KallGraph", R + "radare2-59a9dfb", "none", "kg8x", "report-pulse-default.json", (2, 0, 0, 4, 0)),
 ("radare2, LLM", R + "radare2-59a9dfb", "none", "llm8x", "report-pulse-default.json", (4, 0, 2, 0, 0)),
 ("GPAC, KallGraph", R + "gpac-24c0988", "none", "kg8x", "report-pulse-default.json", (19, 32, 1, 0, 0)),
 ("GPAC, LLM", R + "gpac-24c0988", "none", "llm8xn", "report-pulse-default.json", (21, 32, 1, 0, 0)),
]
for name, root, base, v, rep, w in want4:
    got, new = row(root, base, v, rep)
    check(name + " (fn +, fn -, new sites, CSA +, CSA -)", got, w)
    if new: print("         new dereference sites: %s" % new)
print("  Labels of the new sites (true/false) are in results/labels/scoped-gained-and-baseline-samples.json:")
print("  pdb.c:834 true, dwarf.c:1326 false, mpeg2_ps.c:513 false.")

print("\nSection 4.2, point 3: rewriting only GPAC's logging callback")
g = R + "gpac-24c0988"
if os.path.exists(g + "/logonly8x/report-pulse-default.json"):
    f = lambda v, rep="report-pulse-default.json": {fn(r) for r in nulls(g, v, rep)}
    b = f("none"); lost = b - f("logonly8x"); lost_llm = b - f("llm8xn")
    check("functions lost; of them among the 32 lost with LLM targets", (len(lost), len(lost & lost_llm)), (27, 26))
    if os.path.exists(g + "/logonly8x/report-pulse-large.json"):
        check("of the 27, reported again at the large budget", len(lost & f("logonly8x", "report-pulse-large.json")), 21)

print("\n%s" % ("ALL NUMBERS REPRODUCED" if not fails else "%d NUMBER(S) DIFFER: %s" % (len(fails), "; ".join(fails))))
sys.exit(1 if fails else 0)
