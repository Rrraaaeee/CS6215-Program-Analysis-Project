/* Buffer overrun: one implementation of `index` returns an index past the end of a fixed array. */
#include "common.h"
struct ops { int (*index)(int); };
struct table { const struct ops *ops; };
static int wide_index(int x) { return 10; }
static int safe_index(int x) { return 2; }
static const struct ops wide_ops = { wide_index };
static const struct ops safe_ops = { safe_index };
void table_init(struct table *t, int wide) { t->ops = wide ? &wide_ops : &safe_ops; }
int b5_use(struct table *t) {
  int a[4] = {0, 1, 2, 3};
  int i = (/*DEVIRT-ASSUME*/ (t->ops->index) == wide_index ? wide_index(0) : (abort(), (*t->ops->index)(0)));
  return a[i];
}
