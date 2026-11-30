/* Candidate 10: no bridging needed; the unchecked jas_image_depalettize failure (jp2_dec.c:365) and the jas_image_setcmpttype dereference (jp2_dec.c:397/404)
 * are both inside jp2_decode, so the harness just calls it (replacing fmtinfo->ops.decode in jas_image_decode). */
#include "jasper/jasper.h"

jas_image_t *harness_10(jas_stream_t *in, char *optstr)
{
	return jp2_decode(in, optstr);
}
