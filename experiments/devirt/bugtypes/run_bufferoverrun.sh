#!/bin/bash
# Infer's buffer-overrun checker (InferBO, an interval analysis, not Pulse) on
# src/b5_buffer_overrun.c: original, after the direct-call rewrite (step 1), and as a candidate
# program that keeps only the overrunning implementation (step 2, rewrite.py --assume).
# Usage (from the repository root): experiments/devirt/bugtypes/run_bufferoverrun.sh
# Result: out-bo/summary.txt
set -e
D=experiments/devirt/bugtypes; I=tools/infer-linux-x86_64-v1.3.0/bin/infer; O=$D/out-bo
rm -rf $O; mkdir -p $O/before $O/step1 $O/step2
for v in before step1 step2; do cp $D/src/common.h $D/src/b5_buffer_overrun.c $O/$v/; done
for v in step1 step2; do
  python3 nsa/devirt/resolve_types.py --src $O/$v --out $O/sites-$v.json --cflags "-I $O/$v" $O/$v >/dev/null
  python3 nsa/devirt/rewrite.py --tree $O/$v --targets $O/sites-$v.json --key field --out $O/applied-$v.json \
    --cflags "-I $O/$v" $([ $v = step2 ] && echo "--assume ^wide_") >/dev/null
done
for v in before step1 step2; do
  $I run --bufferoverrun-only -o $O/infer-$v -- clang -c $O/$v/b5_buffer_overrun.c -o /dev/null >/dev/null 2>&1
  python3 -c "
import json; print('$v', sorted({b['bug_type'] + '@' + str(b['line']) for b in json.load(open('$O/infer-$v/report.json'))}) or '-')"
done | tee $O/summary.txt
