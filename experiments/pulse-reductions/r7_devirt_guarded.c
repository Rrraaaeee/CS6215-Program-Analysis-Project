/* r7: r5 after guarded devirtualisation of the indirect call (semantics
   preserved: the original indirect call stays as the fallback). r4 with the decoder reached through a function-pointer table, as in
   jas_image_decode -> fmtinfo->ops.decode. */
#include <stdlib.h>
struct cmpt { int width; };
struct image { int numcmpts; struct cmpt **cmpts; };
int read_int(void);
static struct image *decode_a(void) {
  struct image *im = malloc(sizeof *im);
  if (!im) return 0;
  im->numcmpts = 0; im->cmpts = 0;   /* zero components when the header has none */
  return im;
}
struct fmt { struct image *(*decode)(void); };
static struct fmt fmts[4];
void init(void) { fmts[0].decode = decode_a; }
struct image *image_decode(int fmtid) {
  struct fmt *f = &fmts[fmtid];
  if (!f->decode) return 0;
  if (f->decode == decode_a) return decode_a();   /* promoted target */
  return (*f->decode)();                           /* original call */
}
int info_main(void) {
  struct image *im;
  init();
  im = image_decode(read_int());
  if (!im) return 1;
  return im->cmpts[0]->width;
}
