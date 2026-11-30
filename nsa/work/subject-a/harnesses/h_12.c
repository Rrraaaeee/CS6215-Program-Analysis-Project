/* Candidate 12: no bridging needed; the unchecked jas_alloc2 (jp2_enc.c:288) and the cdefchanent store
 * (jp2_enc.c:291) are both inside jp2_encode, so the harness just calls it (replacing fmtinfo->ops.encode). */
#include "jasper/jasper.h"

int harness_12(jas_image_t *image, jas_stream_t *out, char *optstr)
{
	return jp2_encode(image, out, optstr);
}
