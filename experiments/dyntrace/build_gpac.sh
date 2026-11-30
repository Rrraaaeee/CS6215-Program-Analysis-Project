#!/usr/bin/env bash
# Instrumented GPAC 24c0988, out of tree, same configure options as the baseline build.
set -eu
D=$(dirname "$(realpath "$0")"); W="$D/work"; WT="$D/../../benchmarks/realworld/worktrees/gpac-24c0988"
rm -rf "$W/gpac"; mkdir -p "$W/gpac/gpac"; cd "$W/gpac"
"$WT/configure" --cc=clang --static-bin --verbose --disable-x11 --disable-alsa --disable-oss-audio --disable-jack --disable-pulseaudio \
  --disable-ssl --disable-platinum --disable-dvb4linux --use-ft=no --use-zlib=no --use-jpeg=no --use-png=no --use-faad=no --use-mad=no \
  --use-xvid=no --use-ffmpeg=no --use-ogg=no --use-vorbis=no --use-theora=no --use-openjpeg=no --use-a52=no \
  --extra-cflags="-g -fsanitize-coverage=edge,indirect-calls,trace-pc -Wno-error=implicit-function-declaration -Wno-error=int-conversion -Wno-error=incompatible-pointer-types" \
  --extra-ldflags="$W/rt.o -ldl" > "$W/gpac-configure.log" 2>&1
printf '#define GPAC_GIT_REVISION\t"683-g24c098801-HEAD"\n' > gpac/revision.h
make -j24 > "$W/gpac-build.log" 2>&1
