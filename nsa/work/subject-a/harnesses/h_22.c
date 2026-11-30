/* Candidate 22: bridges jp2_decode (fmtinfo->ops.decode in jas_image_decode) to jp2_encode
 * (fmtinfo->ops.encode in jas_image_encode) with direct calls; jas_image_decode's profile step is kept. */
#include "jasper/jasper.h"

void harness_22(jas_stream_t *in, char *inopts, jas_stream_t *out, char *outopts)
{
	jas_image_t *image;
	if (!(image = jp2_decode(in, inopts)))
		return;
	/* jas_image_decode (jas_image.c:376-381), copied: profile is created only for known, non-generic colour spaces. */
	if (!jas_clrspc_isunknown(image->clrspc_) &&
	  !jas_clrspc_isgeneric(image->clrspc_) && !image->cmprof_) {
		if (!(image->cmprof_ =
		  jas_cmprof_createfromclrspc(jas_image_clrspc(image))))
			return;
	}
	jp2_encode(image, out, outopts);
}
