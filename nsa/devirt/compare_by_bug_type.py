#!/usr/bin/env python3
"""Per-bug-type comparison of analyzer reports on rewritten copies against the unrewritten copy.

usage (repository root):  python3 nsa/devirt/compare_by_bug_type.py

Reads only existing result files (report-pulse-default.json, clangsa.txt, applied.json) and
source files of the ORIGINAL trees (to find function extents). Runs no analyzer and no subject.
Writes results/devirt/other-bug-types/{counts.json,counts.md,gained-non-null.json}.
It never writes labels.json (hand labels survive a rerun).

Keys (what "distinct report" means)
  Pulse: (file, procedure, bug_type) where
     file      = path with everything up to and including ".../worktrees/[devirt/]<tree-name>/"
                 removed (same rel() as compare_scoped.py), so the per-variant tree name is gone;
     procedure = Infer's procedure name with a trailing "__dv<N>" removed (rewrite.py --export
                 renames a static target whose name is defined in several files);
     bug_type  = Infer's bug_type string.
     The key is function-level: a second report of the same type in a function that already
     has one is not "gained". Raw report totals per type are given as well.
  CSA:   (file, checker, message) where file is the warning's file made relative to the tree
     (a relative file name is resolved against the compile directory, from compile_commands.json, of
     the translation unit named by the preceding "### TU" line; JasPer's file has no such lines and
     its names are already relative to the tree),
     checker is the "[checker.Name]" suffix and message is the warning text without line/column.
gained = keys in the variant and not in 'none'; lost = keys in 'none' and not in the variant.
Group "null" = Pulse bug types containing "NULL" (NULLPTR_DEREFERENCE, NULLPTR_DEREFERENCE_LATENT,
NULL_ARGUMENT*), CSA checkers core.NullDereference and core.NonNullParamChecker.
"""
import json, os, re, sys, collections

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, "results/devirt/other-bug-types")
WT = os.path.join(ROOT, "benchmarks/realworld/worktrees")
SCOPED_VARIANTS = ["none-rerun", "field8", "kg8", "llm8", "field8x", "kg8x", "llm8x"]
REWRITTEN = SCOPED_VARIANTS[1:]
CSA_NULL = {"core.NullDereference", "core.NonNullParamChecker"}


def rel(f):
    return re.sub(r"^.*?/worktrees/(?:devirt/)?[^/]+/", "", f)


def proc(p):
    return re.sub(r"__dv\d+$", "", p)


def pkey(i):
    return (rel(i["file"]), proc(i["procedure"]), i["bug_type"])


def pgroup(bt):
    return "null" if "NULL" in bt else bt


def cgroup(ch):
    return "null" if ch in CSA_NULL else ch


def load_pulse(p):
    return json.load(open(p)) if os.path.exists(p) else None


def load_csa(p):
    """-> (set of keys, number of TUs, number of TUs with rc != 0)"""
    if not os.path.exists(p):
        return None
    keys, tu_dir, ntu, bad = set(), None, 0, 0
    cdb = os.path.join(os.path.dirname(p), "compile_commands.json")   # relative names are relative to the unit's compile directory
    dirs = {rel(e["file"]): rel(e["directory"].rstrip("/") + "/") for e in json.load(open(cdb))} if os.path.exists(cdb) else {}
    for l in open(p, errors="replace"):
        if l.startswith("### TU "):
            tu = rel(l[7:].strip()); tu_dir = dirs.get(tu, os.path.dirname(tu)); ntu += 1; continue
        m = re.match(r"### rc=(\d+)", l)
        if m:
            bad += m.group(1) != "0"; continue
        m = re.match(r"(.*?):(\d+):\d+: warning: (.*) \[([\w.\-]+)\]\s*$", l)
        if not m:
            continue
        f = m.group(1)
        if f.startswith("/"):
            f = rel(f)
        elif tu_dir is not None:
            f = os.path.normpath(os.path.join(tu_dir, f))
        keys.add((f, m.group(4), m.group(3)))
    return keys, ntu, bad


def diff_counts(keys, base, group, typ):
    g = collections.Counter(group(typ(k)) for k in keys - base)
    l = collections.Counter(group(typ(k)) for k in base - keys)
    return {t: [g.get(t, 0), l.get(t, 0)] for t in sorted(set(g) | set(l))}


