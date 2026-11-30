/* Pattern 1: dispatch table indexed by a tag from the input. */
#include "common.h"
struct fmt { int id; struct img *(*decode)(int); };
static struct img *jpg_decode(int x) { if (x > 3) return NULL; return mk(x); }
static struct img *bmp_decode(int x) { return mk(x); }
static const struct fmt formats[] = { { 0, jpg_decode }, { 1, bmp_decode } };
int p1_use(int tag, int x) {
  const struct fmt *f = &formats[tag & 1];
  struct img *i = (/*DEVIRT*/ (f->decode) == bmp_decode ? bmp_decode(x) : (f->decode) == jpg_decode ? jpg_decode(x) : (f->decode) == mk ? mk(x) : (*f->decode)(x));
  int n = i->n;
  free(i);
  return n;
}
