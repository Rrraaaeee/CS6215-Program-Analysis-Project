/* Control for recursive.c: the same nesting (leaf below one container) WITHOUT recursion.
   The container calls a separate leaf parser instead of the generic parser. All calls direct. */
#include <stdlib.h>
#include <string.h>
struct box { int type; int count; int *offsets; struct box *child; };
enum { CONT = 1, SAIO = 2 };
static void saio_read(struct box *b, int count) { b->count = count; if (count) { b->offsets = malloc(count * sizeof(int)); if (!b->offsets) exit(1); } }
static struct box *parse_leaf(int count) {
  struct box *b = malloc(sizeof *b); if (!b) exit(1); memset(b, 0, sizeof *b);
  b->type = SAIO; saio_read(b, count); return b;
}
static void cont_read(struct box *b, int count) { b->child = parse_leaf(count); }
static struct box *parse_root(int count) {
  struct box *b = malloc(sizeof *b); if (!b) exit(1); memset(b, 0, sizeof *b);
  b->type = CONT; cont_read(b, count); return b;
}
/* N2: leaf below one container, no recursion */
int n2_nested(int count) { struct box *b = parse_root(count); if (!b->child) return -1; return b->child->offsets[0]; }
