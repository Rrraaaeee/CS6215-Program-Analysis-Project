#!/usr/bin/env python3
# Run `clang --analyze -Xclang -analyzer-output=text` on every TU of a compile_commands.json
# with its own flags; write per-TU output to <outdir>/tu/ and the concatenation to <outdir>/report.txt.
import json, sys, os, subprocess, time
from concurrent.futures import ThreadPoolExecutor
db, outdir, jobs = sys.argv[1], sys.argv[2], int(sys.argv[3])
os.makedirs(outdir + "/tu", exist_ok=True)
entries = json.load(open(db))
def run(ie):
    i, e = ie
    a, args, skip = e["arguments"][1:], [], False
    for x in a:
        if skip: skip = False; continue
        if x == "-o": skip = True; continue
        if x in ("-c", "-MD", "-MMD"): continue
        args.append(x)
    cmd = ["/usr/bin/clang", "--analyze", "-Xclang", "-analyzer-output=text"] + args + ["-o", "/dev/null"]
    t = time.time()
    try:
        p = subprocess.run(cmd, cwd=e["directory"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace", timeout=3600)
        rc, out = p.returncode, p.stdout
    except subprocess.TimeoutExpired as ex:
        rc, out = "TIMEOUT", (ex.stdout or b"").decode(errors="replace") if isinstance(ex.stdout, bytes) else (ex.stdout or "")
    hdr = "### TU %s\n### rc=%s time=%.1fs\n" % (e["file"], rc, time.time() - t)
    open("%s/tu/%04d.txt" % (outdir, i), "w").write(hdr + out)
    return rc
t0 = time.time()
with ThreadPoolExecutor(jobs) as ex: rcs = list(ex.map(run, enumerate(entries)))
with open(outdir + "/report.txt", "w") as f:
    for i in range(len(entries)): f.write(open("%s/tu/%04d.txt" % (outdir, i)).read())
bad = [entries[i]["file"] for i, r in enumerate(rcs) if r != 0]
open(outdir + "/time.txt", "w").write("wall_seconds=%.0f jobs=%d tus=%d nonzero_rc=%d\n%s\n" % (time.time() - t0, jobs, len(entries), len(bad), "\n".join(bad)))
