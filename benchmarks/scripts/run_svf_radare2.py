#!/usr/bin/env python3
"""Resolve radare2's indirect calls with SVF (wpa -ander -print-fp).

usage: run_svf_radare2.py TREE COMPDB SVF OUT [--jobs 24] [--steps compile,link,wpa,parse]
                          [--timeout 5400] [--mem-gb 200]

Thin wrapper around run_svf_compdb.py (see there for the steps) that fixes the radare2 module:
all libr/ + shlr/ units + binr/radare2/radare2.c, minus DROP. Outputs are named as before
(OUT/work/radare2.bc, radare2.ander.txt, OUT/ander.json, OUT/run_info.json).

Difference from the original script: an internal-linkage target is now written
name@<.c file of the translation unit> instead of name@<file containing the function text>.
"""
import os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import run_svf_compdb

INCLUDE = ["libr/*", "shlr/*", "binr/radare2/radare2.c"]
# Left out of the module because they define external symbols that another, kept unit also
# defines (llvm-link refuses such modules); reasons are in results/devirt/svf-radare2/README.md.
DROP = [
    "shlr/sdb/src/main.c",   # main() of the standalone sdb command-line tool; clashes with radare2's main
]

if __name__ == "__main__":
    argv = sys.argv[1:]
    defaults = []
    if not any(x.startswith("--jobs") for x in argv):
        defaults += ["--jobs", "24"]
    if not any(x.startswith("--mem-gb") for x in argv):
        defaults += ["--mem-gb", "200"]
    run_svf_compdb.main(argv + defaults + ["--name", "radare2", "--include", *INCLUDE,
                                           "--exclude", *DROP])
