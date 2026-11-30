#include <jasper/jasper.h>
jas_image_t *mif_decode(jas_stream_t *in, char *optstr);
int harness_zero_cmpt(jas_stream_t *in) {
  jas_image_t *image = mif_decode(in, 0);
  if (!image) return 0;
  return jas_image_cmptwidth(image, 0);
}
