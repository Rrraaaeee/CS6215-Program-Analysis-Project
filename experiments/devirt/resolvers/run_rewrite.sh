#!/bin/bash
# Rewrites each synthetic program with the per-program targets of results/devirt/synthetic/types-<program>.json
# (struct-field key; on these programs identical to the signature, KallGraph and LLM targets, see scores.json)
# and analyses it with Pulse and the Clang Static Analyzer. Usage (repository root): experiments/devirt/resolvers/run_rewrite.sh
# Output: results/devirt/synthetic/rewrite-summary.txt
set -e
E=experiments/devirt/resolvers; R=results/devirt/synthetic; I=tools/infer-linux-x86_64-v1.3.0/bin/infer; W=$E/work/rewrite
rm -rf $W; mkdir -p $W
for d in $E/src/*/; do
  n=$(basename $d); [ $n = b5_buffer_overrun ] && continue
  cp -r $d $W/$n
  python3 nsa/devirt/rewrite.py --tree $W/$n --targets $R/types-$n.json --key field --out $W/applied-$n.json --cflags "-I $W/$n" >/dev/null
  $I run --pulse-only --enable-issue-type NULLPTR_DEREFERENCE_LATENT -o $W/infer-$n -- clang -c $W/$n/$n.c -o /dev/null >/dev/null 2>&1
  clang --analyze $W/$n/$n.c -o /dev/null 2> $W/csa-$n.txt || true
  clang --analyze -Xclang -analyzer-config -Xclang suppress-null-return-paths=false $W/$n/$n.c -o /dev/null 2> $W/csa2-$n.txt || true
done
python3 - $W <<'P' | tee $R/rewrite-summary.txt
import json, re, sys, glob, os
W = sys.argv[1]
for d in sorted(glob.glob(W + "/infer-*")):
    n = os.path.basename(d)[6:]
    pulse = sorted({"%s@%s:%d" % (b["bug_type"], b["procedure"], b["line"]) for b in json.load(open(d + "/report.json"))})
    c = lambda p: sorted({k + "@" + l for l, k in re.findall(r":(\d+):\d+: warning: .*\[([\w.]+)\]", open(f"{W}/{p}-{n}.txt").read())})
    print(n, "| pulse:", pulse or "-", "| csa:", c("csa") or "-", "| csa, suppression off:", c("csa2") or "-")
P
