/* Use after free: one implementation of `close` frees the object, the caller reads it afterwards. */
#include "common.h"
struct stream;
struct ops { void (*close)(struct stream *); int (*size)(struct stream *); };
struct stream { const struct ops *ops; struct buf *b; };
static void file_close(struct stream *s) { free(s->b); }
static int file_size(struct stream *s) { return s->b->n; }
static void mem_close(struct stream *s) { s->b->n = 0; }
static int mem_size(struct stream *s) { return s->b->n + 1; }
static const struct ops file_ops = { file_close, file_size };
static const struct ops mem_ops = { mem_close, mem_size };
void stream_init(struct stream *s, int in_memory) { s->ops = in_memory ? &mem_ops : &file_ops; }
int b1_use(struct stream *s) {
  (/*DEVIRT*/ (s->ops->close) == file_close ? file_close(s) : (s->ops->close) == mem_close ? mem_close(s) : (*s->ops->close)(s));
  return s->b->n;
}
