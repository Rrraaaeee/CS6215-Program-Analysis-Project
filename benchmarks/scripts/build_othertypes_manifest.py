#!/usr/bin/env python3
"""CVEs of bug types other than CWE-476 that are present at the evaluated snapshots.
Presence rule (same as for the 28): the fix commit is not an ancestor of the
snapshot and its diff applies there (git apply --check).
Usage: build_othertypes_manifest.py <benchmarks-dir>"""
import json, os, re, subprocess, sys, collections
root = sys.argv[1]
SNAP = {"jasper": "4549e05", "radare2": "59a9dfb", "gpac": "24c0988"}
REPO_RE = {"jasper": r"github\.com/(?:mdadams|jasper-software)/jasper/commit/([0-9a-f]{7,40})",
           "radare2": r"github\.com/(?:radare|radareorg)/radare2/commit/([0-9a-f]{7,40})",
           "gpac": r"github\.com/gpac/gpac/commit/([0-9a-f]{7,40})"}
# CWE ids for which the stored Pulse runs have an issue type.
TYPES = {"CWE-416": "use after free", "CWE-415": "double free", "CWE-825": "use after free",
         "CWE-401": "memory leak", "CWE-772": "memory leak",
         "CWE-908": "uninitialised read", "CWE-457": "uninitialised read", "CWE-824": "uninitialised read", "CWE-909": "uninitialised read"}
SRC_EXT = (".c", ".h")
def git(repo, *a, inp=None):
    r = subprocess.run(["git", "-C", repo, *a], capture_output=True, text=True, errors="replace", input=inp)
    return r.returncode, r.stdout
old = {b["cve"] for b in json.load(open(os.path.join(root, "realworld", "bugs.json")))}
out, hist, funnel = [], {}, {}
for proj, snap in SNAP.items():
    repo = os.path.join(root, "realworld", "repos", proj)
    data = json.load(open(os.path.join(root, "realworld", "nvd-all", proj + ".json")))
    h = collections.Counter(); fn = collections.Counter()
    for v in data["vulnerabilities"]:
        c = v["cve"]
        shas = sorted({m.group(1) for r in c.get("references", []) for m in [re.search(REPO_RE[proj], r["url"])] if m})
        if not shas: continue
        fn["with fix commit in the project repository"] += 1
        cwes = sorted({d["value"] for w in c.get("weaknesses", []) for d in w["description"]})
        for w in cwes: h[w] += 1
        kinds = sorted({TYPES[w] for w in cwes if w in TYPES})
        if not kinds: continue
        fn["of a type with a Pulse checker"] += 1
        if c["id"] in old or "CWE-476" in cwes:
            fn["already among the CWE-476 entries"] += 1; continue
        for sha in shas:
            rc, full = git(repo, "rev-parse", "--verify", "-q", sha + "^{commit}")
            if rc != 0: fn["commit not in repository"] += 1; continue
            full = full.strip()
            if git(repo, "merge-base", "--is-ancestor", full, snap)[0] == 0:
                fn["already fixed at snapshot"] += 1; continue
            _, diff = git(repo, "show", "--format=", full)
            wt = {"jasper": "jasper-CVE-2016-8690", "radare2": "radare2-59a9dfb", "gpac": "gpac-24c0988"}[proj]
            wtp = os.path.join(root, "realworld", "worktrees", wt)
            if git(wtp, "apply", "--check", "-", inp=diff)[0] != 0:
                fn["fix does not apply at snapshot"] += 1; continue
            files, funcs, cur = [], [], None
            for line in diff.splitlines():
                if line.startswith("+++ b/"):
                    cur = line[6:]
                    if cur.endswith(SRC_EXT) and cur not in files: files.append(cur)
                elif line.startswith("@@") and cur and cur.endswith(SRC_EXT):
                    m = re.search(r"([A-Za-z_][A-Za-z0-9_]*)\s*\(", line.split("@@", 2)[2])
                    if m and m.group(1) not in funcs: funcs.append(m.group(1))
            if not files: fn["fix touches no C file"] += 1; continue
            fn["present"] += 1
            out.append({"project": proj, "cve": c["id"], "cwe": cwes, "type": kinds, "fix_commit": full,
                        "patched_files": files, "patched_functions": funcs,
                        "description": c["descriptions"][0]["value"].strip().replace("\n", " ")})
    hist[proj] = dict(h.most_common()); funnel[proj] = dict(fn)
json.dump({"snapshots": SNAP, "cwe_histogram": hist, "funnel": funnel, "present": out},
          open(os.path.join(root, "realworld", "bugs-other-types.json"), "w"), indent=1)
for p in SNAP:
    print(p, funnel[p]); print("  ", list(hist[p].items())[:14])
for b in out: print(b["project"], b["cve"], b["cwe"], b["type"], b["patched_files"], b["patched_functions"][:4])
