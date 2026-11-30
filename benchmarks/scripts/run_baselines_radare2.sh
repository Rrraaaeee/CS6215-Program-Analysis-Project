#!/usr/bin/env bash
# radare2 snapshot 59a9dfb (2021-10-30, v5.4.3-git): build, Infer capture, Pulse baselines, Clang SA.
# Run from ROOT (/home/qingxuan/proj_cs6215):  benchmarks/scripts/run_baselines_radare2.sh [stage...]
# Stages (default: all, in order): checkout build capture pulse-default pulse-large csa
# Helper scripts live next to the results: results/infer/radare2-59a9dfb/{cc-log.py,mk_compdb.py},
# results/clangsa/radare2-59a9dfb/run_csa.py.
set -euo pipefail
ROOT="$PWD"
SHA=59a9dfb60acf8b5c0312061cffd9693fc9526053
WT="$ROOT/benchmarks/realworld/worktrees/radare2-59a9dfb"
O="$ROOT/results/infer/radare2-59a9dfb"
C="$ROOT/results/clangsa/radare2-59a9dfb"
INFER="${INFER:-$ROOT/tools/infer-linux-x86_64-v1.3.0/bin/infer}"
J="${J:-24}"          # build / capture jobs
JI="${JI:-16}"        # infer analyze jobs (Pulse and Clang SA were run concurrently: 16 + 8)
JC="${JC:-8}"         # Clang SA jobs
WFLAGS="-Wno-error=implicit-function-declaration -Wno-error=int-conversion -Wno-error=incompatible-pointer-types"
PULSE="--pulse-only --enable-issue-type NULLPTR_DEREFERENCE_LATENT --enable-issue-type NULL_ARGUMENT_LATENT"
mkdir -p "$O" "$C"

checkout() {
  [ -d "$WT" ] || git -C "$ROOT/benchmarks/realworld/repos/radare2" worktree add --detach "$WT" "$SHA"
}
build() {  # clang via a logging wrapper (no bear/meson on this machine); bundled deps, capstone 4.0.2 tarball
  cd "$WT"; git clean -xfdq; rm -f "$O/cc.jsonl"
  CC="$O/cc-log.py" CFLAGS="-g -O0 $WFLAGS" ./configure --prefix=/usr --without-libuv --without-gperf \
      --disable-loadlibs --without-dylink --without-ptrace-wrap > "$O/configure.log" 2>&1
  ( time CC_LOG="$O/cc.jsonl" make -j"$J" CC="$O/cc-log.py" HOST_CC="$O/cc-log.py" ) > "$O/build.log" 2>&1
  python3 "$O/mk_compdb.py" "$O/cc.jsonl" "$O/compile_commands.json" "$O/compile_commands.capstone.json"
}
capture() {
  cd "$O"; rm -rf infer-out infer-out-capture
  ( time "$INFER" capture -j "$J" -o "$O/infer-out" --compilation-database "$O/compile_commands.json" ) > "$O/capture.log" 2>&1
  cp -a infer-out infer-out-capture       # pristine capture for later experiments
}
pulse_default() {
  cd "$O"; rm -rf infer-out; cp -a infer-out-capture infer-out
  ( time "$INFER" analyze -j "$JI" -o "$O/infer-out" $PULSE ) > "$O/pulse-default.log" 2>&1
  cp infer-out/report.json report-pulse-default.json
}
pulse_large() {  # stopped after 3 hours if not finished
  cd "$O"; rm -rf infer-out; cp -a infer-out-capture infer-out
  ( time timeout -s INT 3h "$INFER" analyze -j "$JI" -o "$O/infer-out" $PULSE \
        --pulse-max-disjuncts 200 --pulse-widen-threshold 12 ) > "$O/pulse-large-budget.log" 2>&1 \
    && cp infer-out/report.json report-pulse-large-budget.json
}
csa() {
  python3 "$C/run_csa.py" "$O/compile_commands.json" "$C" "$JC"
}
[ $# -gt 0 ] || set -- checkout build capture pulse-default pulse-large csa
for s in "$@"; do echo "== $s $(date -Is)"; ( "${s//-/_}" ); done
