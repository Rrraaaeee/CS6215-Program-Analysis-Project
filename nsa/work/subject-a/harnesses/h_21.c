/* Candidate 21: bridges jpc_enc_tile_create (-> tcmpt_create -> rlvl_create, all direct calls) to
 * jpc_enc_dump exactly as jpc_enc_encodemainbody does (jpc_enc.c:1143-1151), skipping the rest of
 * jpc_encode; the NULL check on the tile and the debug-level guard are kept. */
#include <stdlib.h>
#include "jasper/jasper.h"
#include "jpc_enc.h"

/* Declared only inside jpc_enc.c (lines 122, 142); both have external linkage. */
jpc_enc_tile_t *jpc_enc_tile_create(jpc_enc_cp_t *cp, jas_image_t *image, int tileno);
void jpc_enc_dump(jpc_enc_t *enc);

void harness_21(jpc_enc_t *enc, int tileno)
{
	if (!(enc->curtile = jpc_enc_tile_create(enc->cp, enc->image, tileno))) {
		abort();
	}
	if (jas_getdbglevel() >= 10) {
		jpc_enc_dump(enc);
	}
}
