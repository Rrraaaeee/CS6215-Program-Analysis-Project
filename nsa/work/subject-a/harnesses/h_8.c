/* Candidate 8: bridges jpc_dec_tilefini (sets tile->tcomps = 0, called at jpc_dec.c:623 for a completed
 * tile) to jpc_dec_dump (called at jpc_dec.c:586-587 by a later jpc_dec_process_sod), skipping the
 * marker-table dispatch and the rest of process_sot/process_sod; the debug-level guard and the tile-number
 * check/selection of jpc_dec_process_sot (jpc_dec.c:492-497) are kept. jpc_dec.c included: static functions. */
#include "jpc_dec.c"

void harness_8(jpc_dec_t *dec, int tileno, FILE *out)
{
	jpc_dec_tile_t *tile;
	if (tileno >= dec->numtiles)
		return;
	tile = &dec->tiles[tileno];
	jpc_dec_tilefini(dec, tile);
	if (jas_getdbglevel() >= 10) {
		jpc_dec_dump(dec, out);
	}
}
