#!/bin/bash
# End-to-end reproduction of the results in the report.
#
#   ./reproduce.sh                 Stage 1 only (about one minute, needs only python3).
#   ./reproduce.sh --synthetic     Stage 1, then Stage 2 (re-runs both analyzers on the
#                                  synthetic programs; needs Infer 1.3.0 and clang).
#   ./reproduce.sh --real          Stage 1, then Stage 3 (rewrites JasPer, radare2 and GPAC and
#                                  re-runs the analyzers; run ./setup.sh first; several hours).
#   ./reproduce.sh --all           All three stages.
#
# Stage 1 recomputes every number of Tables 2, 3 and 4 from the stored raw outputs
# (resolver target sets, execution traces, analyzer reports) and compares it with the value
# printed in the report. Stages 2 and 3 regenerate those raw outputs with the analyzers and
# then run Stage 1 again on the new outputs. The LLM steps are not re-run: their stored
# answers (nsa/work/, results/devirt/nolimit/) are the input.
#
# Output: reproduced/tables.txt and a PASS/FAIL line per number. Exit status 0 if all pass.
set -u
cd "$(dirname "$0")"
SYN=0; REAL=0
for a in "$@"; do
  case $a in
    --synthetic) SYN=1 ;;
    --real) REAL=1 ;;
    --all) SYN=1; REAL=1 ;;
    -h|--help) sed -n 2,18p "$0"; exit 0 ;;
    *) echo "unknown option $a"; exit 2 ;;
  esac
done
INFER=tools/infer-linux-x86_64-v1.3.0/bin/infer
need() { for t in "$@"; do [ -e "$t" ] || command -v "$t" >/dev/null || { echo "MISSING: $t (run ./setup.sh first; see README.md)"; exit 3; }; done; }
mkdir -p reproduced

if [ $SYN = 1 ]; then
  echo "== Stage 2: analyzers on the synthetic programs"
  need $INFER clang python3
  # Infer does not write into a folder that holds only a stored report, so clear the old outputs.
  rm -rf experiments/devirt/patterns/out experiments/devirt/bugtypes/out
  experiments/devirt/patterns/run.sh  > reproduced/stage2-patterns.log 2>&1 || { echo "patterns/run.sh failed, see reproduced/stage2-patterns.log"; exit 1; }
  experiments/devirt/bugtypes/run.sh  > reproduced/stage2-bugtypes.log 2>&1 || { echo "bugtypes/run.sh failed, see reproduced/stage2-bugtypes.log"; exit 1; }
fi

if [ $REAL = 1 ]; then
  echo "== Stage 3: rewrite and analyse the real projects (several hours)"
  need $INFER clang python3 benchmarks/realworld/worktrees/gpac-24c0988 benchmarks/realworld/worktrees/radare2-59a9dfb \
       benchmarks/realworld/worktrees/jasper-CVE-2016-8690 \
       results/infer/gpac-24c0988/compile_commands.json results/infer/radare2-59a9dfb/compile_commands.json
  G="src/isomedia/,src/utils/,src/odf/,src/media_tools/"; V=nsa/devirt/run_scoped_variant.sh
  set -e
  PULSE_EXTRA=--keep-going $V gpac-24c0988 $G none none x 8
  EXPORT=1 PULSE_EXTRA=--keep-going $V gpac-24c0988 $G kg8x results/devirt/kallgraph/gpac/sites-with-kallgraph.json kallgraph 8
  EXPORT=1 PULSE_EXTRA=--keep-going $V gpac-24c0988 $G llm8xn results/devirt/nolimit/llm-targets-gpac.json checked 8
  EXPORT=1 PULSE_EXTRA=--keep-going $V gpac-24c0988 $G logonly8x nsa/work/scoped/full/targets-gpac-logonly.json checked 8
  $V radare2-59a9dfb libr/bin/ none none x 8
  EXPORT=1 $V radare2-59a9dfb libr/bin/ kg8x results/devirt/kallgraph/radare2/sites-with-kallgraph.json kallgraph 8
  EXPORT=1 $V radare2-59a9dfb libr/bin/ llm8x nsa/work/scoped/llm-targets-radare2.json checked 8
  nsa/devirt/run_jasper_variant.sh none none x
  nsa/devirt/run_jasper_variant.sh kallgraph results/devirt/kallgraph/jasper/sites-with-kallgraph.json kallgraph
  nsa/devirt/run_jasper_variant.sh llm nsa/work/subject-a/devirt/llm-targets.json targets
  set +e
fi

echo "== Stage 1: recompute Tables 2, 3 and 4 from the raw outputs"
python3 nsa/reproduce_tables.py | tee reproduced/tables.txt
exit ${PIPESTATUS[0]}
