# Flattening indirect calls with an LLM to help static analyzers

Artifact for the CS6215 course project report: all scripts, experiments and stored
results, with instructions to reproduce each table and listing of the report. The report
itself is submitted separately. This folder is the root of the artifact.

## Quick start: reproduce the results

    ./reproduce.sh

This takes about one minute and needs only `python3` (no other package). It recomputes
every number of Table 2 (resolution: TP/FN/FP of each resolver), Table 3 (synthetic
programs before and after the rewrite) and Table 4 (rewrite on real code, including the
logging-callback test of Section 4.2) from the raw outputs stored in this folder: the
resolver target sets, the execution traces and the analyzer reports. Each number is
compared with the value printed in the report, with one `PASS` or `FAIL` line per number.
The run ends with `ALL NUMBERS REPRODUCED` and exit status 0; the output is also written to
`reproduced/tables.txt`.

To regenerate the raw outputs with the analyzers as well, run `setup.sh` first. It
downloads Infer and fetches the three benchmark projects, which are not part of this
repository:

    ./setup.sh                 # Infer 1.3.0 + JasPer, radare2, GPAC (about 2 minutes plus downloads)
    ./reproduce.sh --all       # re-run the analyzers, then recompute and check all tables

The stages can also be run separately:

| Command | What it re-runs | Needs | Time |
|---|---|---|---|
| `./reproduce.sh` | scoring and comparison only (stage 1) | `python3` | 1 minute |
| `./reproduce.sh --synthetic` | Infer and the Clang Static Analyzer on the eight synthetic programs, then stage 1 | `clang`, and Infer 1.3.0 under `tools/`: run `./setup.sh tools` first | 2 minutes |
| `./reproduce.sh --real` | the rewrite and both analyzers on JasPer, radare2 and GPAC (unaugmented, KallGraph targets, LLM targets), then stage 1 | the above, plus the three projects: run `./setup.sh subjects` first | several hours |
| `./reproduce.sh --all` | everything above | | |

The rewrites themselves are provided as patches against the original projects in
`patches/` (see `patches/README.md`): apply one with `git apply` to obtain the exact code
the analyzers were run on, without running the rewriter.

Cloning this repository is enough for the default `./reproduce.sh`. The benchmark
projects are not part of the repository and are not submodules: `./setup.sh` fetches them.
`./setup.sh tools` downloads Infer 1.3.0 into `tools/`; `./setup.sh subjects` clones
JasPer, radare2 and GPAC from GitHub, checks out the three analysed commits, configures
JasPer, and builds radare2 and configures GPAC so that their compile databases match this
machine. `./setup.sh` alone does both. Other tools are listed under *Requirements*. A missing tool or checkout is reported
by name before anything runs. The LLM steps are not re-run by the script, because they are
not deterministic: their stored answers (`nsa/work/`, `results/devirt/nolimit/`) are the
input, and the briefs to produce them again are in `nsa/prompts/` and `nsa/workflows/`.
The same holds for the execution traces and for SVF and KallGraph, whose outputs are stored
and whose commands are steps 3 and 6 below. We tested `./reproduce.sh`, `./reproduce.sh --synthetic` and `./setup.sh subjects` on a
copy of this folder. On that fresh setup we also re-ran two of the GPAC runs of `--real`
(unaugmented, and the logging-callback rewrite) and obtained the stored numbers exactly
(+16/-27 functions). The complete `--real` stage chains the commands that produced the
stored runs but was not run again as a whole.

## Overview

The method resolves calls through stored function pointers so that unmodified static
analyzers can follow them:

1. **Resolve.** An LLM agent reads the source and names the functions each indirect call
   site can reach, with file:line evidence. A signature check filters the answers.
2. **Flatten.** A script rewrites each resolved call into guarded direct calls to its
   targets (the original call stays as the last alternative), or emits candidate
   programs, one per implementation.
3. **Analyse.** Infer (Pulse) and the Clang Static Analyzer run unchanged on the
   rewritten copy.

The report evaluates (a) how well the LLM resolves targets, against signature matching,
struct-field matching, SVF and KallGraph, with execution traces as the reference, and
(b) whether the rewrite lets the analyzers find more bugs, on synthetic programs and on
JasPer, radare2 and GPAC.

## Where each result of the report comes from