def compare(runs):
    """runs: {variant: {"pulse": path, "csa": path}}; must contain 'none'."""
    base_p = load_pulse(runs["none"]["pulse"]); base_c = load_csa(runs["none"].get("csa", ""))
    bk = {pkey(i) for i in base_p}
    res = {}
    for v, paths in runs.items():
        d = load_pulse(paths["pulse"])
        if d is None:
            continue
        k = {pkey(i) for i in d}
        r = {"pulse": {
            "reports_by_type": dict(collections.Counter(pgroup(i["bug_type"]) for i in d)),
            "distinct_keys_by_type": dict(collections.Counter(pgroup(x[2]) for x in k)),
            "gained_lost_by_type": diff_counts(k, bk, pgroup, lambda x: x[2]),
            "lost_non_null": sorted(x for x in bk - k if pgroup(x[2]) != "null"),
            "gained_non_null": sorted(x for x in k - bk if pgroup(x[2]) != "null")}}
        c = load_csa(paths.get("csa", ""))
        if c is not None and base_c is not None:
            r["csa"] = {"translation_units": c[1], "units_with_nonzero_rc": c[2],
                        "warnings_by_checker": dict(collections.Counter(cgroup(x[1]) for x in c[0])),
                        "gained_lost_by_checker": diff_counts(c[0], base_c[0], cgroup, lambda x: x[1]),
                        "gained_non_null": sorted(x for x in c[0] - base_c[0] if x[1] not in CSA_NULL),
                        "lost_non_null": sorted(x for x in base_c[0] - c[0] if x[1] not in CSA_NULL)}
        res[v] = r
    return res


# ---------------------------------------------------------------- mechanical trace check
_src = {}
def func_end(subject, f, start):
    """Last line of the function starting at `start`: the first later line that begins with '}'.
    Read from the original tree (the rewrite keeps line numbers, see line_shift below)."""
    p = os.path.join(WT, subject, f)
    if p not in _src:
        _src[p] = open(p, errors="replace").read().split("\n") if os.path.exists(p) else None
    L = _src[p]
    if L is None:
        return None
    for n in range(start, len(L)):          # L[n] is line n+1
        if L[n].startswith("}"):
            return n + 1
    return None


def names_in(text):
    return {proc(re.sub(r"\(\)$", "", n)) for n in re.findall(r"`([^`]+)`", text)}


def trace_check(subject, variant, rep, applied):
    sites = collections.defaultdict(list)             # (file, line) -> [targets]
    targets = set()
    for s in applied:
        if s["applied"]:
            sites[(s["file"], s["line"])] += s["applied"]; targets |= {proc(t) for t in s["applied"]}
    f = rel(rep["file"])
    steps_on_site, promoted_at_site, promoted_by_name = [], [], set()
    for st in rep["bug_trace"]:
        sf, sl = rel(st["filename"]), st["line_number"]
        nm = names_in(st["description"])
        if (sf, sl) in sites:
            steps_on_site.append({"file": sf, "line": sl, "targets_applied_there": sites[(sf, sl)], "step": st["description"]})
            hit = sorted(nm & {proc(t) for t in sites[(sf, sl)]})
            if hit:
                promoted_at_site.append({"file": sf, "line": sl, "callee": hit})
        promoted_by_name |= nm & targets
    start = rep.get("procedure_start_line") or rep["line"]
    end = func_end(subject, f, start)
    in_proc = sorted((s["line"], s["applied"]) for s in applied
                     if s["applied"] and s["file"] == f and end and start <= s["line"] <= end)
    return {
        # strong: a trace step is on a rewritten line and names a target applied at that site
        "trace_calls_promoted_target_at_rewritten_site": promoted_at_site,
        # a trace step lies on a line that holds a rewritten call site (any description)
        "trace_steps_on_rewritten_site": steps_on_site,
        # weak: a trace step names a function that is a promoted target somewhere in this variant
        # (name match only; the function may be called directly on this path)
        "trace_names_promoted_target_anywhere": sorted(promoted_by_name),
        "qualifier_names_promoted_target": sorted(names_in(rep["qualifier"]) & targets),
        "reporting_procedure_is_promoted_target": proc(rep["procedure"]) in targets,
        "rewritten_sites_in_reporting_procedure": [{"line": l, "targets": t} for l, t in in_proc],
        "procedure_extent": [start, end],
    }


