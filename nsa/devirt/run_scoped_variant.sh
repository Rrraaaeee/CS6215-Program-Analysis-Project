#!/bin/bash
# Scoped end-to-end run on a large subject: copy the tree, rewrite the call sites inside the
# scope with one resolver's targets, capture ONLY the translation units of the scope, and run
# Pulse (default budget; large budget if LARGE_CAP is set) and the Clang Static Analyzer.
# Every variant of a subject uses the same scope, so variants are comparable with each other
# (not with whole-project runs: callees outside the scope are unknown code here).
#
# usage (repository root):
#   nsa/devirt/run_scoped_variant.sh SUBJECT SCOPE NAME TARGETS KEY K [JOBS]
#     SUBJECT  worktree name, e.g. gpac-24c0988 or radare2-59a9dfb
#     SCOPE    comma-separated directory prefixes relative to the tree, e.g. src/isomedia/,src/utils/
#     NAME     variant name (results in results/devirt/scoped/SUBJECT/NAME)
#     TARGETS  targets JSON for rewrite.py, or "none" for an unrewritten copy
#     KEY      key of the target list in TARGETS
#     K        rewrite at most K targets per site (0 = no bound)
#   env: EXPORT=1 (rewrite.py --export), ASSUME=REGEX (specialised variants, see rewrite.py --assume), LARGE_CAP=40m (also run the
#   large budget with this time cap), PULSE_EXTRA (extra analyze flags; GPAC needs --keep-going).
set -u
SUBJ=$1; SCOPE=$2; NAME=$3; TARGETS=$4; KEY=$5; K=$6; J=${7:-12}
ROOT=$PWD; INFER=$ROOT/tools/infer-linux-x86_64-v1.3.0/bin/infer
BASE=$ROOT/benchmarks/realworld/worktrees/$SUBJ
TREE=$ROOT/benchmarks/realworld/worktrees/devirt/scoped-$SUBJ-$NAME
OUT=$ROOT/results/devirt/scoped/$SUBJ/$NAME; mkdir -p $OUT $(dirname $TREE)
rm -rf $TREE $OUT/infer-out $OUT/infer-out-large; cp -a $BASE $TREE; rm -rf $TREE/.git
python3 - "$BASE" "$TREE" "$SCOPE" "$ROOT/results/infer/$SUBJ/compile_commands.json" "$OUT/compile_commands.json" <<'P'
import json, sys
base, tree, scope, src, dst = sys.argv[1:]
pre = [base + "/" + s for s in scope.split(",")]
c = [e for e in json.load(open(src)) if any(e["file"].startswith(p) for p in pre)]
json.dump(json.loads(json.dumps(c).replace(base, tree)), open(dst, "w"), indent=1)
print(len(c), "translation units in scope")
P
if [ "$TARGETS" != none ]; then
  python3 nsa/devirt/rewrite.py --tree $TREE --targets $TARGETS --key $KEY --out $OUT/applied.json \
    --max-targets $K ${ASSUME:+--assume "$ASSUME"} ${EXPORT:+--export} --compdb $OUT/compile_commands.json > $OUT/rewrite.log 2>&1 \
    || { echo "rewrite failed"; exit 1; }
fi
L="--pulse-only --enable-issue-type NULLPTR_DEREFERENCE_LATENT --enable-issue-type NULL_ARGUMENT_LATENT ${PULSE_EXTRA:-}"
s=$(date +%s); $INFER capture -j $J -o $OUT/infer-out --compilation-database $OUT/compile_commands.json > $OUT/capture.log 2>&1
echo "capture $(( $(date +%s) - s ))" > $OUT/times.txt
s=$(date +%s); $INFER analyze -j $J -o $OUT/infer-out $L > $OUT/pulse-default.log 2>&1; rc=$?
echo "pulse-default $(( $(date +%s) - s )) rc=$rc" >> $OUT/times.txt
cp $OUT/infer-out/report.json $OUT/report-pulse-default.json
if [ -n "${LARGE_CAP:-}" ]; then
  cp -a $OUT/infer-out $OUT/infer-out-large
  s=$(date +%s); timeout -s INT $LARGE_CAP $INFER analyze -j $J -o $OUT/infer-out-large $L --pulse-max-disjuncts 200 --pulse-widen-threshold 12 > $OUT/pulse-large.log 2>&1; rc=$?
  echo "pulse-large $(( $(date +%s) - s )) rc=$rc" >> $OUT/times.txt
  [ $rc = 0 ] && cp $OUT/infer-out-large/report.json $OUT/report-pulse-large.json
  rm -rf $OUT/infer-out-large
fi
s=$(date +%s); python3 $ROOT/results/clangsa/$SUBJ/run_csa.py $OUT/compile_commands.json $OUT/clangsa $J > /dev/null 2>&1
echo "clangsa $(( $(date +%s) - s ))" >> $OUT/times.txt
cp $OUT/clangsa/report.txt $OUT/clangsa.txt; rm -rf $OUT/clangsa/tu
cat $OUT/times.txt
