#!/usr/bin/env python3
"""Strict rescoring of harness validation (nsa/validate.py output).
A candidate is confirmed DIRECT only if Pulse reports a null dereference in the candidate's
function within 3 lines of the candidate's line (validate.py's own rule is function-level), and
THROUGH THE HARNESS if Pulse reports a null dereference in the candidate's harness function.
usage: strict_confirm.py CANDIDATES.json VARIANT_DIR... (each containing validation.json)"""
import json, sys, os
C = {c["id"]: c for c in json.load(open(sys.argv[1]))}
for d in sys.argv[2:]:
    res = json.load(open(os.path.join(d, "validation.json")))["results"]
    D, H = set(), set()
    for x in res:
        line = C[x["id"]]["line"]
        for b in ("default", "large"):
            if any(abs(l - line) <= 3 for l in x[b]["direct_lines"]): D.add(x["id"])
            if x[b]["reports"]: H.add(x["id"])
    H -= D
    print("%-40s direct %-28s harness-only %-18s total %2d" % (os.path.basename(d.rstrip("/")), sorted(D), sorted(H), len(D | H)))
