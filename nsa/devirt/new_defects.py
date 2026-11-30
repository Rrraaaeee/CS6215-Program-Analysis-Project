#!/usr/bin/env python3
"""New defects of a rewritten configuration (Table "realcode", columns Functions and New defects).

A gained report is a Pulse null-dereference report in a function that has no such report in the
unaugmented run. Its dereference site is the last "invalid access" location of its trace. A site
is NEW when no null-dereference report of the unaugmented run has that site; other gained
reports are duplicates. Labels of the new sites: results/labels/.

usage: new_defects.py RESULTS_DIR BASELINE VARIANT... [--report report-pulse-default.json]
  e.g. new_defects.py results/devirt/scoped/radare2-59a9dfb none kg8x llm8x
"""
import json, re, sys
args = sys.argv[1:]
rep = "report-pulse-default.json"
if "--report" in args:
    i = args.index("--report"); rep = args[i + 1]; del args[i:i + 2]
root, base, variants = args[0], args[1], args[2:]
norm = lambda f: re.sub(r".*(scoped-[^/]*|devirt/jasper-[^/]*|worktrees/[^/]*)/", "", f)
def nulls(v):
    return [r for r in json.load(open("%s/%s/%s" % (root, v, rep))) if r["bug_type"].startswith("NULLPTR")]
def sink(r):
    acc = [(norm(x["filename"]), x["line_number"]) for x in r.get("bug_trace", []) if "invalid access" in x["description"]]
    return acc[-1] if acc else (norm(r["file"]), r["line"])
fn = lambda r: (norm(r["file"]), r["procedure"])
b = nulls(base); bfn = {fn(r) for r in b}; bsink = {sink(r) for r in b}
for v in variants:
    d = nulls(v); vfn = {fn(r) for r in d}
    gained = [r for r in d if fn(r) not in bfn]
    new = sorted({sink(r) for r in gained if sink(r) not in bsink})
    print("%s: functions +%d/-%d, gained reports %d, new dereference sites %d %s"
          % (v, len(vfn - bfn), len(bfn - vfn), len(gained), len(new), new))
