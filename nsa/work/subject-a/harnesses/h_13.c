/* Candidate 13: no bridging needed; the unchecked jas_stream_memopen (jp2_cod.c:483) and its use
 * (jp2_cod.c:485-489) are both inside jp2_box_put, which is called directly. */
#include "jasper/jasper.h"
#include "jp2_cod.h"

int harness_13(jp2_box_t *box, jas_stream_t *out)
{
	return jp2_box_put(box, out);
}
