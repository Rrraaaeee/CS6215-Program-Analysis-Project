# radare2 @ 59a9dfb — static baselines (CWE-476)

- Snapshot: 59a9dfb60acf8b5c0312061cffd9693fc9526053, 2021-10-30 (radare2 5.4.3-git), worktree
  `benchmarks/realworld/worktrees/radare2-59a9dfb`. Contains 2 of the 6 manifest CVEs
  (CVE-2022-28070, CVE-2022-1382); see `benchmarks/realworld/ground-truth-radare2.json`.
  Tie with 0ae4a5c3e (2017-02-20, CVE-2017-6197 + CVE-2017-6415); the newer one was taken.
- Reproduce: `benchmarks/scripts/run_baselines_radare2.sh` from the project root.

## Build
`./configure --prefix=/usr --without-libuv --without-gperf --disable-loadlibs --without-dylink --without-ptrace-wrap`
then `make -j24`, CC = clang 21.1.8 through the logging wrapper `cc-log.py`,
CFLAGS `-g -O0 -Wno-error=implicit-function-declaration -Wno-error=int-conversion -Wno-error=incompatible-pointer-types`.
No openssl, libuv or gmp; zip, magic, xxhash and capstone are the bundled copies. Build succeeded (26 s): 23 shared libr_* libraries (libr_*.so; this configuration does not produce libr_*.a archives)
and the binr programs (radare2, rabin2, rasm2, rax2, radiff2, rafind2, ragg2, rahash2, rarun2, rasign2, ravc2, r2agent, r2r).

Not a static build: the two static/minimal configurations tried failed and were dropped, so the default shared-library layout was used. The configurations failed and were dropped:
- `--without-capstone`: compile error `p/cs_version.h: 'capstone.h' file not found` (the *_cs plugins are still built)
  -> `build-without-capstone-FAILED.log`. Capstone is therefore the bundled one (make downloads the capstone 4.0.2 tarball).
- `--with-libr` (monolithic libr.a/libr.so): link fails with ~2800 multiple-definition errors between libr_asm.a and
  libr_anal.a -> `build-with-libr-FAILED.log`.

## Capture
- `compile_commands.json`: 1009 translation units = every C file of the snapshot compiled by the build
  (libr 805, shlr 189 [sdb, zip/zlib, grub, gdb, ...], binr 15); last command per file. 719,820 lines in these .c files
  (wc -l, headers excluded; 857,168 lines for all tracked .c/.h under libr, binr, shlr).
- `compile_commands.capstone.json`: 56 TUs of the downloaded capstone 4.0.2. NOT captured or analysed
  (third-party code that is not part of the snapshot tree); calls into capstone are unknown calls for the tools.
- `infer capture --compilation-database`: 1009/1009 files, 20,422 procedures, 2 m 31 s (-j24). Three statements failed to
  translate (cp-demangle.c:6211, pe.c:3641, main/radare2.c:340); the files were otherwise captured.
- `infer-out-capture/` is the pristine capture. `infer-out/` currently holds the large-budget analysis results.

## Results (null-dereference reports)
| Tool / configuration | wall time | jobs | null reports | distinct functions | CVE-2022-28070 | CVE-2022-1382 |
|---|---|---|---|---|---|---|
| Pulse default (`report-pulse-default.json`) | 3 m 25 s | 16 | 1607 (462 NULLPTR_DEREFERENCE, 1145 _LATENT) | 919 | missed | missed |
| Pulse large budget, max-disjuncts 200 / widen 12 (`report-pulse-large-budget.json`) | 19 m 07 s (finished, no cut-off) | 16 | 1982 (507 + 1475 _LATENT) | 1016 | missed | missed |
| Clang SA 21.1.8, default checkers (`results/clangsa/radare2-59a9dfb/report.txt`) | 5 m 00 s | 8 | 77 (53 core.NullDereference, 24 core.NonNullParamChecker) | 68 (heuristic) | missed | missed |

Neither tool has any null report inside `__core_anal_fcn` (canal.c:744-962) or `r_bin_ne_get_segments` (ne.c:71-95),
so there are no near-misses either. Counts come from `score.py`.

## Caveats
- Pulse and Clang SA ran concurrently (16 + 8 jobs), so times are not single-tool-on-idle-machine times.
- Clang SA count is deduplicated by file:line:col:message (78 raw lines; a header warning repeats across TUs);
  "distinct functions" maps a line to the nearest preceding column-0 function header (textual heuristic).
  All 1009 clang --analyze invocations exited 0.
- NULL_ARGUMENT_LATENT was enabled but produced no reports. Reports other than the two sink functions were not labelled.
- CVE-2022-28070: the NULL pointer (sym->type) is read inside libc strcmp, not by a dereference in radare2 code.
- No program was executed; ground truth is from reading the fix diffs.
