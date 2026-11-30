/* Reduction of mif_decode + imginfo main: an image may have zero components and
   a NULL component table; a consumer reads component 0 without checking. */
#include <stdlib.h>
struct cmpt { int width; };
struct image { int numcmpts; struct cmpt **cmpts; };
int read_int(void);
struct image *image_create0(void) {
  struct image *im = malloc(sizeof *im);
  if (!im) return 0;
  im->numcmpts = 0; im->cmpts = 0;
  return im;
}
int add_cmpt(struct image *im) {
  struct cmpt **n = realloc(im->cmpts, (im->numcmpts + 1) * sizeof *n);
  struct cmpt *c;
  if (!n) return -1;
  im->cmpts = n;
  if (!(c = malloc(sizeof *c))) return -1;
  c->width = read_int();
  im->cmpts[im->numcmpts++] = c;
  return 0;
}
struct image *decode(void) {
  struct image *im = image_create0();
  int i, n = read_int();           /* component count from the file header */
  if (!im) return 0;
  for (i = 0; i < n; ++i)
    if (add_cmpt(im)) return 0;
  return im;
}
int info_main(void) {
  struct image *im = decode();
  if (!im) return 1;
  return im->cmpts[0]->width;       /* no check that numcmpts > 0 */
}
