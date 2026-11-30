# SVF indirect-call targets for JasPer @ 4549e05

Produced by `benchmarks/scripts/run_svf_jasper.py` on 2026-11-25. Every target list in
`ander.json` / `fspta.json` is parsed from the output of SVF's own `wpa -print-fp`; nothing
is reimplemented or post-filtered.

## Versions

| | |
|---|---|
| SVF | 3.4 (`SVFConfigVersion.cmake`), from the PyPI wheel `pysvf-1.0.0.73-cp314-cp314-manylinux_2_39_x86_64.whl` (SVF-Python). Only its prebuilt `wpa` binary is used. |
| LLVM inside SVF | 21.1.0 (linked into `libSvfLLVM.so.3`; the wheel ships no clang) |
| Bitcode producer | system clang / llvm-link 21.1.8 (`/usr/bin`) - same major version, read without complaint |
| Python | /usr/bin/python3 3.14.4 |

Install (no root):

    /usr/bin/python3 -m venv --without-pip tools/svf-venv        # ensurepip is not available
    /usr/bin/python3 -m pip --python tools/svf-venv/bin/python install pysvf==1.0.0.73

`wpa` ends up at `tools/svf-venv/lib/python3.14/site-packages/pysvf/SVF/Release-build/bin/wpa`.

## Reproduce

    /usr/bin/python3 benchmarks/scripts/run_svf_jasper.py \
        benchmarks/realworld/worktrees/jasper-CVE-2016-8690 tools/svf-venv results/devirt/svf

The source tree is only read. What the script does:

1. Compile every `src/libjasper/**/*.c` except `jpg/jpg_dec.c` and `jpg/jpg_enc.c` (52 files),
   plus `src/appl/{jasper,imginfo,imgcmp,tmrdemo}.c`:

       clang -c -emit-llvm -g -O0 -DHAVE_CONFIG_H -Xclang -disable-O0-optnone -fno-discard-value-names \
         -Wno-error=implicit-function-declaration -Wno-error=implicit-int \
         -Wno-error=incompatible-function-pointer-types -w \
         -I <tree>/src/libjasper/include -I <dir of file> <file> -o <out>.bc

2. Link four whole-program modules, `libjasper+<app>.bc`, with `llvm-link` (all 52 library
   files + one app each).
3. For each module and each analysis: `wpa -<analysis> -print-fp -stat=false libjasper+<app>.bc`
   (`-ander`, `-fspta`; all other SVF options at their defaults).
4. Parse the "Function Pointer Targets" section and union targets across the four modules
   by (file, line, col).

## Files

- `ander.json` - Andersen (`wpa -ander`, SVF's wave-diff, field-sensitive inclusion analysis). The required baseline.
- `fspta.json` - sparse flow-sensitive analysis (`wpa -fspta`).
- `<analysis>.per_module.json` - same entries before the union, keyed by app.
- `run_info.json` - exact command lines and timings.
- `work/` - bitcode and raw `wpa` stdout per module (12 MB, regenerable).

Entry format: `{"file", "line", "col", "caller", "targets": [...]}`; `file` is relative to the
tree root, line/col come from the call instruction's debug location.

## Results

28 indirect call instructions (same count from grepping the IR for calls through an SSA value),
all in libjasper; the apps contain none. For ander the four modules give identical results, so the
union changes nothing; for fspta the per-module target sets differ slightly and are unioned.

| analysis | sites | 0 targets | 1 target | >1 targets | wpa time (4 modules) |
|---|---|---|---|---|---|
| ander | 28 | 4 | 1 | 23 | 19.4 s (about 4.8 s each) |
| fspta | 28 | 5 | 1 | 22 | 39.3 s (about 10 s each) |

Bitcode build 4.5 s; whole script 63 s wall, single-threaded.

Sanity checks:

- `jas_image.c:372:16` `(*fmtinfo->ops.decode)(in, optstr)` - ander and fspta both return exactly
  the eight expected targets: bmp_decode, jp2_decode, jpc_decode, jpg_decode, mif_decode,
  pgx_decode, pnm_decode, ras_decode.
- `jas_stream.c:778:22` `(*stream->ops_->read_)(...)` - ander returns 43 targets. The three real
  ones (mem_read, file_read, sfile_read) are included, together with the other mem/file/sfile
  read/write/seek functions and 34 unrelated three-argument functions (`jpc_*_getparms`,
  `jpc_*_putparms`, `jas_icc*_input`). fspta returns 40: the same set minus mem_read, mem_seek
  and mem_write, i.e. it loses the real target mem_read.

## Caveats

- **Very imprecise on the ops tables.** 22 of the 28 sites get 30, 43 or 51 targets under
  ander. The three sizes line up with 1-, 3- and 2-argument call sites, i.e. the function
  pointers of the stream, ICC, JP2-box and JPC-marker ops tables end up in one pool and are
  only separated by SVF's argument-count check. Probable cause (not verified): all these
  objects are allocated through the `jas_malloc` wrapper, which a context-insensitive
  analysis models as a single heap object.
- **False negatives exist; the result is not a sound over-approximation.**
  - `jpc_dec.c:390` `(*mstabent->action)(dec, ms)` gets no targets, although `jpc_dec_mstab`
    registers the `jpc_dec_process_*` functions and the function is reachable. In the IR
    the table's initializer has type `{ i64, i32, [4 x i8], ptr }` (explicit padding, pointer
    at field 3) while the code accesses `%struct.jpc_dec_mstabent_t = { i64, i32, ptr }`
    (field 2); the field indices do not match up.
  - `jpc_tsfb.c:170` (`qmfb->synthesize`) gets no targets, while the sibling call at line 134
    (`qmfb->analyze`) gets all four of jpc_{ft,ns}_{analyze,synthesize}. Cause not investigated.
  - `jas_stream.c:626` (`jas_stream_isseekable`) gets no targets; that function has no caller
    in any module, so its parameter points to nothing. `jas_icc.c:889` also gets none
    (cause not investigated).
  - fspta additionally empties `jas_icc.c:905` and drops the `mem_*` stream ops everywhere
    (see sanity check). Treat fspta as a second data point, not as a refinement of ander.
- **Build configuration.** The tree is configured without libjpeg, so `jpg_dummy.c` is used
  and `jpg_dec.c`/`jpg_enc.c` are excluded, as in the tree's own Makefile; `jpg_decode` and
  `jpg_encode` are the dummy stubs. `jiv.c` (OpenGL) is not analysed. Three `-Wno-error=...`
  flags were needed beyond the requested flags because clang 21 rejects this code's implicit
  function declarations and mismatched function-pointer initializers; they do not change
  code generation.
- **Other SVF modes tried on libjasper+jasper, not shipped.** `wpa -type` resolves no target at
  any of the 28 sites (it is CHA-based, for C++ virtual calls), so SVF offers no usable
  type-based baseline for C here. `wpa -steens` resolves only about 10 of 28 sites, with at most 3 targets
  each and none for `jas_image.c:372`, so it under-reports relative to Andersen. `wpa -vfspta`
  had the same site and zero-target counts as `-fspta`. `-ander` with `-model-consts=true`
  or `-ff-eq-base=true`, and `-nander`, gave the same per-site counts as plain `-ander`.
- Deduplication key is (file, line, col); no two of the 28 call instructions share a location.
