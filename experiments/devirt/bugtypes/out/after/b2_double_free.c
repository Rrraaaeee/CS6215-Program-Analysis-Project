/* Double free: one implementation of `release` frees its argument, the caller frees it again. */
#include "common.h"
struct ops { void (*release)(struct buf *); };
struct codec { const struct ops *ops; };
static void own_release(struct buf *b) { free(b); }
static void borrow_release(struct buf *b) { b->n = 0; }
static const struct ops own_ops = { own_release };
static const struct ops borrow_ops = { borrow_release };
void codec_init(struct codec *c, int owns) { c->ops = owns ? &own_ops : &borrow_ops; }
void b2_use(struct codec *c) {
  struct buf *b = malloc(sizeof *b);
  if (!b) return;
  b->n = 1;
  (/*DEVIRT*/ (c->ops->release) == borrow_release ? borrow_release(b) : (c->ops->release) == own_release ? own_release(b) : (*c->ops->release)(b));
  free(b);
}
