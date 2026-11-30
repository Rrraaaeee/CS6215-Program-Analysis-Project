#!/usr/bin/env bash
# Run Infer Pulse on the vulnerable version of one JasPer bug (autotools-era commits).
# Usage: scripts/run_infer_jasper.sh <bug-id>     (run from the benchmarks directory)
# Requires INFER to point at the infer binary (default: ../tools/infer-linux-x86_64-v1.3.0/bin/infer).
set -euo pipefail
id="$1"
root="$PWD"
infer="${INFER:-$root/../tools/infer-linux-x86_64-v1.3.0/bin/infer}"
out="$root/../results/infer/$id"

scripts/checkout_bug.sh "$id"
cd "realworld/worktrees/$id"
# These commits ship no configure script and do not support out-of-tree builds.
autoreconf -fi
./configure --disable-shared --without-x --disable-opengl
mkdir -p "$out"
rm -rf "$out/infer-out"
# Every checker that applies to C and needs no user-written specification, plus the
# null-related issue types that Infer disables by default.
"$infer" run -j "$(nproc)" -o "$out/infer-out" \
    --pulse --liveness --racerd --starvation --static-constructor-stall-checker \
    --parameter-not-null-checked --self-in-block --bufferoverrun --siof \
    --enable-issue-type NULLPTR_DEREFERENCE_LATENT \
    --enable-issue-type COMPARED_TO_NULL_AND_DEREFERENCED \
    --enable-issue-type NULL_ARGUMENT_LATENT \
    --enable-issue-type CONSTANT_ADDRESS_DEREFERENCE \
    --enable-issue-type CONSTANT_ADDRESS_DEREFERENCE_LATENT \
    -- make -j"$(nproc)"
echo "report: $out/infer-out/report.json"