def line_shift(subject, variant, applied):
    """Files with a rewritten site whose line count differs from the original tree."""
    out = []
    for f in sorted({s["file"] for s in applied if s["applied"]}):
        a, b = os.path.join(WT, subject, f), os.path.join(WT, "devirt", "scoped-%s-%s" % (subject, variant), f)
        if os.path.exists(a) and os.path.exists(b):
            na, nb = sum(1 for _ in open(a, errors="replace")), sum(1 for _ in open(b, errors="replace"))
            if na != nb:
                out.append([f, na, nb])
    return out


def main():
    os.makedirs(OUT, exist_ok=True)
    R = lambda *a: os.path.join(ROOT, "results/devirt", *a)
    groups = collections.OrderedDict()
    for s in ("radare2-59a9dfb", "gpac-24c0988"):
        groups["scoped/" + s] = {v: {"pulse": R("scoped", s, v, "report-pulse-default.json"), "csa": R("scoped", s, v, "clangsa.txt")}
                                 for v in ["none"] + SCOPED_VARIANTS}
    jv = sorted(d for d in os.listdir(R("jasper")) if os.path.exists(R("jasper", d, "report-pulse-default.json")))
    groups["jasper (whole project)"] = {v: {"pulse": R("jasper", v, "report-pulse-default.json"), "csa": R("jasper", v, "clangsa.txt")}
                                        for v in ["none", "none-rerun"] + [x for x in jv if x not in ("none", "none-rerun")]}
    for s in ("radare2-59a9dfb", "gpac-24c0988"):
        groups["whole/" + s] = {
            "none": {"pulse": R(s, "none", "report-pulse-default.json"), "csa": R(s, "none", "clangsa.txt")},
            "none-rerun": {"pulse": R(s, "control", "report-pulse-default-none-rerun.json")},   # Pulse only; no CSA rerun exists
            "field8": {"pulse": R(s, "field8", "report-pulse-default.json"), "csa": R(s, "field8", "clangsa.txt")}}
    counts = {g: compare(runs) for g, runs in groups.items()}

    # ---- gained non-null Pulse reports of the scoped rewritten variants, deduplicated across variants
    gained, shifts = {}, {}
    for s in ("radare2-59a9dfb", "gpac-24c0988"):
        base = {pkey(i) for i in load_pulse(R("scoped", s, "none", "report-pulse-default.json"))}
        for v in REWRITTEN:
            applied = json.load(open(R("scoped", s, v, "applied.json")))
            sh = line_shift(s, v, applied)
            if sh:
                shifts["%s/%s" % (s, v)] = sh
            for i in load_pulse(R("scoped", s, v, "report-pulse-default.json")):
                k = pkey(i)
                if k in base or pgroup(k[2]) == "null":
                    continue
                e = gained.setdefault((s,) + k, {"subject": s, "file": k[0], "procedure": k[1], "bug_type": k[2], "variants": [], "per_variant": {}})
                if v not in e["variants"]:
                    e["variants"].append(v)
                e["per_variant"].setdefault(v, []).append({
                    "line": i["line"], "qualifier": i["qualifier"],
                    "trace": [[rel(t["filename"]), t["line_number"], t["description"]] for t in i["bug_trace"]],
                    "check": trace_check(s, v, i, applied)})
    items = []
    for n, (k, e) in enumerate(sorted(gained.items()), 1):
        cs = [r["check"] for rs in e["per_variant"].values() for r in rs]
        e = dict(id=n, **e)
        e["lines"] = sorted({r["line"] for rs in e["per_variant"].values() for r in rs})
        e["summary"] = {
            "trace_calls_promoted_target_at_rewritten_site": any(c["trace_calls_promoted_target_at_rewritten_site"] for c in cs),
            "trace_steps_on_rewritten_site": any(c["trace_steps_on_rewritten_site"] for c in cs),
            "trace_names_promoted_target_anywhere": sorted({x for c in cs for x in c["trace_names_promoted_target_anywhere"]}),
            "reporting_procedure_is_promoted_target": any(c["reporting_procedure_is_promoted_target"] for c in cs),
            "rewritten_sites_in_reporting_procedure": any(c["rewritten_sites_in_reporting_procedure"] for c in cs)}
        items.append(e)
    json.dump({"key": "(subject, file relative to tree, procedure without __dvN, bug_type); baseline = scoped 'none'",
               "files_whose_line_count_differs_from_original": shifts, "reports": items},
              open(os.path.join(OUT, "gained-non-null.json"), "w"), indent=1)
    json.dump({"key_pulse": "(file relative to tree, procedure without trailing __dv<N>, bug_type)",
               "key_csa": "(file relative to tree, checker, warning message without line/column)",
               "cells": "[gained, lost] against 'none' of the same group", "groups": counts},
              open(os.path.join(OUT, "counts.json"), "w"), indent=1)

    # ---- counts.md
    md = ["# Gained / lost reports per bug type (generated by nsa/devirt/compare_by_bug_type.py)", "",
          "Cells are `gained/lost` distinct keys against `none` of the same group; `.` = 0/0. The `total` columns give",
          "raw Pulse report counts (not distinct keys) and, for CSA, distinct warning keys. Pulse key: (file relative to tree, procedure without `__dvN`, bug type).",
          "CSA key: (file relative to tree, checker, message without line/column). `none-rerun` is the noise control.",
          "`null` = Pulse NULLPTR_DEREFERENCE + NULLPTR_DEREFERENCE_LATENT + NULL_ARGUMENT*; CSA core.NullDereference + core.NonNullParamChecker.", ""]
    def table(g, tool, by, tot):
        res = counts[g]
        types = sorted({t for r in res.values() if tool in r for t in list(r[tool][by]) + list(r[tool][tot])}, key=lambda t: (t != "null", t))
        if not types:
            return
        md.extend(["### %s — %s" % (g, "Pulse (default budget)" if tool == "pulse" else "Clang Static Analyzer"), "",
                   "| variant | total | " + " | ".join(types) + " |", "|---|---|" + "---|" * len(types)])
        for v, r in res.items():
            if tool not in r:
                continue
            cells = []
            for t in types:
                gl = r[tool][by].get(t, [0, 0]); n = r[tool][tot].get(t, 0)
                cells.append(("%d total" % n) if v == "none" else ("." if gl == [0, 0] else "%d/%d" % tuple(gl)))
            md.append("| %s | %d | %s |" % (v, sum(r[tool][tot].values()), " | ".join(cells)))
        md.append("")
    for g in counts:
        md.append("## " + g); md.append("")
        table(g, "pulse", "gained_lost_by_type", "reports_by_type")
        table(g, "csa", "gained_lost_by_checker", "warnings_by_checker")
        bad = {v: r["csa"]["units_with_nonzero_rc"] for v, r in counts[g].items() if "csa" in r and r["csa"]["units_with_nonzero_rc"]}
        tus = {v: r["csa"]["translation_units"] for v, r in counts[g].items() if "csa" in r}
        if any(tus.values()):
            md.append("CSA translation units per variant: %s; units with non-zero exit status: %s" % (tus, bad or "none"))
        else:
            md.append("CSA translation units: n/a (this clangsa.txt has no per-unit markers)")
        md.append("")
    md.append("## Lost non-null Pulse reports per scoped variant (counts; not labelled)"); md.append("")
    for g in counts:
        if not g.startswith("scoped/"):
            continue
        for v, r in counts[g].items():
            if v == "none":
                continue
            c = collections.Counter(x[2] for x in r["pulse"]["lost_non_null"])
            md.append("- %s %s: %d %s" % (g, v, sum(c.values()), dict(c) if c else ""))
    md.append("")
    open(os.path.join(OUT, "counts.md"), "w").write("\n".join(md))
    print("\n".join(md))
    print("distinct gained non-null Pulse reports (scoped):", len(items))
    if shifts:
        print("line counts differ from original:", shifts)


if __name__ == "__main__":
    main()
