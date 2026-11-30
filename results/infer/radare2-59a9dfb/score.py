#!/usr/bin/env python3
# Summarise null-dereference reports. Usage: score.py pulse <report.json> | csa <report.txt>
# Prints: #reports, #distinct functions, and every null report in the two sink functions.
import json, sys, re, collections
SINKS = {"libr/core/canal.c": ("__core_anal_fcn", 744, 962), "libr/bin/format/ne/ne.c": ("r_bin_ne_get_segments", 71, 95)}
kind, path = sys.argv[1:3]
if kind == "pulse":
    R = [r for r in json.load(open(path)) if "NULL" in r["bug_type"]]
    print("null reports:", len(R), "distinct functions:", len({(r["file"], r["procedure"]) for r in R}))
    print(dict(collections.Counter(r["bug_type"] for r in R)))
    for r in R:
        for f, (fn, a, b) in SINKS.items():
            if r["file"].endswith(f) and (r["procedure"] == fn or a <= r["line"] <= b):
                print("IN SINK FN:", r["file"], r["line"], r["procedure"], r["bug_type"], r["qualifier"])
else:
    pat = re.compile(r"^(\S+?):(\d+):(\d+): warning: (.*) \[(core\.NullDereference|core\.NonNullParamChecker)[,\]]")
    seen, cur = {}, None
    for l in open(path, errors="replace"):
        if l.startswith("### TU "): cur = l[7:].strip(); continue
        m = pat.match(l)
        if m:
            import os
            f = m.group(1) if m.group(1).startswith("/") else None
            key = (m.group(1).split("/")[-1] if f is None else f, int(m.group(2)), int(m.group(3)), m.group(4), m.group(5), cur if f is None else "")
            seen[key] = cur
    print("null warnings (deduplicated by file:line:col:message):", len(seen))
    print(dict(collections.Counter(k[4] for k in seen)))
    # distinct functions: heuristic = nearest preceding column-0 line that looks like a function header
    cache, funcs = {}, set()
    hdr = re.compile(r"^[A-Za-z_].*\b([A-Za-z_]\w*)\s*\([^;]*$")
    for (f, line, col, msg, chk, tu), cu in seen.items():
        full = f if f.startswith("/") else None
        if full is None: funcs.add((f, line)); continue
        if full not in cache:
            try: cache[full] = open(full, errors="replace").read().split("\n")
            except OSError: cache[full] = []
        name = "?"
        for i in range(min(line, len(cache[full])) - 1, -1, -1):
            m = hdr.match(cache[full][i])
            if m and not cache[full][i].startswith(("#", "typedef", "//", "/*")): name = m.group(1); break
        funcs.add((full, name))
        for sf, (fn, a, b) in SINKS.items():
            if full.endswith(sf) and a <= line <= b: print("IN SINK FN:", full, line, msg, chk)
    print("distinct functions (heuristic):", len(funcs))
