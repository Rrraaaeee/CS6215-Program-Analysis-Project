# Coverage report (CWE-guided blind audit, NULL-pointer dereference)

Method: source reading and text search only. Nothing was built or run from the subject tree,
no analyzer, no web, no git, no sub-agents. Files read: the brief, the guide, and files under `src/`.
(`ChangeLog`, `NEWS`, `doc/`, `data/` were not opened.)

## Files

### Examined in depth (read fully or nearly fully)
- `src/libjasper/jpc/jpc_dec.c` (all code from line 150 on)
- `src/libjasper/jpc/jpc_cs.c`
- `src/libjasper/jpc/jpc_t2dec.c`
- `src/libjasper/jpc/jpc_t2cod.c`
- `src/libjasper/jpc/jpc_t1dec.c` (driver `jpc_dec_decodecblks` / `jpc_dec_decodecblk`; pass routines not read)
- `src/libjasper/jpc/jpc_tsfb.c`
- `src/libjasper/jp2/jp2_dec.c`, `jp2_cod.c`, `jp2_enc.c`
- `src/libjasper/base/jas_image.c`, `jas_seq.c`, `jas_stream.c`, `jas_cm.c`, `jas_malloc.c`, `jas_tvp.c`,
  `jas_getopt.c`, `jas_string.c`, `jas_debug.c`
- `src/libjasper/base/jas_icc.c` (profile load/save, attribute table, curve/text/LUT input; a few
  output/dump helpers skimmed)
- `src/libjasper/mif/mif_cod.c`
- `src/libjasper/bmp/bmp_dec.c`, `bmp_cod.c`
- `src/libjasper/jpg/jpg_dec.c`
- `src/appl/jasper.c`, `imginfo.c`, `imgcmp.c`, `jiv.c`, `dummy2.c`, `tmrdemo.c`
- `src/libjasper/jpc/jpc_enc.c`: `jpc_encode`, `cp_create`, constructor/destructor chain
  (tile/tcmpt/rlvl/band/prc/cblk), `jpc_enc_dump`

### Skimmed (entry points, allocation sites and guarded loops checked by targeted reads/grep)
- `src/libjasper/jpc/jpc_enc.c` main header/body, rate allocation (lines 887-1915)
- `src/libjasper/jpc/jpc_t1enc.c`, `jpc_t2enc.c`, `jpc_t1cod.c`, `jpc_mqdec.c`, `jpc_mqenc.c`, `jpc_bs.c`,
  `jpc_tagtree.c`, `jpc_util.c`, `jpc_qmfb.c` (allocation sites only), `jpc_mct.c`, `jpc_math.c`
- `src/libjasper/pnm/pnm_dec.c`, `pnm_enc.c`; `ras/ras_dec.c`, `ras_enc.c`; `pgx/pgx_dec.c`, `pgx_enc.c`;
  `bmp/bmp_enc.c`; `jpg/jpg_enc.c`
- `src/libjasper/base/jas_init.c`
- headers: `jas_image.h`, `jpc_cs.h`, `jpc_t1cod.h`, `jp2_cod.h`, `jas_cm.h` (macros needed for the above)

### Not reached / only grepped
- `src/libjasper/jpc/jpc_mqcod.c`, `jpc_qmfb.c` filter bodies, T1 coding-pass bodies in `jpc_t1dec.c`/`jpc_t1enc.c`
- `src/libjasper/base/jas_iccdata.c`, `jas_tmr.c`, `jas_version.c`
- `src/libjasper/jpg/jpg_val.c`, `jpg_dummy.c`; `pnm_cod.c`, `pgx_cod.c`, `ras_cod.c`
- remaining headers; `src/appl/dummy.c`, `src/libjasper/dummy.c` (empty/trivial)

## Checklist items

