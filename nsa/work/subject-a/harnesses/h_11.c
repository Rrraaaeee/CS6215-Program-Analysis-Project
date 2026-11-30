/* Candidate 11: no bridging needed; the unchecked jas_alloc2 (jp2_dec.c:360) and the lutents[i] store (jp2_dec.c:362)
 * are both inside jp2_decode, so the harness just calls it (replacing fmtinfo->ops.decode in jas_image_decode). */
#include "jasper/jasper.h"

jas_image_t *harness_11(jas_stream_t *in, char *optstr)
{
	return jp2_decode(in, optstr);
}