| Report item | Produced by | Stored in |
|---|---|---|
| Site counts in the Background (28 / 4,545 / 859; stored-pointer shares) | `nsa/devirt/resolve_types.py` | `results/devirt/types-fixed/<subject>.json` |
| Table 2, real projects: reference targets | `experiments/dyntrace/` (instrumented builds, benign inputs, `symbolize.py`) | `results/devirt/dyntrace/<project>/observed.json` |
| Table 2, Signature and Struct field | `nsa/devirt/resolve_types.py` (keys `flta`, `field`) | `results/devirt/types-fixed/` |
| Table 2, SVF | `benchmarks/scripts/run_svf_jasper.py`, `run_svf_compdb.py` | `results/devirt/svf/`, `svf-radare2/`, `svf-gpac/` (stopped at 90 minutes) |
| Table 2, KallGraph | `nsa/devirt/run_kallgraph.py` | `results/devirt/kallgraph/<project>/` |
| Table 2, LLM | agent answers, then `nsa/devirt/sig_check.py` | answers: `nsa/work/subject-a/devirt/llm-targets.json` (JasPer), `nsa/work/scoped/llm-targets-{radare2,gpac}.json` (first run, limit of 40 functions per call), `nsa/work/scoped/full/` (the 15 calls resolved again without the limit); checked and merged: `results/devirt/nolimit/` |
| Table 2, all scores | `nsa/devirt/score_dyn.py` | `results/devirt/dyntrace/jasper/scores.json`, `results/devirt/types-fixed/scores-*.json`, `results/devirt/dyntrace/{radare2,gpac}/scores-scope.json`, `results/devirt/nolimit/scores-*-scope.json` (LLM, final) |
| Table 2, Synthetic column | `experiments/devirt/resolvers/` (`run_svf.py`, `score.py`, drivers) | `results/devirt/synthetic/` |
| Listing 4 (SVF and padding) | `experiments/devirt/resolvers/svf-padding/` | its `README.md` |
| Listing 5 (KallGraph and mutually recursive types) | `experiments/devirt/resolvers/kallgraph-recursive-types/` | its `README.md`; JasPer: `results/devirt/kallgraph/jasper/` |
| KallGraph and the variadic print callback | `results/devirt/kallgraph/radare2/kallgraph-sites.json` against `results/devirt/dyntrace/radare2/observed.json` | same |
| Table 3 (synthetic programs before/after the rewrite) | `experiments/devirt/patterns/run.sh`, `experiments/devirt/bugtypes/run.sh`, `experiments/devirt/resolvers/run_rewrite.sh` | `experiments/devirt/{patterns,bugtypes}/out/`, `results/devirt/synthetic/rewrite-summary.txt` |
| Table 4 (rewrite on real code) | `nsa/devirt/run_scoped_variant.sh`, `run_jasper_variant.sh`, then `nsa/devirt/new_defects.py` | runs: `results/devirt/scoped/<subject>/{none,kg8x,llm8x,llm8xn}/`, `results/devirt/jasper/{none,kallgraph,llm}/`; counts: `results/devirt/scoped/new-defects.txt`; labels: `results/labels/scoped-gained-and-baseline-samples.json` |
| Section 4.2 point 3 (why GPAC loses reports: logging callback) | `nsa/devirt/run_scoped_variant.sh` with `nsa/work/scoped/full/targets-gpac-logonly.json` (only the two calls in `gf_log`, `gf_log_va_list`), then `nsa/devirt/new_defects.py ... none logonly8x llm8x` | `results/devirt/scoped/gpac-24c0988/logonly8x/` |
| Listing 6 and why the KallGraph configuration misses it | `nsa/devirt/kg_pdb_variants.py` + `run_scoped_variant.sh` | `results/devirt/scoped/radare2-59a9dfb/{kg8xL,kg8x2t,kg8xgn5}/` |
| Known CVEs of other bug types (Section 4.2) | `benchmarks/scripts/nvd_query_all.py`, `build_othertypes_manifest.py`, `nsa/devirt/score_other_types.py` | `benchmarks/realworld/bugs-other-types.json`, `results/devirt/other-type-cves/` |
| Candidate programs on JasPer | `nsa/devirt/run_jasper_variant.sh` with `ASSUME`, `nsa/validate.py`, `nsa/devirt/strict_confirm.py` | `results/devirt/jasper/spec*`, `results/devirt/jasper-nsa/` |
| The 28 known CVEs (Section 4.3) | manifest scripts in `benchmarks/scripts/`; baseline runs; CVE path tracing by agents | `benchmarks/realworld/bugs.json`, `ground-truth-*.json`, `results/infer/`, `results/labels/cve-paths-verified.json` |
| Rewrites with oracle targets (Section 4.3) | `nsa/devirt/run_scoped_variant.sh` with `nsa/work/targeted/<id>.json` | `results/devirt/scoped/<subject>/t*`, `results/devirt/gpac-spec/` |
| Synthetic programs without indirect calls (Section 4.3) | `experiments/devirt/heapflow/` | its `out-*` folders |

Notes on corrections made during the project, with the numbers before and after, are
in `results/devirt/dyntrace/README.md`.

## Layout

