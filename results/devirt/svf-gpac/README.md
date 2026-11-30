# SVF indirect-call targets for GPAC @ 24c0988: NO RESULT (timeout)

Run on 2026-11-25 with `benchmarks/scripts/run_svf_compdb.py` (the generalised form of
`run_svf_radare2.py`, which is now a thin wrapper around it).

**`wpa -ander` did not finish within the 90-minute wall-time limit and was killed. There is
no `ander.json`, and therefore no score.** No other tool or analysis was substituted, and
`-fspta` was not run (it was conditional on Andersen finishing in under 15 minutes).
The bitcode build and the whole-program link succeeded; only the analysis failed.

## Versions

Same installation as the JasPer and radare2 runs:

| | |
|---|---|
| SVF | 3.4, prebuilt `wpa` from the PyPI wheel `pysvf-1.0.0.73` in `tools/svf-venv` |
| LLVM inside SVF | 21.1.0 |
| Bitcode producer | system clang / llvm-link / llvm-nm 21.1.8 (`/usr/bin`) |
| Python | /usr/bin/python3 3.14.4 |
| GPAC | 24c0988, `benchmarks/realworld/worktrees/gpac-24c0988`, build dir `results/infer/gpac-24c0988/build`; both only read |

## Reproduce

From the project root:

    /usr/bin/python3 benchmarks/scripts/run_svf_compdb.py \
        benchmarks/realworld/worktrees/gpac-24c0988 \
        results/infer/gpac-24c0988/compile_commands.json \
        tools/svf-venv results/devirt/svf-gpac \
        --name gpac --exclude 'applications/mp4box/*' --jobs 16 \
        --timeout 5400 --mem-gb 150

(Actually run as two invocations: `--steps compile,link`, then `--steps wpa,parse`.)
The script exits before the parse step if wpa did not finish.

## What was done

1. **Compile** (20.0 s, 16 jobs): all 382 translation units of the compilation database, each
   with its own flags, run from its own `directory`, with `-c`/`-o` removed and
   `-emit-llvm -g -O0 -Xclang -disable-O0-optnone -fno-discard-value-names -w` appended
   (the database's `-O3` is overridden by the later `-O0`). 382 of 382 compiled.
   Output: `work/bc/<path relative to tree>.bc`.
2. **Link** (46.6 s): one module `work/gpac.bc` (51 MB bitcode) from 378 units
   (list in `work/gpac.units.txt`):
   - all 377 library units: 375 under `src/` plus `modules/dektec_out/dektec_video_decl.c`
     and `modules/validator/validator.c` (the database lists them as `src/../modules/...`),
   - `applications/gpac/main.c` (the only source file of the `gpac` application).

   Left out: the 4 MP4Box units **`applications/mp4box/main.c`, `filedump.c`,
   `fileimport.c`, `live.c`**. The only strong external symbol they share with the module is
   `main` (checked with `llvm-nm --defined-only`); `main.c` would make llvm-link fail, and
   the other three were left out with it because they belong to the same program.
   `work/conflicts.json` is empty for the linked set.

   The module has 14,217 function definitions (7,080 with internal linkage) and 857
   indirect call instructions (counted textually in the disassembled IR as calls whose
   callee is an SSA value, inline asm excluded; this is not an SVF number). 197 symbols
   stay undefined (system libraries: libc, libm, pthread, dl, sockets, ...).
3. **Analysis**, same options as the JasPer and radare2 runs:

       /usr/bin/time -v wpa -ander -print-fp -stat=false work/gpac.bc

   | | |
   |---|---|
   | outcome | killed by the script's watchdog at the 90-minute limit (SIGKILL, exit 137) |
   | wall time | 1:30:07 (user 3949 s, system 439 s, 81 % CPU, single-threaded) |
   | peak RSS | 56,471,604 kB = 53.9 GiB (`/usr/bin/time -v`); the 150 GB limit was not reached |
   | output | nothing: wpa's stdout was empty when it was killed (`-print-fp` prints only after solving) |

   Which phase wpa was in when killed is unknown (`-stat=false`, no progress lines).
4. **Parse / score**: not run, since there is no wpa output. Consequently
   `nsa/devirt/score_targets.py` was not run against
   `benchmarks/realworld/indirect-calls-gpac-sample.json`: SVF has an entry for 0 of the 30
   sample sites because it has no entries at all.

## Files

- `run_info.json` - timings, unit counts, the wpa command and its outcome.
- `work/bc/` - per-unit bitcode; `work/gpac.bc` - linked module; `work/gpac.units.txt`.
- `work/gpac.ander.stderr.txt` - `/usr/bin/time -v` report; `work/gpac.ander.txt` - empty.
- `work/wpa_parse.log` - script output of the analysis step.
- no `ander.json`.

## Caveats

- **The finding is "SVF Andersen (default options) does not finish on whole-program GPAC
  (libgpac + gpac application) in 90 minutes"**, not a statement about its precision.
  Nothing is known about any call site.
- One run only, on a shared machine: `time` reports 81 % CPU and 11.4 M major page faults,
  so the process spent part of its time waiting on I/O. Whether it would finish with more
  time or on an idle machine is unknown.
- Not tried (outside the task's limits): a longer time limit, other Andersen solver options,
  `-steens`, `-fspta`, or smaller modules (for example without `src/quickjs`). Smaller
  modules would lose targets registered across the library (filter registry, JS bindings).
- The parse step in `run_svf_compdb.py` was changed relative to the old radare2 script
  (internal-linkage targets are named `name@<.c file of the translation unit>`, taken from
  the `DICompileUnit` of the function's `DISubprogram`; callers are written as plain names).
  This code has **not been exercised on real wpa output**, for GPAC or radare2; it must be
  checked the first time an analysis finishes.
- `run_svf_radare2.py` was rewritten as a wrapper; only its `--help` was run afterwards. The
  radare2 analysis was not rerun.
- The build configuration is the one in the compilation database (`-DGPAC_MP4BOX_MINI
  -DGPAC_STATIC_MODULES`, no optional third-party codecs); code disabled by that
  configuration is not in the module.
