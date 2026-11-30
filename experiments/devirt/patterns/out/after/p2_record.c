/* Pattern 2: operation record attached to an object (polymorphism in C). */
#include "common.h"
struct stream;
struct ops { struct img *(*read)(struct stream *, int); void (*close)(struct stream *); };
struct stream { const struct ops *ops; int pos; };
static struct img *file_read(struct stream *s, int x) { if (s->pos > x) return NULL; return mk(x); }
static void file_close(struct stream *s) { s->pos = 0; }
static struct img *mem_read(struct stream *s, int x) { return mk(x + s->pos); }
static void mem_close(struct stream *s) { s->pos = 0; }
static const struct ops file_ops = { file_read, file_close };
static const struct ops mem_ops = { mem_read, mem_close };
void stream_init(struct stream *s, int in_memory) { s->ops = in_memory ? &mem_ops : &file_ops; s->pos = 0; }
int p2_use(struct stream *s, int x) {
  struct img *i = (/*DEVIRT*/ (s->ops->read) == file_read ? file_read(s, x) : (s->ops->read) == mem_read ? mem_read(s, x) : (*s->ops->read)(s, x));
  int n = i->n;
  free(i);
  return n;
}
