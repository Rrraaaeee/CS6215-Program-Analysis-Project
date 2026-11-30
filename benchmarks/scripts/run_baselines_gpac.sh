#!/usr/bin/env bash
# Static baselines (Infer Pulse, Clang Static Analyzer) on the GPAC snapshot 24c0988.
# Run from ROOT (/home/qingxuan/proj_cs6215):
#   benchmarks/scripts/run_baselines_gpac.sh [stage ...]
# Stages (default: all, in this order):
#   worktree configure capture compdb pulse-default pulse-large clangsa
# PULSE_JOBS / SA_JOBS set the parallelism (default 24 each; the recorded runs used
# SA_JOBS=8 for clangsa (concurrently with a crashed 16-job Pulse attempt), then 24 for both Pulse runs).
set -euo pipefail
ROOT="$PWD"
SHA=24c0988016bfc3721f2775b1ca03af1bc2554e57
NAME=gpac-24c0988
REPO="$ROOT/benchmarks/realworld/repos/gpac"
WT="$ROOT/benchmarks/realworld/worktrees/$NAME"
OUT="$ROOT/results/infer/$NAME"
SAOUT="$ROOT/results/clangsa/$NAME"
BUILD="$OUT/build"                     # out-of-tree build: the snapshot sources stay untouched
INFER="${INFER:-$ROOT/tools/infer-linux-x86_64-v1.3.0/bin/infer}"
PULSE_JOBS="${PULSE_JOBS:-24}"
SA_JOBS="${SA_JOBS:-24}"
EXTRA_CFLAGS="-Wno-error=implicit-function-declaration -Wno-error=int-conversion -Wno-error=incompatible-pointer-types"
# --keep-going: without it the whole analysis aborts (exit 3, no report.json) on an Infer
# internal error ("Stack overflow" in the Pulse arithmetic solver on src/quickjs/libbf.c:bf_sqrt).
# The first attempt without it is kept as pulse-default-attempt1-crash.log.
PULSE_FLAGS=(--pulse-only --keep-going --enable-issue-type NULLPTR_DEREFERENCE_LATENT --enable-issue-type NULL_ARGUMENT_LATENT)

stage_worktree() {
    [ -d "$WT" ] || git -C "$REPO" worktree add --detach "$WT" "$SHA"
}

stage_configure() {
    mkdir -p "$BUILD" "$SAOUT"
    cd "$BUILD"
    "$WT/configure" --cc=clang --static-bin --verbose \
        --disable-x11 --disable-alsa --disable-oss-audio --disable-jack --disable-pulseaudio \
        --disable-ssl --disable-platinum --disable-dvb4linux \
        --use-ft=no --use-zlib=no --use-jpeg=no --use-png=no --use-faad=no --use-mad=no \
        --use-xvid=no --use-ffmpeg=no --use-ogg=no --use-vorbis=no --use-theora=no \
        --use-openjpeg=no --use-a52=no \
        --extra-cflags="$EXTRA_CFLAGS" > "$OUT/configure.log" 2>&1
    # `make version` only writes include/gpac/revision.h when SRC/.git is a directory; in a
    # git worktree it is a file, so the header is never generated. Provide it in the build
    # dir (which is on the include path) rather than in the source tree.
    mkdir -p "$BUILD/gpac"
    printf '#define GPAC_GIT_REVISION\t"683-g24c098801-HEAD"\n' > "$BUILD/gpac/revision.h"
    cd "$ROOT"
}

stage_capture() {
    cd "$BUILD"
    rm -rf "$OUT/infer-out" "$OUT/infer-out-capture"
    make clean > /dev/null 2>&1 || true
    ( time "$INFER" capture -j 24 -o "$OUT/infer-out" -- make -j24 ) > "$OUT/capture.log" 2>&1
    cp -a "$OUT/infer-out" "$OUT/infer-out-capture"      # pristine capture for later experiments
    cd "$ROOT"
}

stage_compdb() {
    cd "$BUILD"
    for d in src applications; do make -C "$d" -n -B -w all; done > "$OUT/make-dryrun.log" 2>&1
    python3 "$OUT/mk_compdb.py" "$OUT/make-dryrun.log" "$OUT/compile_commands.json"
    cd "$ROOT"
}

pulse() {  # pulse <tag> <time limit, seconds; 0 = none> [extra flags...]
    local tag="$1" limit="$2"; shift 2
    rm -rf "$OUT/infer-out"
    cp -a "$OUT/infer-out-capture" "$OUT/infer-out"
    cd "$BUILD"
    local rc=0
    ( time timeout "$limit" "$INFER" analyze -j "$PULSE_JOBS" -o "$OUT/infer-out" "${PULSE_FLAGS[@]}" "$@" ) \
        > "$OUT/pulse-$tag.log" 2>&1 || rc=$?
    if [ "$rc" -eq 0 ]; then
        cp "$OUT/infer-out/report.json" "$OUT/report-pulse-$tag.json"
    else
        # Stopped at the time limit: no report-pulse-$tag.json. Dump what the summaries computed
        # so far yield, clearly labelled as partial.
        echo "pulse-$tag: stopped (rc=$rc) after ${limit}s" >&2
        "$INFER" report -o "$OUT/infer-out" "${PULSE_FLAGS[@]}" > "$OUT/pulse-$tag-partial-report.log" 2>&1
        cp "$OUT/infer-out/report.json" "$OUT/report-pulse-$tag-PARTIAL-3h.json"
    fi
    # leave infer-out as the pristine capture again
    rm -rf "$OUT/infer-out"; cp -a "$OUT/infer-out-capture" "$OUT/infer-out"
    cd "$ROOT"
}
stage_pulse-default() { pulse default 0; }
# Brief: stop this run if it exceeds 3 hours. (In the recorded run the 3 h limit was applied
# with `timeout 10800` around this script and `infer report` was run by hand afterwards.)
stage_pulse-large()   { pulse large-budget 10800 --pulse-max-disjuncts 200 --pulse-widen-threshold 12; }

stage_clangsa() {
    mkdir -p "$SAOUT/per-tu"
    ( time python3 - "$OUT/compile_commands.json" "$SAOUT" "$SA_JOBS" <<'EOF'
import json, os, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
db, out, jobs = json.load(open(sys.argv[1])), sys.argv[2], int(sys.argv[3])
def run(i_e):
    i, e = i_e
    a, args, skip = e["arguments"], [], False
    for x in a[1:]:
        if skip: skip = False; continue
        if x == "-c": continue
        if x == "-o": skip = True; continue
        args.append(x)
    cmd = ["clang", "--analyze", "-Xclang", "-analyzer-output=text", "-o", "/dev/null"] + args
    r = subprocess.run(cmd, cwd=e["directory"], capture_output=True, text=True)
    txt = "### TU %s (exit %d)\n%s%s" % (e["file"], r.returncode, r.stdout, r.stderr)
    open(os.path.join(out, "per-tu", "%04d.txt" % i), "w").write(txt)
    return txt
with ThreadPoolExecutor(jobs) as ex:
    parts = list(ex.map(run, enumerate(db)))
open(os.path.join(out, "report.txt"), "w").write("".join(parts))
EOF
    ) > "$SAOUT/time.log" 2>&1
}

[ $# -gt 0 ] || set -- worktree configure capture compdb pulse-default pulse-large clangsa
for s in "$@"; do "stage_$s"; done
