/* Candidate 6: source and dereference are both inside mif_decode, so the harness only calls it; the nested
 * jas_image_decode -> fmtinfo->ops.decode (-> mif_decode) indirect call inside mif_decode is NOT bridged,
 * because it cannot be replaced without altering mif_decode itself. */
#include "jasper/jasper.h"

jas_image_t *harness_6(jas_stream_t *in, char *optstr)
{
	return mif_decode(in, optstr);
}
