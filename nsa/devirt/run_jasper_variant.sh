#!/bin/bash
# Rewrite a copy of the JasPer snapshot with one resolver's targets, then run
# Pulse (default and large budget) and the Clang Static Analyzer on it.
# usage: run_jasper_variant.sh NAME TARGETS.json KEY [MAX_TARGETS]   (run from repo root)
# env ASSUME=REGEX: specialise sites whose targets match REGEX to those targets (see rewrite.py --assume)
set -u
NAME=$1; TARGETS=$2; KEY=$3; MAXT=${4:-0}
ROOT=$PWD; INFER=$ROOT/tools/infer-linux-x86_64-v1.3.0/bin/infer
BASE=$ROOT/benchmarks/realworld/worktrees/jasper-CVE-2016-8690
TREE=$ROOT/benchmarks/realworld/worktrees/devirt/jasper-$NAME
OUT=$ROOT/results/devirt/jasper/$NAME; mkdir -p $OUT $(dirname $TREE)
rm -rf $TREE $OUT/infer-out; cp -r $BASE $TREE; rm -rf $TREE/.git
if [ "$TARGETS" != none ]; then
  python3 nsa/devirt/rewrite.py --tree $TREE --targets $TARGETS --key $KEY --out $OUT/applied.json \
    --max-targets $MAXT ${ASSUME:+--assume "$ASSUME"} --cflags "-DHAVE_CONFIG_H -I $TREE/src/libjasper/include" > $OUT/rewrite.log 2>&1
fi
t() { local s=$(date +%s.%N); "$@" > /dev/null 2>&1; echo "$(date +%s.%N) - $s" | bc; }
cd $TREE; make clean > /dev/null 2>&1
echo "capture $(t $INFER capture -o $OUT/infer-out -- make -j8)" > $OUT/times.txt
L="--pulse-only --enable-issue-type NULLPTR_DEREFERENCE_LATENT --enable-issue-type NULL_ARGUMENT_LATENT"
echo "pulse-default $(t $INFER analyze -o $OUT/infer-out $L)" >> $OUT/times.txt
cp $OUT/infer-out/report.json $OUT/report-pulse-default.json
echo "pulse-large $(t $INFER analyze -o $OUT/infer-out $L --pulse-max-disjuncts 200 --pulse-widen-threshold 12)" >> $OUT/times.txt
cp $OUT/infer-out/report.json $OUT/report-pulse-large.json
s=$(date +%s.%N); : > $OUT/clangsa.txt
for f in $(find src/libjasper src/appl -name '*.c' | sort); do
  clang --analyze -Xclang -analyzer-output=text -Wno-error=implicit-function-declaration -Wno-error=int-conversion \
    -Wno-error=incompatible-function-pointer-types -Wno-error=implicit-int \
    -DHAVE_CONFIG_H -I src/libjasper/include -I $(dirname $f) $f -o /dev/null >> $OUT/clangsa.txt 2>&1
done
echo "clangsa $(echo "$(date +%s.%N) - $s" | bc)" >> $OUT/times.txt
cat $OUT/times.txt