| Path | Contents |
|---|---|
| `nsa/devirt/` | The tool: site lister and type-based resolvers (`resolve_types.py`), signature check (`sig_check.py`), rewriter (`rewrite.py`: direct-call rewrite, `--assume` candidate programs, `--export`, `--max-targets`), runners (`run_*_variant.sh`), comparison and scoring scripts, KallGraph runner and patches |
| `nsa/prompts/`, `nsa/workflows/` | Every LLM brief verbatim: `prompts/resolve.md` (target resolution), `prompts/label.md`; workflows for the scoped resolution, CVE path tracing and labelling with two labellers and a judge |
| `nsa/work/` | LLM outputs used by the report (targets, labels' inputs, oracle targets) |
| `experiments/devirt/` | Synthetic programs: `patterns/` (four coding patterns), `bugtypes/` (four other bug types), `heapflow/` (analyzer limits), `resolvers/` (all resolvers on the synthetic programs, plus the two reproductions) |
| `experiments/dyntrace/` | Execution traces: runtime `rt.c` for clang's `-fsanitize-coverage=edge,indirect-calls,trace-pc`, build and run scripts, `symbolize.py` |
| `benchmarks/` | CVE manifests, ground truth from public fixes, fetch and baseline scripts |
| `results/` | Stored outputs of every run (analyzer reports as JSON, resolver outputs, scores, labels) |

Other material from earlier stages of the project, not reported in the final paper, is
kept for completeness: `experiments/pulse-reductions/`, `experiments/harness-feasibility/`,
`results/agent/`, `results/nsa/`, the whole-project struct-field
rewrites (`results/devirt/{radare2-59a9dfb,gpac-24c0988}/`) and the struct-field scoped
variants (`results/devirt/scoped/*/field8*`). The Juliet suite and its runs are not
included; the scripts that used it (`benchmarks/scripts/*juliet*`) remain.

Not in the repository (rebuilt or downloaded by the scripts): `tools/` (Infer, SVF,
LLVM 14, KallGraph), project clones and checkouts under
`benchmarks/realworld/{repos,worktrees}/`, `blind/` (history-free source copies given to
the agents), Infer capture databases, bitcode, and the instrumented builds and test
inputs under `experiments/dyntrace/work/`.

## Requirements

- Linux x86-64, Python 3, `git`, `make`, `autoconf`/`automake`/`libtool`, `cmake`.
  32 GB of memory is enough for everything except SVF on radare2 and GPAC, which we
  stopped at 64 and 56 GB.
- Clang 21 (`clang`, `llvm-link`, `llvm-symbolizer`); the study used 21.1.8.
- Infer v1.3.0: unpack `infer-linux-x86_64-v1.3.0.tar.xz` from
  https://github.com/facebook/infer/releases/tag/v1.3.0 under `tools/`.
- SVF 3.4: `pip install pysvf==1.0.0.73` into `tools/svf-venv` (only its `wpa` binary is used).
- KallGraph (https://github.com/seclab-ucr/KallGraph, commit 058f9b5): LLVM 14.0.6 release
  under `tools/llvm14`, Z3 4.8.8 under `tools/z3-4.8.8`, KallGraph under
  `tools/kallgraph-src`; apply `nsa/devirt/kallgraph-build.patch` and
  `kallgraph-printer.patch` (an output printer only).
- Subjects: JasPer https://github.com/jasper-software/jasper (4549e05), radare2
  https://github.com/radareorg/radare2 (59a9dfb), GPAC https://github.com/gpac/gpac (24c0988).
- For the LLM steps: a coding agent that can read and search files and write one output
  file. The study used Claude Code with Claude Fable 5.2 (JasPer, synthetic programs) and
  Claude Opus 5.5 (radare2 and GPAC scopes, labels).

## Reproducing the results

Run every command from the root of this folder (the scripts use paths relative to it,
such as `tools/` and `benchmarks/realworld/worktrees/`). The LLM steps are not deterministic; their
stored outputs let every later step be rerun without an LLM.

1. **Subjects.**
   `(cd benchmarks && scripts/fetch_subjects.sh && python3 scripts/build_realworld_manifest.py .)`.
   JasPer: `(cd benchmarks && scripts/checkout_bug.sh jasper-CVE-2016-8690)`, then configure it
   (`autoreconf -fi && ./configure --disable-shared --without-x --disable-opengl`).
   radare2 and GPAC: `benchmarks/scripts/run_baselines_{radare2,gpac}.sh` check out the
   snapshot, build it and write `results/infer/<subject>/compile_commands.json`.
2. **Sites and type-based resolvers.**
   `python3 nsa/devirt/resolve_types.py --src <tree> --compdb <compile_commands.json> --out results/devirt/types-fixed/<subject>.json`
   (JasPer: `--cflags "-DHAVE_CONFIG_H -I <tree>/src/libjasper/include" <tree>/src/libjasper <tree>/src/appl`).
3. **SVF and KallGraph.** `benchmarks/scripts/run_svf_jasper.py`, `run_svf_compdb.py`;
   `python3 nsa/devirt/run_kallgraph.py --src <tree> --compdb <compile_commands.json> --sites results/devirt/types-fixed/<subject>.json --out results/devirt/kallgraph/<subject>`.
4. **LLM resolution.** Export the source without history
   (`git -C <repo> archive <commit> | tar -x -C blind/<subject>/src`), split the sites into
   chunks of at most 25 and give one fresh agent per chunk the brief in
   `nsa/workflows/resolve-scoped-and-trace-cves.js` (JasPer and the synthetic programs:
   `nsa/prompts/resolve.md`). For the final results the sentence that lets the agent stop
   after 40 functions is replaced by an instruction to enumerate every member.
5. **Signature check.**
   `python3 nsa/devirt/sig_check.py <llm-targets.json> results/devirt/types-fixed/<subject>-sites.json <tree> <out.json> [<answers of sites resolved again>]`.
6. **Execution traces and scores.** `experiments/dyntrace/build_{radare2,gpac}.sh`,
   `run_{jasper,radare2,gpac}.sh`, `symbolize.py` (benign inputs only: JasPer's bundled
   images, `radareorg/radare2-testbins` without fuzzed or crashing files, the media of
   `gpac/testsuite`), then
   `python3 nsa/devirt/score_dyn.py <observed.json> --sites <scope sites> NAME=<file>:<key> ...`.
7. **Synthetic programs.** `experiments/devirt/patterns/run.sh`,
   `experiments/devirt/bugtypes/run.sh`, `experiments/devirt/resolvers/run_rewrite.sh`.
8. **Rewrite and analyse (Table 4).**

       # unaugmented
       PULSE_EXTRA=--keep-going nsa/devirt/run_scoped_variant.sh gpac-24c0988 src/isomedia/,src/utils/,src/odf/,src/media_tools/ none none x 8
       nsa/devirt/run_scoped_variant.sh radare2-59a9dfb libr/bin/ none none x 8
       # LLM and KallGraph targets, with export of static callees
       EXPORT=1 PULSE_EXTRA=--keep-going nsa/devirt/run_scoped_variant.sh gpac-24c0988 src/isomedia/,src/utils/,src/odf/,src/media_tools/ llm8xn results/devirt/nolimit/llm-targets-gpac.json checked 8
       EXPORT=1 nsa/devirt/run_scoped_variant.sh radare2-59a9dfb libr/bin/ llm8x nsa/work/scoped/llm-targets-radare2.json checked 8
       EXPORT=1 nsa/devirt/run_scoped_variant.sh radare2-59a9dfb libr/bin/ kg8x results/devirt/kallgraph/radare2/sites-with-kallgraph.json kallgraph 8
       # JasPer
       nsa/devirt/run_jasper_variant.sh llm nsa/work/subject-a/devirt/llm-targets.json targets
       nsa/devirt/run_jasper_variant.sh kallgraph results/devirt/kallgraph/jasper/sites-with-kallgraph.json kallgraph
       # functions gained/lost and new dereference sites
       python3 nsa/devirt/new_defects.py results/devirt/scoped/radare2-59a9dfb none kg8x llm8x
       python3 nsa/devirt/new_defects.py results/devirt/scoped/gpac-24c0988 none kg8x llm8xn
       python3 nsa/devirt/new_defects.py results/devirt/jasper none kallgraph llm --report report-pulse-large.json

   The stored GPAC variants `llm8x` and `llm8xn` (earlier and corrected signature check)
   give identical reports. The sites resolved again without the limit all have more than
   eight targets, so they do not change the rewrite.
9. **Labels.** `nsa/workflows/label-rewrite-reports.js` (two labellers and a judge);
   stored in `results/labels/`.

## Agent use

An agent (Claude Code, Codex) can reproduce the deterministic steps by following the
list above. The LLM steps are the briefs in `nsa/prompts/` and `nsa/workflows/`. Agents
that produce targets or labels must only read source (no build or execution of the
subjects) and must not open `results/` or `benchmarks/`.

## Known limits

- Labels and CVE paths come from LLM agents under written protocols and were not reviewed
  by a person. No bug was reproduced by running a program.
- The execution traces reach 23 of 28 JasPer sites, 476 of 768 radare2 sites and 58 of 223
  GPAC sites, so targets that were not observed are an upper bound on false targets.
- The 15 calls resolved again without the enumeration limit were resolved after the traces
  had been collected; the agents could not read the traces.
- The type-based resolvers are our reimplementation, not the released MLTA tool.
  KallGraph was built for the Linux kernel and is run here, as released, on LLVM 14
  bitcode of user-space code.
- Scoped runs treat callees outside the scope as unknown code.
- Paths inside stored result files are absolute paths of the machine the study ran on.
