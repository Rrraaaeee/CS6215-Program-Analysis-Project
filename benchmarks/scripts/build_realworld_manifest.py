#!/usr/bin/env python3
"""Build the real-world null-dereference bug manifest.

For every CWE-476 CVE in realworld/nvd/<project>.json that references a GitHub
fix commit, resolve the commit in the local clone and record the pre-fix
(vulnerable) commit, the patched files and the enclosing functions.

Usage: build_realworld_manifest.py <benchmarks-dir>
"""
import csv, json, os, re, subprocess, sys

root = sys.argv[1]
PROJECTS = ["jasper", "gpac", "radare2", "vim"]
SRC_EXT = (".c", ".h", ".cc", ".cpp", ".spec", ".inc")


def git(repo, *args):
    r = subprocess.run(["git", "-C", repo, *args], capture_output=True, text=True, errors="replace")
    return r.returncode, r.stdout


bugs, skipped = [], []
for proj in PROJECTS:
    repo = os.path.join(root, "realworld", "repos", proj)
    data = json.load(open(os.path.join(root, "realworld", "nvd", proj + ".json")))
    for v in data["vulnerabilities"]:
        cve = v["cve"]
        shas = sorted({m.group(1) for r in cve.get("references", [])
                       for m in [re.search(r"github\.com/[^/]+/[^/]+/commit/([0-9a-f]{7,40})", r["url"])] if m})
        if not shas:
            continue
        desc = cve["descriptions"][0]["value"].strip().replace("\n", " ")
        for sha in shas:
            rc, full = git(repo, "rev-parse", "--verify", "-q", sha + "^{commit}")
            if rc != 0:
                skipped.append((cve["id"], sha, "commit not in upstream repository"))
                continue
            full = full.strip()
            _, parent = git(repo, "rev-parse", full + "^")
            _, meta = git(repo, "show", "-s", "--format=%cs%x09%s", full)
            date, subject = meta.strip().split("\t", 1)
            _, diff = git(repo, "show", "--format=", "-U0", full)
            files, funcs, cur = [], [], None
            for line in diff.splitlines():
                if line.startswith("+++ b/"):
                    cur = line[6:]
                    if cur.endswith(SRC_EXT) and cur not in files:
                        files.append(cur)
                elif line.startswith("@@") and cur and cur.endswith(SRC_EXT):
                    ctx = line.split("@@", 2)[2].strip()
                    m = re.search(r"([A-Za-z_][A-Za-z0-9_]*)\s*\(", ctx)
                    if m and m.group(1) not in funcs:
                        funcs.append(m.group(1))
            if not files:
                skipped.append((cve["id"], sha, "fix touches no C source file"))
                continue
            _, stat = git(repo, "show", "--format=", "--shortstat", full)
            bugs.append({
                "id": f"{proj}-{cve['id']}",
                "project": proj,
                "cve": cve["id"],
                "cwe": "CWE-476",
                "published": cve["published"][:10],
                "fix_commit": full,
                "vulnerable_commit": parent.strip(),
                "fix_date": date,
                "fix_subject": subject,
                "patched_files": files,
                "patched_functions": funcs,
                "fix_size": stat.strip(),
                "description": desc,
            })

bugs.sort(key=lambda b: (b["project"], b["fix_date"], b["cve"]))
# A CVE with several fix commits gets one entry per commit; keep ids unique.
seen = {}
for b in bugs:
    n = seen.get(b["id"], 0) + 1
    seen[b["id"]] = n
    if n > 1:
        b["id"] += f"-{n}"
out = os.path.join(root, "realworld")
json.dump(bugs, open(os.path.join(out, "bugs.json"), "w"), indent=2)
with open(os.path.join(out, "bugs.csv"), "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["id", "project", "cve", "fix_date", "vulnerable_commit", "fix_commit", "patched_files", "patched_functions"])
    for b in bugs:
        w.writerow([b["id"], b["project"], b["cve"], b["fix_date"], b["vulnerable_commit"][:12], b["fix_commit"][:12],
                    ";".join(b["patched_files"]), ";".join(b["patched_functions"])])
for p in PROJECTS:
    print(p, sum(b["project"] == p for b in bugs))
print("skipped:")
for s in skipped:
    print("  ", *s)
