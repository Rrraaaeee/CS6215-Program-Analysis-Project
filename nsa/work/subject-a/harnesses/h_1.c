/* Candidate 1: bridges mif_decode (reached through fmtinfo->ops.decode in jas_image_decode) to
 * jas_iccprof_createfromcmprof (reached through fmtinfo->ops.encode -> jp2_encode, jp2_enc.c:215-228);
 * the jas_image_decode profile step and the jp2_encode colour-space switch are kept as copied guards. */
#include "jasper/jasper.h"

void harness_1(jas_stream_t *in, char *optstr)
{
	jas_image_t *image;
	jas_iccprof_t *iccprof;
	if (!(image = mif_decode(in, optstr)))
		return;
	/* jas_image_decode (jas_image.c:376-381), copied: profile is created only for known, non-generic colour spaces. */
	if (!jas_clrspc_isunknown(image->clrspc_) &&
	  !jas_clrspc_isgeneric(image->clrspc_) && !image->cmprof_) {
		if (!(image->cmprof_ =
		  jas_cmprof_createfromclrspc(jas_image_clrspc(image))))
			return;
	}
	/* jp2_encode (jp2_enc.c:215-228): only the default branch reaches the call. */
	switch (jas_image_clrspc(image)) {
	case JAS_CLRSPC_SRGB:
	case JAS_CLRSPC_SYCBCR:
	case JAS_CLRSPC_SGRAY:
		break;
	default:
		iccprof = jas_iccprof_createfromcmprof(jas_image_cmprof(image));
		break;
	}
}
