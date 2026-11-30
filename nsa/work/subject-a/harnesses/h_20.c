/* Candidate 20: bridges jas_cmprof_copy (called from jas_image_copy, jas_image.c:226-228, result checked
 * there) to jas_iccprof_createfromcmprof (called from jp2_encode, jp2_enc.c:228, through
 * fmtinfo->ops.encode); jp2_encode's colour-space switch is kept, with the image colour space as a parameter. */
#include "jasper/jasper.h"

void harness_20(jas_cmprof_t *prof, int clrspc)
{
	jas_cmprof_t *newprof;
	jas_iccprof_t *iccprof;
	if (!(newprof = jas_cmprof_copy(prof)))
		return;
	/* jp2_encode (jp2_enc.c:215-228): only the default branch reaches the call. */
	switch (clrspc) {
	case JAS_CLRSPC_SRGB:
	case JAS_CLRSPC_SYCBCR:
	case JAS_CLRSPC_SGRAY:
		break;
	default:
		iccprof = jas_iccprof_createfromcmprof(newprof);
		break;
	}
}
