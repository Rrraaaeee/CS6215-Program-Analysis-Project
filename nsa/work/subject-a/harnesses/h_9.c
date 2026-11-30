/* Candidate 9: bridges mif_decode (fmtinfo->ops.decode in jas_image_decode) to jas_image_chclrspc as called
 * by jasper.c:251-259 (main cannot be called); jas_image_decode's profile step and jasper.c's outprof check
 * are kept, the optional component-dropping block (jasper.c:242-249) is omitted. */
#include "jasper/jasper.h"

void harness_9(jas_stream_t *in, char *inopts)
{
	jas_image_t *image;
	jas_image_t *newimage;
	jas_cmprof_t *outprof;
	if (!(image = mif_decode(in, inopts)))
		return;
	/* jas_image_decode (jas_image.c:376-381), copied: profile is created only for known, non-generic colour spaces. */
	if (!jas_clrspc_isunknown(image->clrspc_) &&
	  !jas_clrspc_isgeneric(image->clrspc_) && !image->cmprof_) {
		if (!(image->cmprof_ =
		  jas_cmprof_createfromclrspc(jas_image_clrspc(image))))
			return;
	}
	if (!(outprof = jas_cmprof_createfromclrspc(JAS_CLRSPC_SRGB)))
		return;
	newimage = jas_image_chclrspc(image, outprof, JAS_CMXFORM_INTENT_PER);
}
