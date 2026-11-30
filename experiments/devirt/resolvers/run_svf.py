#!/usr/bin/env python3
"""SVF (wpa -ander -print-fp) on each synthetic program separately.
usage: run_svf.py SRC_DIR WORK_DIR OUT.json   (SRC_DIR has one subdirectory per program)"""
import json, os, subprocess, sys
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, os.path.join(ROOT, "benchmarks/scripts"))
import run_svf_jasper as J
src, work, out = map(os.path.abspath, sys.argv[1:4])
wpa = J.find_wpa(os.path.join(ROOT, "tools/svf-venv"))
res = {}
for n in sorted(os.listdir(src)):
    os.makedirs(work, exist_ok=True)
    bc = os.path.join(work, n + ".bc")
    subprocess.run(["clang", "-c", "-emit-llvm", *J.CFLAGS, "-I", os.path.join(src, n),
                    os.path.join(src, n, n + ".c"), "-o", bc], check=True)
    r = subprocess.run([wpa, "-ander", "-print-fp", "-stat=false", bc], capture_output=True, text=True)
    open(os.path.join(work, n + ".wpa.txt"), "w").write(r.stdout + r.stderr)
    res[n] = {"returncode": r.returncode, "sites": J.parse(r.stdout, os.path.join(src, n))}
json.dump(res, open(out, "w"), indent=1)
for n, v in res.items():
    for s in v["sites"]: print(n, s["line"], s["col"], s["targets"])
