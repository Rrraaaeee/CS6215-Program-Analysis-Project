#!/bin/bash
# Specialised variants of GPAC's ISO-media code for the CVEs whose source and sink are separated
# by the box-registry dispatch (box_funcs.c). In variant X the calls box_registry[idx].new_fn(),
# a->registry->read_fn(a, bs) and a->registry->size_fn(a) keep only X_box_new / X_box_read /
# X_box_size, and the fallback is abort() (rewrite.py --assume). "none" is the unrewritten copy.
# Only src/isomedia, src/utils, src/odf and src/media_tools are captured.
# usage (repository root): nsa/devirt/run_gpac_spec.sh [JOBS] [MEM_LIMIT_GB]
set -u
J=${1:-12}; LIM=${2:-70}
ROOT=$PWD; INFER=$ROOT/tools/infer-linux-x86_64-v1.3.0/bin/infer
BASE=$ROOT/benchmarks/realworld/worktrees/gpac-24c0988
RES=$ROOT/results/devirt/gpac-spec; mkdir -p $RES
# watchdog: stop every Infer process of this user if their total resident memory exceeds LIM GB
( while :; do
    kb=$(ps -u $(id -u) -o rss=,comm= | awk '$2 ~ /^infer/ {s+=$1} END {print s+0}')
    echo "$(date +%T) $((kb/1048576))" >> $RES/memory-gb.log
    if [ $kb -gt $((LIM*1048576)) ]; then echo "memory limit exceeded: $((kb/1048576)) GB" >> $RES/memory-gb.log; pkill -u $(id -u) -x infer; fi
    read -t 10 <> <(:) || true
  done ) & WD=$!
trap "kill $WD 2>/dev/null" EXIT
L="--pulse-only --keep-going --enable-issue-type NULLPTR_DEREFERENCE_LATENT --enable-issue-type NULL_ARGUMENT_LATENT"
for NAME in none saio av1c reftype trak; do
  TREE=$ROOT/benchmarks/realworld/worktrees/devirt/gpac-spec-$NAME; OUT=$RES/$NAME; mkdir -p $OUT
  if [ ! -d $TREE ]; then cp -a $BASE $TREE; fi
  python3 - "$BASE" "$TREE" "$ROOT/results/infer/gpac-24c0988/compile_commands.json" "$OUT/compile_commands.json" <<'P'
import json, sys
base, tree, src, dst = sys.argv[1:]
keep = ("/src/isomedia/", "/src/utils/", "/src/odf/", "/src/media_tools/")
c = [e for e in json.load(open(src)) if any(k in e["file"] for k in keep)]
json.dump(json.loads(json.dumps(c).replace(base, tree)), open(dst, "w"), indent=1)
print(len(c), "translation units")
P
  if [ $NAME != none ] && [ ! -f $OUT/applied.json ]; then
    printf '[{"file":"src/isomedia/box_funcs.c","line":1664,"col":6,"t":["%s_box_new"]},{"file":"src/isomedia/box_funcs.c","line":1801,"col":9,"t":["%s_box_read"]},{"file":"src/isomedia/box_funcs.c","line":1894,"col":9,"t":["%s_box_size"]}]' $NAME $NAME $NAME > $OUT/targets.json
    python3 nsa/devirt/rewrite.py --tree $TREE --targets $OUT/targets.json --key t --assume . --out $OUT/applied.json --compdb $OUT/compile_commands.json > $OUT/rewrite.log 2>&1 || { echo "$NAME rewrite failed"; continue; }
  fi
  if [ ! -f $OUT/report-pulse-default.json ]; then
    rm -rf $OUT/infer-out $OUT/infer-out-default
    s=$(date +%s); $INFER capture -j $J -o $OUT/infer-out --compilation-database $OUT/compile_commands.json > $OUT/capture.log 2>&1
    echo "capture $(( $(date +%s) - s ))" > $OUT/times.txt
    s=$(date +%s); $INFER analyze -j $J -o $OUT/infer-out $L > $OUT/pulse-default.log 2>&1; rc=$?
    echo "pulse-default $(( $(date +%s) - s )) rc=$rc" >> $OUT/times.txt
    cp $OUT/infer-out/report.json $OUT/report-pulse-default.json
    mv $OUT/infer-out $OUT/infer-out-default
  fi
  echo "$NAME default: $(tr '\n' ' ' < $OUT/times.txt)"
done
# Large budget afterwards, capped per variant (env LARGE_CAP, default 40m); reuses the capture.
for NAME in ${LARGE_VARIANTS:-none saio av1c reftype trak}; do
  OUT=$RES/$NAME; [ -f $OUT/report-pulse-large.json ] && continue
  rm -rf $OUT/infer-out-large; cp -a $OUT/infer-out-default $OUT/infer-out-large
  s=$(date +%s); timeout -s INT ${LARGE_CAP:-40m} $INFER analyze -j $J -o $OUT/infer-out-large $L --pulse-max-disjuncts 200 --pulse-widen-threshold 12 > $OUT/pulse-large.log 2>&1; rc=$?
  echo "pulse-large $(( $(date +%s) - s )) rc=$rc" >> $OUT/times.txt
  [ $rc = 0 ] && cp $OUT/infer-out-large/report.json $OUT/report-pulse-large.json
  echo "$NAME large: rc=$rc"
done
