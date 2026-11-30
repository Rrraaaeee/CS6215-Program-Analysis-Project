#include <jasper/jasper.h>
#include "jpc_tsfb.h"
int harness_tsfb(jpc_tsfb_t *tsfb, int xs, int ys, int xe, int ye) {
  jas_seq2d_t *a = jas_seq2d_create(xs, ys, xe, ye);
  if (!a) return 0;
  return jpc_tsfb_synthesize(tsfb, a);
}
