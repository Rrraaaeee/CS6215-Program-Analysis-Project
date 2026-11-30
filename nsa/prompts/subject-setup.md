# Brief: prepare one real-world subject and run the static baselines

Course-project evaluation of null-pointer-dereference (CWE-476) detectors in C.
JasPer is already done; this brief adds project `<PROJECT>` with the same protocol.
All paths are under /home/qingxuan/proj_cs6215 (call it ROOT).

## Inputs
- ROOT/benchmarks/realworld/bugs.json: manifest of CWE-476 CVEs with `fix_commit`,
  `vulnerable_commit` (parent of the fix), `patched_files`, `patched_functions`
  (from diff hunk headers, noisy). Use only entries with `project == "<PROJECT>"`.
- ROOT/benchmarks/realworld/repos/<PROJECT>: blobless git clone (fetches objects on
  demand; network is available). Do not modify its branches; use `git worktree add`
  or `git archive` into ROOT/benchmarks/realworld/worktrees/.
- Infer v1.3.0: ROOT/tools/infer-linux-x86_64-v1.3.0/bin/infer. Clang 21.1.8 at /usr/bin.
- Machine: 80 cores, ample RAM. Other analyses run concurrently: use at most 24 jobs.
- For reference only (how JasPer was done): ROOT/benchmarks/scripts/run_infer_jasper.sh
  and ROOT/benchmarks/README.md.

## Steps
1. **Choose ONE snapshot commit** that contains as many of the project's manifest
   CVEs as possible at the same time. Criterion for "CVE present at snapshot S":
   the fix commit is not an ancestor of S AND the fix's source diff applies to S
   (`git diff <fix>^ <fix> -- <patched source files> | git apply --check` in a
   checkout of S; `--3way`/fuzz not allowed). Search candidate snapshots among the
   `vulnerable_commit`s of the manifest entries and pick the one with the most CVEs
   present. Record for every manifest entry: present / not present and why.
2. **Ground truth.** For each present CVE read the fix diff and record the function
   and line(s) in S where the NULL (or zero/uninitialised) pointer is dereferenced
   (the sink), and a one-sentence root cause from the fix. If the fix shows the bug
   is not a null dereference, say so. Source reading only.
3. **Build and capture.** Check out S into
   ROOT/benchmarks/realworld/worktrees/<PROJECT>-<short sha>, configure a minimal
   static build with optional external dependencies disabled, and capture it with
   `infer capture` (via the build command, or via `--compilation-database` if the
   build system bakes in the compiler). Also keep a compile_commands.json for the
   snapshot (bear, CMake, or the build system's own) at
   ROOT/results/infer/<PROJECT>-<short sha>/compile_commands.json — later steps
   need the exact per-file compile flags. Old code may need
   `-Wno-error=implicit-function-declaration -Wno-error=int-conversion
   -Wno-error=incompatible-pointer-types`.
4. **Pulse baselines** on the capture (output dir ROOT/results/infer/<PROJECT>-<short sha>/infer-out):
   (a) `infer analyze --pulse-only --enable-issue-type NULLPTR_DEREFERENCE_LATENT --enable-issue-type NULL_ARGUMENT_LATENT`
       -> copy report.json to report-pulse-default.json;
   (b) the same plus `--pulse-max-disjuncts 200 --pulse-widen-threshold 12`
       -> report-pulse-large-budget.json. If (b) has not finished after 3 hours, stop
       it and say so.
   Record wall-clock times. Keep the capture (infer-out) in place afterwards: re-run
   (a) last, or keep a pristine copy of the capture as `infer-out-capture`, so that
   later experiments can copy it.
5. **Clang Static Analyzer**: run `clang --analyze -Xclang -analyzer-output=text`
   on every translation unit with its compile flags; write the combined text to
   ROOT/results/clangsa/<PROJECT>-<short sha>/report.txt and record the time.
6. **Score against ground truth.** A CVE counts as detected by a tool if the tool
   reports a null-dereference issue (Pulse: any bug_type containing NULL; Clang SA:
   core.NullDereference or core.NonNullParamChecker) whose reported line is in the
   sink function AND whose message concerns the same pointer; "same function, other
   pointer" is recorded separately as near-miss. Do not label the remaining reports.
7. **Indirect-call statistics** are NOT your job; do not modify the snapshot sources.

## Hard rules
- Source reading and static analysis only. Do not run the built programs on any
  input, do not create input files, do not write or describe inputs that trigger a
  crash, and do not reproduce any CVE dynamically. Building is allowed.
- No personal or project-identifying details in web requests. Web use should not be
  needed beyond git fetches and, if necessary, build documentation.
- Do not edit files outside: ROOT/benchmarks/realworld/worktrees/<PROJECT>-*,
  ROOT/results/infer/<PROJECT>-*, ROOT/results/clangsa/<PROJECT>-*,
  ROOT/benchmarks/scripts/run_baselines_<PROJECT>.sh, ROOT/benchmarks/realworld/ground-truth-<PROJECT>.json.
- Report failures as failures. If the project cannot be built or captured in
  reasonable time, stop and report the exact error; do not substitute partial
  results without saying which translation units are missing.

## Outputs
- ROOT/benchmarks/realworld/ground-truth-<PROJECT>.json: {"project","snapshot",
  "selection": [...per manifest entry: id, cve, present, reason],
  "bugs": [{"id","cve","file","function","sink_lines":[...],"root_cause","is_null_deref",
  "pulse_default","pulse_large","clangsa"  (each: "detected" | "near-miss" | "missed")}]}
- ROOT/benchmarks/scripts/run_baselines_<PROJECT>.sh: the exact commands you ran, runnable from ROOT.
- The report files named above, plus ROOT/results/infer/<PROJECT>-<short sha>/README.md
  with: snapshot sha and date, build configuration, lines of C analysed (cloc or wc),
  number of translation units captured, times, counts of null-dereference reports
  per tool/configuration (reports and distinct functions), and caveats.

## Final message
Snapshot and number of CVEs present; build/capture status; per-tool times and
null-report counts; the detection table (CVE x tool); anything that failed or was skipped.
