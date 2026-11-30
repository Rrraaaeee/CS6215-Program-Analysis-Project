/* Candidate 15: no bridging needed; the unchecked jas_malloc (mif_cod.c:741) and the cmpt->tlx store
 * (mif_cod.c:743) are both inside mif_makehdrfromimage. mif_cod.c included: the function is static. */
/* mif_cod.c uses jas_eprintf without including its header. */
#include "jasper/jas_debug.h"
#include "mif_cod.c"

mif_hdr_t *harness_15(jas_image_t *image)
{
	return mif_makehdrfromimage(image);
}
