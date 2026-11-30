/* Candidate 3: bridges jas_seq2d_create (tcomp->data, jpc_dec_tileinit jpc_dec.c:699-708) to
 * jpc_tsfb_synthesize (jpc_dec_tiledecode jpc_dec.c:1065), skipping the tile/packet decoding in between;
 * the two NULL checks made by jpc_dec_tileinit are kept. */
#include "jasper/jasper.h"
#include "jpc_tsfb.h"

int harness_3(int xstart, int ystart, int xend, int yend, int qmfbid, int numrlvls)
{
	jas_seq2d_t *data;
	jpc_tsfb_t *tsfb;
	if (!(data = jas_seq2d_create(xstart, ystart, xend, yend)))
		return -1;
	if (!(tsfb = jpc_cod_gettsfb(qmfbid, numrlvls - 1)))
		return -1;
	return jpc_tsfb_synthesize(tsfb, data);
}
