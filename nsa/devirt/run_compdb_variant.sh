#!/bin/bash
# Rewrite a copy of a subject (built in place, with a compile_commands.json) using one
# resolver's targets, then run Pulse (default and large budget) and Clang SA on it.
# usage: run_compdb_variant.sh SUBJECT NAME TARGETS.json KEY [MAX_TARGETS] [JOBS]
#   SUBJECT = worktree name, e.g. radare2-59a9dfb (tree in benchmarks/realworld/worktrees,
#   compile_commands.json and run_csa.py from the baseline run in results/)
set -u
SUBJ=$1; NAME=$2; TARGETS=$3; KEY=$4; MAXT=${5:-0}; J=${6:-24}
ROOT=$PWD; INFER=$ROOT/tools/infer-linux-x86_64-v1.3.0/bin/infer
BASE=$ROOT/benchmarks/realworld/worktrees/$SUBJ
TREE=$ROOT/benchmarks/realworld/worktrees/devirt/$SUBJ-$NAME
OUT=$ROOT/results/devirt/$SUBJ/$NAME; mkdir -p $OUT $(dirname $TREE)
rm -rf $TREE $OUT/infer-out; cp -a $BASE $TREE; rm -rf $TREE/.git
sed "s#$BASE#$TREE#g" $ROOT/results/infer/$SUBJ/compile_commands.json > $OUT/compile_commands.json
python3 nsa/devirt/rewrite.py --tree $TREE --targets $TARGETS --key $KEY --out $OUT/applied.json \
    --max-targets $MAXT --compdb $OUT/compile_commands.json > $OUT/rewrite.log 2>&1 || { echo "rewrite failed"; exit 1; }
t() { local s=$(date +%s.%N); "$@" > $OUT/last.log 2>&1; echo "$(date +%s.%N) - $s" | bc; }
echo "capture $(t $INFER capture -j $J -o $OUT/infer-out --compilation-database $OUT/compile_commands.json)" > $OUT/times.txt
cp -a $OUT/infer-out $OUT/infer-out-capture
# PULSE_EXTRA: extra analyze flags (GPAC needs --keep-going: Infer aborts on an internal error otherwise).
# SKIP_LARGE=1 skips the large-budget run.
L="--pulse-only --enable-issue-type NULLPTR_DEREFERENCE_LATENT --enable-issue-type NULL_ARGUMENT_LATENT ${PULSE_EXTRA:-}"
echo "pulse-default $(t $INFER analyze -j $J -o $OUT/infer-out $L)" >> $OUT/times.txt
cp $OUT/infer-out/report.json $OUT/report-pulse-default.json
if [ -z "${SKIP_LARGE:-}" ]; then
echo "pulse-large $(t timeout -s INT 3h $INFER analyze -j $J -o $OUT/infer-out $L --pulse-max-disjuncts 200 --pulse-widen-threshold 12)" >> $OUT/times.txt
cp $OUT/infer-out/report.json $OUT/report-pulse-large.json
fi
CSA=$(ls $ROOT/results/clangsa/$SUBJ/run_csa.py 2>/dev/null)
if [ -n "$CSA" ]; then
  echo "clangsa $(t python3 $CSA $OUT/compile_commands.json $OUT/clangsa $J)" >> $OUT/times.txt
  cp $OUT/clangsa/report.txt $OUT/clangsa.txt
fi
rm -rf $OUT/infer-out-capture/tmp
cat $OUT/times.txt
