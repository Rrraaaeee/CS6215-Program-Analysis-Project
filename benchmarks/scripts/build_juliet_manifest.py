#!/usr/bin/env python3
"""Index the Juliet CWE-476 C test cases.

A test case is one or more files sharing the prefix up to the variant number
(for example ..._char_51a.c and ..._char_51b.c). Each case has a bad() entry
point containing the flaw and good*() entry points that are flaw-free.

Usage: build_juliet_manifest.py <benchmarks-dir>
"""
import collections, csv, json, os, re, sys

root = sys.argv[1]
tc = os.path.join(root, "juliet-cwe476", "testcases")
cases = collections.defaultdict(list)
for f in sorted(os.listdir(tc)):
    m = re.match(r"(CWE476_NULL_Pointer_Dereference__(.+)_(\d\d))[a-z]?\.c$", f)
    if m:
        cases[m.group(1)].append((f, m.group(2), m.group(3)))

rows = []
for cid, files in sorted(cases.items()):
    flaws = []
    for f, _, _ in files:
        for n, line in enumerate(open(os.path.join(tc, f), errors="replace"), 1):
            if re.search(r"/\* (POTENTIAL )?FLAW", line):
                flaws.append(f"{f}:{n + 1}")
    rows.append({
        "id": cid,
        "functional_variant": files[0][1],
        "flow_variant": files[0][2],
        "files": [f for f, _, _ in files],
        "bad_function": cid + "_bad",
        "good_function": cid + "_good",
        "flaw_locations": flaws,
    })

out = os.path.join(root, "juliet-cwe476")
json.dump(rows, open(os.path.join(out, "cases.json"), "w"), indent=2)
with open(os.path.join(out, "cases.csv"), "w", newline="") as fh:
    w = csv.writer(fh)
    w.writerow(["id", "functional_variant", "flow_variant", "files", "flaw_locations"])
    for r in rows:
        w.writerow([r["id"], r["functional_variant"], r["flow_variant"], ";".join(r["files"]), ";".join(r["flaw_locations"])])
print(len(rows), "cases,", sum(len(r["files"]) for r in rows), "files")
print("multi-file cases:", sum(len(r["files"]) > 1 for r in rows))
print("cases with no flaw marker:", sum(not r["flaw_locations"] for r in rows))
