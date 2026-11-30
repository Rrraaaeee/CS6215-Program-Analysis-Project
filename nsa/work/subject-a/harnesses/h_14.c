/* Candidate 14: no bridging needed; the unchecked jas_image_create0 (jas_image.c:213) and the
 * jas_image_growcmpts call that dereferences it (jas_image.c:214) are both inside jas_image_copy. */
#include "jasper/jasper.h"

jas_image_t *harness_14(jas_image_t *image)
{
	return jas_image_copy(image);
}
