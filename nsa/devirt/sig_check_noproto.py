#!/usr/bin/env python3
"""Signature check that accepts calls through an unprototyped function pointer.

The first check (key "checked") keeps an LLM target only if its compiled type equals the
compiled type of the call. A pointer declared without a prototype, `T (*f)()`, is compiled as
`T(...)`, which equals no definition, so every target was rejected. In C such a call is
compatible with any parameter list, so this script adds the key "checked_noproto":
"checked" plus the rejected targets of unprototyped sites whose definition returns the same
kind of value (pointer or not) as the call.

usage: sig_check_noproto.py LLM_TARGETS.json TYPES_SITES.json SOURCE_TREE OUT.json
"""
import json, os, re, subprocess, sys
llm, types, tree, out = sys.argv[1:5]
L = json.load(open(llm)); sites = L["sites"] if isinstance(L, dict) else L
T = json.load(open(types)); T = T["sites"] if isinstance(T, dict) else T
sig = {(s["file"], s["line"], s["col"]): s["sig"] for s in T}
def returns_pointer(name):
    """True/False from the function's definition in the tree, None if not found."""
    r = subprocess.run(["grep", "-rhE", "--include=*.c", r"^[A-Za-z_][A-Za-z0-9_ \t\*]*[ \t\*]%s[ \t]*\(" % re.escape(name), tree],
                       capture_output=True, text=True).stdout.split("\n")
    r = [l for l in r if l.strip() and not l.rstrip().endswith(";")]
    return ("*" in r[0].split(name)[0]) if r else None
restored = 0
for s in sites:
    keep = list(s.get("checked", []))
    sg = sig.get((s["file"], s["line"], s["col"]), "")
    m = re.match(r"(.*)\(\.\.\.\)$", sg)          # no fixed parameter: unprototyped call
    if m:
        want_ptr = m.group(1) == "ptr"
        for t in s.get("rejected_by_check", []):
            if returns_pointer(t.split("@")[0]) == want_ptr:
                keep.append(t); restored += 1
    s["checked_noproto"] = keep
json.dump(L, open(out, "w"), indent=1)
print("restored %d targets at unprototyped sites" % restored)
