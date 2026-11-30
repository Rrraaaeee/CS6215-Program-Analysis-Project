#!/bin/bash
# One small program per coding pattern (src/), analysed by Pulse and the Clang Static
# Analyzer before and after the guarded rewrite with struct-field targets.
# Usage (from the repository root): experiments/devirt/patterns/run.sh
# Results: out/infer-{before,after}-<pattern>/report.json, out/csa-*.txt (default options),
# out/csa2-*.txt (with suppress-null-return-paths=false).
set -e
D=experiments/devirt/patterns; I=tools/infer-linux-x86_64-v1.3.0/bin/infer
mkdir -p $D/out/before $D/out/after
cp $D/src/* $D/out/before/; cp $D/src/* $D/out/after/
python3 nsa/devirt/resolve_types.py --src $D/out/after --out $D/out/sites.json --cflags "-I $D/out/after" $D/out/after
python3 nsa/devirt/rewrite.py --tree $D/out/after --targets $D/out/sites.json --key field --out $D/out/applied.json --cflags "-I $D/out/after"
for v in before after; do
  for f in p1_table p2_record p3_callback p4_interp; do
    $I run --pulse-only --enable-issue-type NULLPTR_DEREFERENCE_LATENT -o $D/out/infer-$v-$f -- clang -c $D/out/$v/$f.c -o /dev/null >/dev/null 2>&1
    clang --analyze $D/out/$v/$f.c -o /dev/null 2> $D/out/csa-$v-$f.txt || true
    clang --analyze -Xclang -analyzer-config -Xclang suppress-null-return-paths=false $D/out/$v/$f.c -o /dev/null 2> $D/out/csa2-$v-$f.txt || true
  done
done
