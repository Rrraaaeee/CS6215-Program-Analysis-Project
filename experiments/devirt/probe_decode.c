/* Probe: does Pulse carry the zero-component state through the devirtualised
   jas_image_decode? Same sink statements as imginfo.c:185-190, short prefix. */
#include "jasper/jasper.h"
void probe_decode(jas_stream_t *instream, int fmt, char *optstr)
{
	jas_image_t *image;
	int numcmpts, width;
	if (!(image = jas_image_decode(instream, fmt, optstr)))
		return;
	jas_stream_close(instream);
	numcmpts = jas_image_numcmpts(image);
	width = jas_image_cmptwidth(image, 0);
}
