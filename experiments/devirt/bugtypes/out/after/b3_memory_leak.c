/* Memory leak: one implementation of `get` returns a fresh allocation, the caller never frees it. */
#include "common.h"
struct type;
struct ops { struct buf *(*get)(struct type *); };
struct type { const struct ops *ops; struct buf *cached; };
static struct buf *simple_get(struct type *t) { struct buf *b = malloc(sizeof *b); if (b) b->n = 1; return b; }
static struct buf *cached_get(struct type *t) { return t->cached; }
static const struct ops simple_ops = { simple_get };
static const struct ops cached_ops = { cached_get };
void type_init(struct type *t, int simple) { t->ops = simple ? &simple_ops : &cached_ops; }
int b3_use(struct type *t) {
  struct buf *b = (/*DEVIRT*/ (t->ops->get) == cached_get ? cached_get(t) : (t->ops->get) == simple_get ? simple_get(t) : (*t->ops->get)(t));
  if (!b) return -1;
  return b->n;
}
