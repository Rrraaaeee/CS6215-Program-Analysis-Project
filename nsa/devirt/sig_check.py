#!/usr/bin/env python3
"""Signature check of LLM targets, and merge of re-resolved sites.

A target is kept (key "checked") only if resolve_types.py lists it under "flta" for that site,
i.e. its compiled type equals the compiled type of the call. At a call through a pointer
declared without a prototype (`T (*f)()`, compiled as `T(...)`) no definition has an equal
type, although C accepts any parameter list there; such a site keeps the targets whose
definition returns the same kind of value (pointer or not) as the call.

usage: sig_check.py LLM_TARGETS.json TYPES_SITES.json SOURCE_TREE OUT.json [REPLACEMENT.json]
REPLACEMENT: sites resolved again (same file/line/col); their answers replace the earlier ones.
"""
import json, re, subprocess, sys
llm, types, tree, out = sys.argv[1:5]
L = json.load(open(llm)); sites = L["sites"] if isinstance(L, dict) else L
T = json.load(open(types)); T = T["sites"] if isinstance(T, dict) else T
T = {(s["file"], s["line"], s["col"]): s for s in T}
if len(sys.argv) > 5:
    R = {(s["file"], s["line"], s["col"]): s for s in json.load(open(sys.argv[5]))}
    n = 0
    for s in sites:
        r = R.get((s["file"], s["line"], s["col"]))
        if r:
            for k in ("targets", "evidence", "complete", "too_many", "notes"): s[k] = r.get(k)
            s["resolved_again"] = True; n += 1
    assert n == len(R), "replacement sites not all matched: %d of %d" % (n, len(R))
nm = lambda t: t.split("@")[0]
cache = {}
def returns_pointer(name):
    if name not in cache:
        r = subprocess.run(["grep", "-rhE", "--include=*.c", r"^[A-Za-z_][A-Za-z0-9_ \t\*]*[ \t\*]%s[ \t]*\(" % re.escape(name), tree],
                           capture_output=True, text=True).stdout.split("\n")
        r = [l for l in r if l.strip() and not l.rstrip().endswith(";")]
        cache[name] = ("*" in r[0].split(name)[0]) if r else None
    return cache[name]
for s in sites:
    t = T.get((s["file"], s["line"], s["col"]))
    names = {nm(x) for x in t["flta"]} if t else set()
    keep = [x for x in (s.get("targets") or []) if nm(x) in names]
    m = re.match(r"(.*)\(\.\.\.\)$", t["sig"]) if t else None
    if m:
        want = m.group(1) == "ptr"
        keep += [x for x in (s.get("targets") or []) if x not in keep and returns_pointer(nm(x)) == want]
    s["rejected_by_check"] = [x for x in (s.get("targets") or []) if x not in keep]
    s["checked"] = keep
json.dump(L, open(out, "w"), indent=1)
print("sites %d, targets %d, kept %d" % (len(sites), sum(len(s.get("targets") or []) for s in sites), sum(len(s["checked"]) for s in sites)))
