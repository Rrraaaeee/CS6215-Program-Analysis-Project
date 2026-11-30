# Coverage, subject-a

All paths are under `/home/qingxuan/proj_cs6215/blind/subject-a/src/src/`.

## Read in depth
- `libjasper/jpc/jpc_dec.c` (whole file from the marker table down)
- `libjasper/jpc/jpc_t2dec.c`, `jpc_t2cod.c`, `jpc_cs.c`
- `libjasper/jp2/jp2_dec.c`, `jp2_cod.c`, `jp2_enc.c` (to line ~385)
- `libjasper/base/jas_image.c`, `jas_stream.c`, `jas_icc.c`, `jas_cm.c`, `jas_seq.c`, `jas_malloc.c`, `jas_tvp.c`
- `libjasper/mif/mif_cod.c`
- `libjasper/bmp/bmp_dec.c`, `bmp_cod.c`
- `libjasper/pgx/pgx_dec.c`, `libjasper/ras/ras_dec.c`, `libjasper/jpg/jpg_dec.c`
- `libjasper/pnm/pnm_dec.c` (decode, header and data routines)
- `appl/jasper.c` (main), `appl/imginfo.c`

## Skimmed (partial reads or targeted search only)
- `libjasper/jpc/jpc_t1dec.c` (code-block driver only; the pass routines were not read)
- `libjasper/jpc/jpc_tagtree.c`, `jpc_bs.c`, `jpc_mqdec.c`, `jpc_tsfb.c`, `jpc_t1cod.c` (constructors and helpers)
- `libjasper/jpc/jpc_qmfb.c` (allocation sites only)
- `libjasper/jpc/jpc_enc.c`, `jpc_t1enc.c`, `jpc_t2enc.c`, `jpc_util.c`, `ras/ras_enc.c`, `jpg/jpg_enc.c` (only the unchecked-allocation sites surfaced by a text search)
- `libjasper/include/jasper/jas_image.h`, `jas_cm.h`, `jpc/jpc_cs.h` (macros needed for tracing)

## Not examined
- `libjasper/base/jas_init.c`, `jas_debug.c`, `jas_getopt.c`, `jas_string.c`, `jas_tmr.c`, `jas_iccdata.c`, `jas_version.c`
- `libjasper/jpc/jpc_mqenc.c`, `jpc_mqcod.c`, `jpc_mct.c`, `jpc_math.c`
- `libjasper/bmp/bmp_enc.c`, `pnm/pnm_enc.c`, `pnm/pnm_cod.c`, `pgx/pgx_enc.c`, `pgx/pgx_cod.c`, `ras/ras_cod.c`, `jpg/jpg_val.c`, `jpg/jpg_dummy.c`
- `appl/imgcmp.c`, `appl/jiv.c`
- Most of the JPEG-2000 encoder logic beyond the allocation sites

## Notes
- The audit was interrupted before the encoders and the remaining base files were read, so the encoder side is under-covered.
- Assert-only allocation checks are grouped in the notes of finding 19 rather than listed one by one.
