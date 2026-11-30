#!/usr/bin/env bash
# Benign workload for the instrumented JasPer: bundled images, every output format,
# then imginfo and imgcmp on the results. Usage: run_jasper.sh <jasper-build> <out-dir>
set -u
J=$(realpath "$1"); O=$(realpath "$2"); mkdir -p "$O/img"; rm -f "$O"/pairs.log*
export DYNTRACE_OUT="$O/pairs.log"
n=0
for f in "$J"/data/images/*; do
  b=$(basename "$f")
  timeout 60 "$J/src/appl/imginfo" -f "$f" >/dev/null 2>&1
  for fmt in jp2 jpc pnm bmp ras mif pgx jpg; do
    out="$O/img/$b.$fmt"
    timeout 120 "$J/src/appl/jasper" -f "$f" -F "$out" -T $fmt >/dev/null 2>&1 && n=$((n+1))
    [ -s "$out" ] || continue
    timeout 60 "$J/src/appl/imginfo" -f "$out" >/dev/null 2>&1
    timeout 60 "$J/src/appl/imginfo" < "$out" >/dev/null 2>&1
    timeout 120 "$J/src/appl/jasper" -f "$out" -F "$O/img/back.pnm" -T pnm >/dev/null 2>&1
    timeout 120 "$J/src/appl/jasper" -T pnm < "$out" > "$O/img/back2.pnm" 2>/dev/null
    timeout 120 "$J/src/appl/imgcmp" -f "$f" -F "$out" -m psnr >/dev/null 2>&1
  done
  # documented options that exercise more paths: debug dumps, colour conversion, the reversible/irreversible wavelets
  timeout 120 "$J/src/appl/jasper" --debug-level 10 -f "$f" -F "$O/img/$b.dbg.jp2" -T jp2 >/dev/null 2>&1
  timeout 120 "$J/src/appl/jasper" --debug-level 10 -f "$O/img/$b.dbg.jp2" -F "$O/img/back.pnm" -T pnm >/dev/null 2>&1
  timeout 120 "$J/src/appl/jasper" --force-srgb -f "$O/img/$b.jp2" -F "$O/img/back.jp2" -T jp2 >/dev/null 2>&1
  timeout 120 "$J/src/appl/jasper" -f "$f" -F "$O/img/$b.real.jpc" -T jpc -O mode=real -O rate=0.5 >/dev/null 2>&1
  timeout 120 "$J/src/appl/jasper" -f "$f" -F "$O/img/$b.int.jpc" -T jpc -O mode=int >/dev/null 2>&1
  timeout 120 "$J/src/appl/jasper" -f "$O/img/$b.real.jpc" -F "$O/img/back.pnm" -T pnm >/dev/null 2>&1
  timeout 120 "$J/src/appl/jasper" -f "$O/img/$b.int.jpc" -F "$O/img/back.pnm" -T pnm >/dev/null 2>&1
  # lossy and tiled JPEG-2000 options exercise more codec paths
  timeout 120 "$J/src/appl/jasper" -f "$f" -F "$O/img/$b.lossy.jp2" -T jp2 -O rate=0.1 -O tilewidth=64 -O tileheight=64 >/dev/null 2>&1
  timeout 120 "$J/src/appl/jasper" -f "$O/img/$b.lossy.jp2" -F "$O/img/back.pnm" -T pnm >/dev/null 2>&1
done
echo "conversions ok: $n; distinct pairs: $(cat "$O"/pairs.log.* | sort -u | wc -l)"
