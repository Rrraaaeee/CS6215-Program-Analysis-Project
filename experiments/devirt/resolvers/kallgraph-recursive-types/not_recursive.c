#include <stdlib.h>
struct ops;
typedef struct { struct ops *ops; int type; } box_t;
typedef struct ops { void (*destroy)(void *b); int (*getdata)(void *b, int x); } ops_t;
typedef struct info { int type; char *name; int flags; ops_t ops; } info_t;
static int a_get(void *p, int x) { box_t *b = p; return x + b->type; }
static int b_get(void *p, int x) { box_t *b = p; return x - b->type; }
static void b_destroy(void *p) { box_t *b = p; b->type = 0; }
info_t infos[] = { {1, "A", 0, {0, a_get}}, {2, "B", 0, {b_destroy, b_get}}, {0, 0, 0, {0, 0}} };
info_t *lookup(int type) { info_t *i; for (i = infos; i->name; ++i) if (i->type == type) return i; return 0; }
int use(int type, int x) {
  box_t *b = malloc(sizeof *b); info_t *i = lookup(type);
  b->type = type; b->ops = &i->ops;
  int r = 0;
  if (b->ops->getdata) r = (*b->ops->getdata)(b, x);
  if (b->ops->destroy) (*b->ops->destroy)(b);
  free(b); return r;
}
