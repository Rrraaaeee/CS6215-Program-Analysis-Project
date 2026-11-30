#!/usr/bin/env bash
# Instrumented radare2 59a9dfb (copy of the worktree; same configure options as the baseline build).
set -eu
D=$(dirname "$(realpath "$0")"); W="$D/work"
# tracked files only (the worktree holds the objects of the baseline build), plus the capstone tarball it fetched
SRC="$D/../../benchmarks/realworld/worktrees/radare2-59a9dfb"
rm -rf "$W/radare2"; mkdir -p "$W/radare2"
git -C "$SRC" ls-files -z | (cd "$SRC" && cpio -0pdm --quiet "$W/radare2")
cp "$SRC/shlr/capstone-4.0.2.tar.gz" "$W/radare2/shlr/"
cd "$W/radare2"
F="-g -O0 -fsanitize-coverage=edge,indirect-calls,trace-pc -Wno-error=implicit-function-declaration -Wno-error=int-conversion -Wno-error=incompatible-pointer-types"
L="-L$W -ldyntrace -Wl,-rpath,$W"
CC=clang CFLAGS="$F" LDFLAGS="$L" ./configure --prefix=/usr --without-libuv --without-gperf --disable-loadlibs --without-dylink --without-ptrace-wrap > "$W/radare2-configure.log" 2>&1
make -j24 CC=clang HOST_CC=clang > "$W/radare2-build.log" 2>&1
# clang links its own (empty) coverage callbacks into an executable built with
# -fsanitize-coverage, and they would shadow libdyntrace.so. Relink the tools without the flag.
for t in rabin2 radare2 rasm2 rafind2 rahash2; do
  cmd=$(grep -E "^clang .* $t\.o -L\.\. -o $t " "$W/radare2-build.log" | tail -1 | sed 's/-fsanitize-coverage=[^ ]*//g')
  [ -n "$cmd" ] && (cd "$W/radare2/binr/$t" && eval "$cmd")
done
