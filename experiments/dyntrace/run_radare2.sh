#!/usr/bin/env bash
# Benign workload for the instrumented radare2: the project's public test binaries
# (github.com/radareorg/radare2-testbins). Directories and files of fuzzed or crashing
# inputs are excluded. At most 25 files of at most 5 MB per format directory.
# Usage: run_radare2.sh <radare2-build> <testbins> <out-dir>
set -u
R=$(realpath "$1"); T=$(realpath "$2"); O=$(realpath "$3"); mkdir -p "$O"; rm -f "$O"/pairs.log.* "$O/files.txt"
export DYNTRACE_OUT="$O/pairs.log"
export LD_LIBRARY_PATH=$(find "$R/libr" -name "*.so" -printf "%h\n" | sort -u | tr '\n' ':')
export R2B="$R/binr"
for d in "$T"/*/; do
  case "$(basename "$d")" in fuzzed|fuzzmachobinds|src|headers|regprofile|rr2|tests_65306|cert) continue;; esac
  find "$d" -maxdepth 2 -type f -size -5M ! -name "*.s" ! -name "*.c" ! -name "*.h" ! -name "*.txt" ! -name "*.md" ! -name "Makefile" \
    | grep -viE "fuzz|crash|poc|cve|issue|overflow|bug|hang|oob|asan|leak|uaf|segv|malformed|corrupt|invalid|bad" | sort | head -25
done > "$O/files.txt"
one() {
  f="$1"
  timeout 60 "$R2B/rabin2/rabin2" -I "$f" >/dev/null 2>&1
  timeout 60 "$R2B/rabin2/rabin2" -g "$f" >/dev/null 2>&1
  timeout 60 "$R2B/rabin2/rabin2" -j -ieSszRHEMClLx "$f" >/dev/null 2>&1
  timeout 60 "$R2B/rabin2/rabin2" -d -r "$f" >/dev/null 2>&1
  timeout 90 "$R2B/radare2/radare2" -N -q -c "ia;iS;is;ii;ic;iz;ie;iM;ir;ih;aa;afl;pd 16;pdf;px 32" "$f" >/dev/null 2>&1 </dev/null
}
export -f one
xargs -a "$O/files.txt" -d '\n' -P 24 -I{} bash -c 'one "$1"' _ {}
echo "files: $(wc -l < "$O/files.txt"); distinct pairs: $(cat "$O"/pairs.log.* | sort -u | wc -l)"
