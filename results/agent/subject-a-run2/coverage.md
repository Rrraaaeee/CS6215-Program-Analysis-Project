# Coverage - subject-a run 2

All paths are relative to `src/` inside the subject tree. Method: file reading and text search only.

## Examined in depth (read in full or nearly in full)
- `libjasper/jp2/`: jp2_dec.c, jp2_cod.c, jp2_enc.c
- `libjasper/jpc/`: jpc_dec.c, jpc_cs.c, jpc_t2dec.c, jpc_t2cod.c, jpc_enc.c (all except a few helper stretches), jpc_t1dec.c (block driver; pass routines only partly)
- `libjasper/base/`: jas_image.c, jas_cm.c, jas_icc.c, jas_stream.c, jas_malloc.c, jas_tvp.c, jas_seq.c (most), jas_getopt.c
- `libjasper/mif/`: mif_cod.c
- `libjasper/bmp/`: bmp_dec.c, bmp_cod.c
- `libjasper/ras/`: ras_dec.c
- `libjasper/pgx/`: pgx_dec.c (header and data paths)
- `appl/`: jasper.c (main and option parsing), imginfo.c

## Skimmed (entry functions, allocation sites, guards checked by search)
- `libjasper/jpc/`: jpc_tsfb.c, jpc_tagtree.c, jpc_bs.c, jpc_mqdec.c, jpc_mqenc.c, jpc_t1enc.c, jpc_t2enc.c, jpc_t1cod.c, jpc_util.c, jpc_mct.c, jpc_qmfb.c (allocation sites only)
- `libjasper/pnm/`: pnm_dec.c (first half), pnm_enc.c (entry function)
- `libjasper/bmp/bmp_enc.c`, `libjasper/ras/ras_enc.c`, `libjasper/pgx/pgx_enc.c` (entry functions and data writers)
- `libjasper/jpg/`: jpg_dec.c, jpg_enc.c (entry functions)
- `libjasper/base/`: jas_init.c, jas_debug.c, jas_string.c
- `appl/`: imgcmp.c, jiv.c (image load and component lookup paths)
- `libjasper/include/jasper/`: jas_image.h, jas_seq.h, jas_cm.h, jas_icc.h (macros and constants)

## Not examined
- `libjasper/jpc/jpc_math.c`, `jpc_qmfb.c` filter bodies, coding-pass bodies in jpc_t1dec.c / jpc_t1enc.c
- `libjasper/base/jas_iccdata.c`, `jas_tmr.c`, `jas_version.c`
- `libjasper/pnm/pnm_cod.c`, `ras_cod.c`, `pgx_cod.c`, `jpg_val.c`, `jpg_dummy.c`
- `appl/tmrdemo.c`, the OpenGL display code in jiv.c, the metric code in imgcmp.c
- Remaining headers

## Notes
- Many allocation failures in the JPEG-2000 encoder and elsewhere are guarded only by `assert` or `abort`; these were not listed individually.
- Several places free or read uninitialised pointers on error paths (for example box destructors in jp2_cod.c after a failed read); these are not NULL dereferences and were left out.
