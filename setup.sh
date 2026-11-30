#!/bin/bash
# Fetch what ./reproduce.sh --synthetic and --real need. Nothing here is needed for the
# default ./reproduce.sh.
#
#   ./setup.sh tools      download Infer 1.3.0 into tools/ (needed by --synthetic and --real)
#   ./setup.sh subjects   clone JasPer, radare2 and GPAC, check out the three analysed
#                         commits into benchmarks/realworld/worktrees/, configure JasPer, and
#                         build radare2 / configure GPAC to write their compile databases
#                         (results/infer/<subject>/compile_commands.json) for this machine
#   ./setup.sh            both
#
# Needs: git, curl, tar with xz, clang, make, autoconf/automake/libtool (JasPer), python3.
# Download: about 0.5 GB for Infer and about 1 GB for the three clones.
set -euo pipefail
cd "$(dirname "$0")"; ROOT=$PWD
what=${1:-all}

tools() {
  local d=tools/infer-linux-x86_64-v1.3.0
  if [ -x $d/bin/infer ]; then echo "Infer already present"; return; fi
  mkdir -p tools
  echo "== downloading Infer 1.3.0"
  curl -L --fail -o tools/infer.tar.xz https://github.com/facebook/infer/releases/download/v1.3.0/infer-linux-x86_64-v1.3.0.tar.xz
  tar -xJf tools/infer.tar.xz -C tools && rm tools/infer.tar.xz
  $d/bin/infer --version | head -1
}

subjects() {
  command -v clang >/dev/null || { echo "MISSING: clang"; exit 3; }
  echo "== cloning JasPer, radare2 and GPAC"
  (cd benchmarks && scripts/fetch_subjects.sh)
  echo "== JasPer 4549e05"
  (cd benchmarks && scripts/checkout_bug.sh jasper-CVE-2016-8690)
  (cd benchmarks/realworld/worktrees/jasper-CVE-2016-8690 && [ -f Makefile ] || \
     { autoreconf -fi && ./configure --disable-shared --without-x --disable-opengl; }) > setup-jasper.log 2>&1 \
     || { echo "JasPer configure failed, see setup-jasper.log"; exit 1; }
  echo "== radare2 59a9dfb: check out and build (writes the compile database)"
  benchmarks/scripts/run_baselines_radare2.sh checkout build
  echo "== GPAC 24c0988: check out and configure (writes the compile database)"
  benchmarks/scripts/run_baselines_gpac.sh worktree configure compdb
  for s in radare2-59a9dfb gpac-24c0988; do
    python3 -c "import json,sys; d=json.load(open(sys.argv[1])); print(sys.argv[1], len(d), 'translation units')" results/infer/$s/compile_commands.json
  done
}

case $what in
  tools) tools ;;
  subjects) subjects ;;
  all) tools; subjects ;;
  *) sed -n 2,14p "$0"; exit 2 ;;
esac
echo "setup done"
