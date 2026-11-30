#!/bin/bash
# One small program per bug type other than null dereference (src/): the buggy behaviour is in
# one implementation of an operation record, behind an indirect call. Analysed by Pulse (default
# issue types) and the Clang Static Analyzer before and after the direct-call rewrite with
# struct-field targets.
# Usage (from the repository root): experiments/devirt/bugtypes/run.sh
# Results: out/infer-{before,after}-<program>/report.json, out/csa-{before,after}-<program>.txt,
# and the table out/summary.txt.
set -e
D=experiments/devirt/bugtypes; I=tools/infer-linux-x86_64-v1.3.0/bin/infer
rm -rf $D/out; mkdir -p $D/out/before $D/out/after
cp $D/src/* $D/out/before/; cp $D/src/* $D/out/after/
python3 nsa/devirt/resolve_types.py --src $D/out/after --out $D/out/sites.json --cflags "-I $D/out/after" $D/out/after
python3 nsa/devirt/rewrite.py --tree $D/out/after --targets $D/out/sites.json --key field --out $D/out/applied.json --cflags "-I $D/out/after"
for v in before after; do
  for f in b1_use_after_free b2_double_free b3_memory_leak b4_uninitialised; do
    $I run --pulse-only -o $D/out/infer-$v-$f -- clang -c $D/out/$v/$f.c -o /dev/null >/dev/null 2>&1
    clang --analyze $D/out/$v/$f.c -o /dev/null 2> $D/out/csa-$v-$f.txt || true
  done
done
python3 - $D <<'P' | tee $D/out/summary.txt
import json, re, sys
D = sys.argv[1]
for f in ("b1_use_after_free", "b2_double_free", "b3_memory_leak", "b4_uninitialised"):
    for v in ("before", "after"):
        r = json.load(open(f"{D}/out/infer-{v}-{f}/report.json"))
        pulse = sorted({"%s@%s:%d" % (b["bug_type"], b["procedure"], b["line"]) for b in r})
        csa = sorted(set(re.findall(r":(\d+):\d+: warning: .*\[([\w.]+)\]", open(f"{D}/out/csa-{v}-{f}.txt").read())))
        print(f, v, "pulse:", pulse or "-", "| csa:", [c + "@" + l for l, c in csa] or "-")
P
