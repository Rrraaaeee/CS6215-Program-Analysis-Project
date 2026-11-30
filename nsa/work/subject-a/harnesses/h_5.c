/* Candidate 5: bridges mif_decode (fmtinfo->ops.decode in jas_image_decode) to the dereference in imginfo
 * main (imginfo.c:187-190); main cannot be called, so its statements are copied verbatim. */
#include "jasper/jasper.h"

void harness_5(jas_stream_t *instream, char *optstr)
{
	jas_image_t *image;
	int numcmpts, width, height, depth;
	if (!(image = mif_decode(instream, optstr)))
		return;
	/* jas_image_decode (jas_image.c:376-381), copied: profile is created only for known, non-generic colour spaces. */
	if (!jas_clrspc_isunknown(image->clrspc_) &&
	  !jas_clrspc_isgeneric(image->clrspc_) && !image->cmprof_) {
		if (!(image->cmprof_ =
		  jas_cmprof_createfromclrspc(jas_image_clrspc(image))))
			return;
	}
	/* imginfo.c:185-190, verbatim. */
	jas_stream_close(instream);

	numcmpts = jas_image_numcmpts(image);
	width = jas_image_cmptwidth(image, 0);
	height = jas_image_cmptheight(image, 0);
	depth = jas_image_cmptprec(image, 0);
}
