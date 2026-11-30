#!/usr/bin/env python3
"""Stage 3: symbolic validation of LLM candidates with Infer Pulse.

Each candidate comes with a bridging harness (Stage 2). The harness is added to
the project's existing Infer capture and Pulse is run. A candidate is
  DIRECT   if Pulse reports a null dereference in the candidate's own function,
  HARNESS  if Pulse reports a null dereference in the candidate's harness function,
  unconfirmed otherwise. Each status is recorded for the default and the large budget.

Usage:
  validate.py --infer BIN --capture DIR --src DIR --harness-dir DIR --candidates FILE --out DIR

  --capture      infer-out directory of the project's baseline capture (copied, not modified)
  --src          project source tree the capture was made from (for include paths)
  --harness-dir  directory with harnesses.json and h_<id>.c files
"""
import argparse, json, os, re, shutil, subprocess, time

ap = argparse.ArgumentParser()
for a in ("infer", "capture", "src", "harness-dir", "candidates", "out"):
    ap.add_argument("--" + a, required=True)
ap.add_argument("--extra-include", action="append", default=[],
                help="additional include directory (for example a generated config header)")
ap.add_argument("--jobs", default="32")
args = ap.parse_args()
hdir, out, src = os.path.abspath(args.harness_dir), os.path.abspath(args.out), os.path.abspath(args.src)

ISSUES = ["NULLPTR_DEREFERENCE_LATENT", "NULL_ARGUMENT_LATENT", "COMPARED_TO_NULL_AND_DEREFERENCED"]
ENABLE = [x for t in ISSUES for x in ("--enable-issue-type", t)]
BUDGETS = {"default": [], "large": ["--pulse-max-disjuncts", "200", "--pulse-widen-threshold", "12"]}
# A harness must not manufacture the null value itself (rule 2 of the brief).
LINT = re.compile(r"\bNULL\b|\(\s*void\s*\*\s*\)\s*0|=\s*0\s*;")

os.makedirs(out, exist_ok=True)
db = os.path.join(out, "infer-out")
shutil.rmtree(db, ignore_errors=True)
shutil.copytree(args.capture, db)

harnesses = json.load(open(os.path.join(hdir, "harnesses.json")))
cands = {c["id"]: c for c in json.load(open(args.candidates))}
results = []
for h in harnesses:
    r = {"id": h["id"], "harness": h.get("file"), "skipped_reason": h.get("skipped_reason"),
         "captured": False, "lint": [], "includes_c_file": h.get("includes_c_file", False)}
    results.append(r)
    if not h.get("file"):
        continue
    path = os.path.join(hdir, h["file"])
    code = re.sub(r"/\*.*?\*/|//[^\n]*", "", open(path).read(), flags=re.S)
    r["lint"] = sorted(set(m.group(0) for m in LINT.finditer(code)))
    inc = ["-I", os.path.join(src, "src/libjasper/include")]
    for d in args.extra_include:
        inc += ["-I", os.path.abspath(d)]
    for d in h.get("include_dirs", []):
        inc += ["-I", os.path.join(src, "src/libjasper", d)]
    p = subprocess.run([args.infer, "capture", "--continue", "-o", db, "--", "clang", "-c", "-DHAVE_CONFIG_H",
                        *inc, path, "-o", "/dev/null"], capture_output=True, text=True)
    r["captured"] = p.returncode == 0
    if not r["captured"]:
        r["capture_error"] = (p.stdout + p.stderr)[-400:]

timing = {}
for name, flags in BUDGETS.items():
    t = time.time()
    subprocess.run([args.infer, "analyze", "-j", args.jobs, "-o", db, "--pulse-only", *ENABLE, *flags],
                   check=True, capture_output=True)
    timing[name] = round(time.time() - t, 1)
    report = json.load(open(os.path.join(db, "report.json")))
    json.dump(report, open(os.path.join(out, f"report-{name}.json"), "w"))
    for r, h in zip(results, harnesses):
        hits = [x for x in report if "NULL" in x["bug_type"] and h.get("function") and x["procedure"] == h["function"]]
        c = cands[h["id"]]
        # Reports Pulse makes in the candidate's own function, independent of the harness.
        direct = [x for x in report if "NULL" in x["bug_type"] and x["procedure"] == c["function"]
                  and os.path.basename(x["file"]) == os.path.basename(c["file"])]
        r[name] = {
            "direct": bool(direct), "direct_lines": sorted({x["line"] for x in direct}),
            "confirmed": bool(hits),
            "reports": [{"bug_type": x["bug_type"], "qualifier": x["qualifier"],
                         "ends_at": f'{os.path.basename(x["bug_trace"][-1]["filename"])}:{x["bug_trace"][-1]["line_number"]}'
                         if x.get("bug_trace") else None} for x in hits],
        }

print("analysis seconds:", timing)
for r in results:
    status = ("skipped" if not r["harness"] else "capture-failed" if not r["captured"] else
              "DIRECT" if r["default"]["direct"] else
              "HARNESS(default)" if r["default"]["confirmed"] else
              "DIRECT(large)" if r["large"]["direct"] else
              "HARNESS(large)" if r["large"]["confirmed"] else "unconfirmed")
    r["status"] = status
    print(f'{r["id"]:>3}  {status:20s} lint={r["lint"]}')
json.dump({"timing_seconds": timing, "results": results}, open(os.path.join(out, "validation.json"), "w"), indent=1)
