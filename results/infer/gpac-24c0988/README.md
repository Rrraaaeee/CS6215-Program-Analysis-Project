# GPAC snapshot 24c0988 - static baselines (Infer Pulse, Clang Static Analyzer)

Commands: `benchmarks/scripts/run_baselines_gpac.sh` (run from the project root).
Ground truth and per-CVE verdicts: `benchmarks/realworld/ground-truth-gpac.json`.

## Snapshot
- Commit 24c0988016bfc3721f2775b1ca03af1bc2554e57, 2021-04-08 ("addded planar audio split in reframer"), GPAC 1.1.0-DEV.
- 20 of the 40 manifest CVE entries are present (fix not an ancestor and fix diff applies with
  `git apply --check`). Four candidate snapshots tie at 20 (2da2f68bff, da69ad1f97, 24c0988016,
  758135e91e); this one was taken as the first of the tied ones in sha order. Of the other 20
  entries, 8 are already fixed at the snapshot and 12 have fixes that do not apply (later code).
- Checked out as a git worktree at `benchmarks/realworld/worktrees/gpac-24c0988`; the tree is
  unmodified (`git status` clean). Build is out of tree in `build/` here.

## Build configuration
`configure --cc=clang --static-bin --verbose --disable-x11 --disable-alsa --disable-oss-audio
--disable-jack --disable-pulseaudio --disable-ssl --disable-platinum --disable-dvb4linux
--use-{ft,zlib,jpeg,png,faad,mad,xvid,ffmpeg,ogg,vorbis,theora,openjpeg,a52}=no
--extra-cflags="-Wno-error=implicit-function-declaration -Wno-error=int-conversion -Wno-error=incompatible-pointer-types"`
- Resulting config.h: GPAC_STATIC_BUILD, GPAC_HAS_QJS, GPAC_DISABLE_ZLIB, GPAC_DISABLE_3D; CFLAGS
  include `-O3 -DNDEBUG` (asserts compiled out), `-DGPAC_MP4BOX_MINI -DGPAC_STATIC_MODULES`.
- Targets built: libgpac_static.a, MP4Box, gpac (clang 21.1.8). Build succeeded with no compile errors.
- `gpac/revision.h` is hand-written into `build/gpac/` because the Makefile only generates it
  when `SRC/.git` is a directory (it is a file in a worktree).

## Size
- 382 translation units captured (377 in libgpac: 375 under src/ incl. 5 bundled QuickJS files, plus 2 static modules; 5 application files:
  4 MP4Box + 1 gpac); 382/382 compiled.
- 666,685 physical lines in those 382 .c files (`wc -l`; headers not counted; cloc not installed).
- `compile_commands.json` (382 entries) was derived from `make -n -B -w` (`make-dryrun.log`, `mk_compdb.py`).

## Times (wall clock) and null-dereference report counts
| Tool / configuration | Jobs | Wall time | Status | Null reports | Distinct functions |
|---|---|---|---|---|---|
| infer capture | 24 | 1m26s | ok | - | - |
| Pulse default (`report-pulse-default.json`) | 24 | 39m34s | ok (with `--keep-going`) | 4054 (464 NULLPTR_DEREFERENCE + 3590 NULLPTR_DEREFERENCE_LATENT; 7180 issues of all types) | 1584 |
| Pulse large budget (`--pulse-max-disjuncts 200 --pulse-widen-threshold 12`) | 24 | > 3h, stopped | NOT FINISHED, no `report-pulse-large-budget.json` | - | - |
| ... partial (`report-pulse-large-budget-PARTIAL-3h.json`) | - | - | incomplete | 5591 (581 + 5010; 8912 issues) | 1821 |
| Clang SA (`results/clangsa/gpac-24c0988/report.txt`) | 8 | 8m28s | ok, 382/382 TUs exit 0 | 48 distinct (40 core.NullDereference + 8 core.NonNullParamChecker; 122 warnings of all checkers) | 41 |

"Null reports" for Pulse = bug_type containing NULL (no NULL_ARGUMENT* issue was reported).
Report counts are not labelled true/false positive.

## Detection of the 20 present CVEs
| | detected | near-miss (sink function, other pointer) | missed |
|---|---|---|---|
| Pulse default | 1 (CVE-2021-31259) | 8 | 11 |
| Pulse large budget | not available (timeout) | | |
| Pulse large budget, partial 3h report | 1 (CVE-2021-31259) | 9 | 10 |
| Clang SA | 0 | 0 | 20 |

Per-CVE verdicts are in the ground-truth file. `score.py <report.json>|clangsa` lists the null
reports that fall in the sink functions; the same-pointer decision was made by reading them.

## Caveats
- Pulse without `--keep-going` aborts with exit 3 and no report ("Stack overflow" in the Pulse
  arithmetic solver while analysing `src/quickjs/libbf.c:bf_sqrt`); that first attempt
  (16 jobs, 32m44s) is kept as `pulse-default-attempt1-crash.log`. Both recorded Pulse runs
  therefore add `--keep-going`; `bf_sqrt` has no summary. This is the only deviation from the
  prescribed Pulse command line.
- The large-budget run was killed by `timeout 10800` (3 h, including a few seconds of copying
  the capture). All 382 files had been reported "DONE" once after about 56 min, but the analysis
  was still running (results.db at 19 GB, still being written) when stopped. The PARTIAL report
  was produced afterwards with `infer report` from the summaries present at that point
  (15,573 specs for 15,779 defined procedures); it is not a result of a completed analysis and
  must not be compared as such.
- Clang SA ran with 8 jobs concurrently with the crashed 16-job Pulse attempt, so its time is
  for 8 jobs on a loaded machine. Its default checker set and default (per-TU) analysis were used.
- Ground truth: 4 of the 20 present CVEs are, judging by the fix, not plain NULL dereferences
  (`is_null_deref: false`): CVE-2021-32134 and CVE-2021-32139 (box/sample-entry type confusion),
  CVE-2021-40564 (negative array index), CVE-2021-40575 (short-buffer parse). Two more
  (CVE-2026-1415, CVE-2026-1417) pass a NULL string to a printf-style `%s`, so the dereference
  itself is inside libc.
- Some sinks are in a callee of the function named by the CVE or vice versa; `related_functions`
  in the ground truth lists those. No report on the right pointer was found in them either.
- Zlib is disabled, so zlib-dependent code paths (GPAC_DISABLE_ZLIB) are not compiled; none of the
  sinks is in such code. Disabled external modules (ffmpeg, X11, audio, etc.) are not analysed.
- `infer-out/` and `infer-out-capture/` are both the pristine capture (no analysis results);
  the analysis databases were not kept (the large-budget one was 19 GB).
- Programs were built but never executed.
