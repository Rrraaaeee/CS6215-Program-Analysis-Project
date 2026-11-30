#!/usr/bin/env python3
"""Shortlist Pulse reports that may match CVEs of other bug types.
Rule (fixed before looking at reports): a run detects a CVE if it reports an
issue of the CVE's type in a function the fix patches, on the object the fix
protects. This script lists reports of the matching type in the patched files;
each hit is then read against the fix diff by hand.
Usage: score_other_types.py <bugs-other-types.json> name=report.json ..."""
import json, sys, os, re
ISSUE = {"use after free": {"USE_AFTER_FREE", "USE_AFTER_LIFETIME", "USE_AFTER_DELETE"},
         "double free": {"USE_AFTER_FREE", "USE_AFTER_LIFETIME"},
         "memory leak": {"MEMORY_LEAK_C", "PULSE_RESOURCE_LEAK"},
         "uninitialised read": {"PULSE_UNINITIALIZED_VALUE"}}
bugs = json.load(open(sys.argv[1]))["present"]
seen, uniq = set(), []
for b in bugs:
    if b["cve"] not in seen: seen.add(b["cve"]); uniq.append(b)
runs = [a.split("=", 1) for a in sys.argv[2:]]
out = []
for name, path in runs:
    rep = json.load(open(path))
    files = {r["file"] for r in rep}
    for b in uniq:
        want = set().union(*(ISSUE[t] for t in b["type"]))
        covered = [f for f in b["patched_files"] if any(x.endswith(f) for x in files)]
        hits = [r for r in rep if r["bug_type"] in want and any(r["file"].endswith(f) for f in b["patched_files"])]
        infn = [r for r in hits if re.sub(r"__dv\d+$", "", r["procedure"]) in b["patched_functions"]]
        out.append({"run": name, "cve": b["cve"], "type": b["type"], "file_has_reports": bool(covered),
                    "same_type_in_file": len(hits), "same_type_in_patched_function":
                    [{"proc": r["procedure"], "line": r["line"], "type": r["bug_type"], "qualifier": r["qualifier"][:160]} for r in infn]})
json.dump(out, sys.stdout, indent=1)
