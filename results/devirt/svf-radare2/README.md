# SVF indirect-call targets for radare2 @ 59a9dfb: NO RESULT (timeout)

Run on 2026-11-25 with `benchmarks/scripts/run_svf_radare2.py`.

**`wpa -ander` did not finish within the 90-minute wall-time limit and was killed. There is
no `ander.json`.** No other tool or analysis was substituted, and `-fspta` was not run.
The bitcode build and the whole-program link succeeded; only the analysis failed.

## Versions

Same installation as the JasPer run (`results/devirt/svf/README.md`):

| | |
|---|---|
| SVF | 3.4, prebuilt `wpa` from the PyPI wheel `pysvf-1.0.0.73` in `tools/svf-venv` |
| LLVM inside SVF | 21.1.0 |
| Bitcode producer | system clang / llvm-link / llvm-nm 21.1.8 (`/usr/bin`) |
| Python | /usr/bin/python3 3.14.4 |
| radare2 | 59a9dfb (5.4.3-git), `benchmarks/realworld/worktrees/radare2-59a9dfb`, only read |

## Reproduce

    /usr/bin/python3 benchmarks/scripts/run_svf_radare2.py \
        benchmarks/realworld/worktrees/radare2-59a9dfb \
        results/infer/radare2-59a9dfb/compile_commands.json \
        tools/svf-venv results/devirt/svf-radare2 --jobs 24

Options: `--steps compile,link,wpa,parse` (any subset), `--timeout 5400` (seconds),
`--mem-gb 200`. The script exits before the parse step if wpa did not finish.

## What was done

1. **Compile** (5.4 s, 24 jobs): all 1009 translation units of the compilation database, each
   with its own flags, run from its own `directory`, with `-MD/-MMD`, `-pie`, `-L...` and
   `-o` removed and
   `-emit-llvm -g -O0 -Xclang -disable-O0-optnone -fno-discard-value-names -w` appended.
   1009 of 1009 compiled; no extra `-Wno-error` flags were needed (the database already has
   three). Output: `work/bc/<path relative to tree>.bc`.
2. **Link** (21.6 s): one module `work/radare2.bc` (106 MB bitcode) from 994 units
   (list in `work/radare2.units.txt`):
   - all 805 `libr/` units (including `libr/main`) and 188 of the 189 `shlr/` units,
   - `binr/radare2/radare2.c` (its `main` calls `r_main_radare2`).

   Dropped for a duplicate external definition: **`shlr/sdb/src/main.c`** only (`main` of the
   standalone sdb tool). It was the only strong external symbol defined twice
   (checked with `llvm-nm --defined-only` over all units before linking;
   `work/conflicts.json` is empty after the drop).
   Not part of the module by choice: the 14 other `binr/` units (r2agent, r2r x3, rabin2,
   radiff2, rafind2, ragg2, rahash2, rarun2, rasign2, rasm2, ravc2, rax2).

   The module has 20,765 function definitions (12,561 with internal linkage) and 4,543
   indirect call instructions (counted textually in the disassembled IR as calls through an
   SSA value; this is not an SVF number). 258 symbols stay undefined: libc and the bundled
   capstone 4.0.2, which is not in the compilation database.
3. **Analysis**, same options as the JasPer run:

       /usr/bin/time -v wpa -ander -print-fp -stat=false work/radare2.bc

   | | |
   |---|---|
   | outcome | killed by the script's watchdog at the 90-minute limit (SIGKILL, exit 137) |
   | wall time | 1:30:11 (user 4088 s, system 419 s, 83 % CPU, single-threaded) |
   | peak RSS | 64,289,128 kB = 61.3 GiB (`/usr/bin/time -v`); the 200 GB limit was not reached |
   | output | nothing: stdout and stderr of wpa were empty when it was killed (`-print-fp` prints only after solving) |

   RSS observed during the run: 6 GB at 8 min, 34 GB at 18 min, 59 GB at 28 min,
   24 GB at 48 min, 37 GB at 58 min, 30 GB at 78 min, 22 GB at 88 min. Which phase wpa was in
   when killed is unknown, since `-stat=false` output and no progress lines were available.
4. **Parse**: not run. The script has the code (same parser as JasPer, plus
   `name@defining/file` for internal-linkage targets taken from each function's
   `DISubprogram` file), but it was only exercised on the function table of the module, never
   on real wpa output for radare2.

## Files

- `run_info.json` - timings, unit counts, the wpa command and its outcome.
- `work/bc/` - per-unit bitcode; `work/radare2.bc` - linked module; `work/radare2.units.txt`.
- `work/radare2.ander.stderr.txt` - `/usr/bin/time -v` report; `work/radare2.ander.txt` - empty.
- no `ander.json`.

## Caveats

- **The finding is "SVF Andersen (default options) does not finish on whole-program radare2
  in 90 minutes"**, not a statement about its precision. Nothing is known about any call
  site, including `libr/bin/bobj.c:343` (`p->sections (bf)`).
- One run only. The machine was shared: load average was 33-43 at the end of the run, and
  `time` reports 10.9 M major page faults and 83 % CPU, so the process spent part of its time
  waiting. On an idle machine it would get somewhat further in 90 minutes; whether it would
  finish is unknown.
- Not tried (outside the task's limits or instructions): a longer time limit, other Andersen
  solver options, `-steens`, `-fspta`, or per-library modules. Per-library modules would be
  weaker because plugin tables are registered across libraries.
- If the analysis is rerun successfully, note for the naming scheme: 1,467 internal functions
  are defined in headers and 208 in `.inc` files (for example `libr/bin/p/bin_elf.inc`,
  compiled into both `bin_elf.c` and `bin_elf64.c`). `name@file` uses the file containing the
  source text, so copies of such a function from different translation units would get the
  same name and be merged.
- Capstone is external to the module; calls into it are unknown calls.
