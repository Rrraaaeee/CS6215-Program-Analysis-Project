/* Uninitialised value: one implementation of `open` leaves the error code unset, the caller reads it. */
#include "common.h"
struct file;
struct ops { struct buf *(*open)(struct file *, int *err); };
struct file { const struct ops *ops; struct buf *b; };
static struct buf *disk_open(struct file *f, int *err) { *err = f->b ? 0 : 1; return f->b; }
static struct buf *blob_open(struct file *f, int *err) { return f->b; }
static const struct ops disk_ops = { disk_open };
static const struct ops blob_ops = { blob_open };
void file_init(struct file *f, int blob) { f->ops = blob ? &blob_ops : &disk_ops; }
int b4_use(struct file *f) {
  int err;
  struct buf *b = (/*DEVIRT*/ (f->ops->open) == blob_open ? blob_open(f, &err) : (f->ops->open) == disk_open ? disk_open(f, &err) : (*f->ops->open)(f, &err));
  if (err) return -1;
  return b ? 1 : 0;
}