| # | Item | Applied | Result |
|---|------|---------|--------|
| 1 | NULL-returning calls checked? (A1) | grep over all alloc/open/lookup assignments in `libjasper` and `appl`, then each unguarded site read | Findings 12, 14, 15, 16, 17, 18, 20, 21, 34. libc `strchr/strrchr/strtok` uses are all checked. |
| 2 | Right variable / right convention? (A2) | checked at each allocation and stream call read | Nothing: checks use `!ptr`; `jas_stream_*` status conventions respected where checked. |
| 3 | Malformed NULL test / NULL branch uses pointer? (A3) | read in all in-depth files | Nothing found. |
| 4 | Dereference before check / outside guard? (A4) | read in all in-depth files | Finding 16 (`jas_image_copy`: use, then `if (newimage)` at the error label). `jp2_decode` computes `&dec->cdef->data.cdef` with `cdef` possibly NULL (line 354) but only uses it in `#if 0` code, not reported. |
| 5 | NULL branch leaves the path? (B1) | read | Finding 26 (`assert(0)` as the whole failure branch). |
| 6 | Callee returns success with NULL out-pointer/field? (B2) | constructors and `*_copy` functions in `jas_cm.c`, `jas_icc.c`, `jas_image.c`, decoders | Finding 7 (profile creation failure tolerated), finding 36; `jas_matrix_create` success with NULL `data_` (findings 8, 9); `mif_decode` success with zero components (2, 3, 4). |
| 7 | Discarded/overwritten status returns? (B3) | grep of calls with ignored result in decoders and tools | Findings 13, 25, 35. `jpc_dec_cp_prepare`, `mif_process_cmpt`, `jas_image_addfmt` statuses are ignored without a NULL consequence. |
| 8 | Unchecked parameter with NULL-passing caller? (B4) | callers of `jas_iccprof_createfromcmprof`, `jas_image_chclrspc`, `jas_cmxform_create`, image accessor macros | Findings 4, 5, 6. |
| 9 | Fields NULLed after free and later users? (B5) | `= 0` assignments in `jpc_dec.c` (tile fini, `curtile`, `ppmstab`, `pptstab`), `jp2_dec.c`, `jas_stream.c` | Nothing: a finished tile cannot be re-entered (SOT part-number checks); second `jpc_dec_tilefini` call is guarded. Double-destroy in the encoder constructors is double-free, not NULL (not reported). |
| 10 | Shared pointer check/use race? (B6) | n/a in practice: single-threaded library, no signal handlers; globals are format table and debug level | Nothing. |
| 11 | Use before init / after failed init? (B7) | static/global pointers: `jas_image_fmtinfos`, `streamin` (jiv), `cmdname` | Finding 34 (`streamin`). `jas_init` failure aborts in all tools. |
| 12 | Struct construction paths that leave pointer fields NULL (C1) | `jas_image_t`/`jas_image_cmpt_t`, `jas_matrix_t`, `jpc_dec_tile_t`/`tcomp`/`rlvl`/`band`/`prc`/`cblk`, `jp2_box_t` payloads, `jas_cmprof_t`, `jas_iccprof_t`, `mif_hdr_t`, encoder tile tree | Findings 5, 6, 10, 11, 37 (and 8/9 for `data_`). Decoder readers of `rlvl->bands`, `band->data`, `prc->cblks` are guarded except the dump routine. `jp2_box_get` uses un-zeroed `malloc` and destroys boxes on error with garbage payload pointers (not a NULL issue, not reported). |
| 13 | Pointer local reaching deref unassigned (C2) | switch/if chains in `jpc_cs.c`, `jpc_t2cod.c`, `jp2_dec.c`, `jas_cm.c`, tsfb | Nothing: `jpc_qcx_getcompparms` switch has no default but leaves count 0 and pointer unused; `tsfb->qmfb == 0` is consistently guarded by `numlvls > 0`. |
| 14 | Search loops / zero-iteration loops (C3) | lookup helpers (`jpc_mstab_lookup`, `jp2_boxinfolookup`, `jas_taginfos_lookup`, `jas_image_lookupfmt*`, `jas_iccattrvalinfo_lookup`, `jas_optlookup`), PI iteration | Nothing: all return a sentinel entry or are checked (`jas_taginfo_nonull`). |
| 15 | Empty container / NULL slot (C4) | component table `cmpts_[]`, `chantocmptlut`, stream list, pchg list, ppx table, seg list | Findings 1, 2, 3, 4. |
| 16 | Size/count 0, wrapped or huge; count/pointer agreement (C5, C6) | every allocation in decoders and `jas_seq.c`/`jas_image.c` | Findings 8, 9, 10, 12, 22, 35, 37. Zero-count allocations in `jp2_cod.c`/`jpc_cs.c` either fail cleanly or lead to out-of-bounds (not NULL) reads. |
| 17 | Optional/missing input elements (C7) | JP2 boxes (IHDR/COLR/CMAP/PCLR/CDEF/BPCC), JPC marker segments and tile state machine, MIF header, ICC tags | Findings 2, 3, 5, 7. JP2 required boxes and `dec->curtile` are checked. |
| 18 | Function-pointer slots (C8) | `jpc_mstab` ops, `jpc_dec_mstab` actions, `jp2_boxinfos` ops, `jas_iccattrvalinfos` ops, stream ops, image format ops, pxform ops | Nothing: optional slots are tested before the call; `getparms` is only called for marker types that have it. |
| 19 | Assertion as only guard (C9) | grep of `assert` with pointer arguments across the tree | Findings 6, 7, 19, 22-33. |
| 20 | Cleanup over half-built objects (C10) | `jpc_dec_destroy`, `jpc_dec_tilefini`, `jp2_dec_destroy`, `jp2_box_destroy`, encoder destroy chain, stream/ICC/cm destructors | Finding 10. Other destructors test members before use. |
| 21 | Union/tag confusion, arithmetic on NULL base, stale non-NULL fact (C11-C13) | `jpc_msparms_t`/`jp2_box_t` unions (accessed after type dispatch), pointer arithmetic on call results, realloc patterns | Findings 8/9 (row pointers derived from NULL base), 35 (realloc overwrite). No union-tag confusion found. |

## Items that could not be fully applied
- Item 10 (B6) is not meaningfully applicable (no threads/signals).
- Items 12, 16 and 20 were not applied to the wavelet filter bodies (`jpc_qmfb.c`), the T1 coding-pass
  bodies, or the encoder rate-allocation code beyond allocation-site and loop-guard greps.
- Nothing was executed, so findings that depend on allocator behaviour (`malloc(0)`), signed-overflow
  wrap-around, uninitialised heap contents, or `NDEBUG` are marked with reduced confidence.
