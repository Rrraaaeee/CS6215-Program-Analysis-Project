/* Recursive-descent parse (as in GPAC's box parser), all calls DIRECT. A container box
   parses its children by calling back into the generic parser; a leaf leaves a field NULL.
   Does Pulse connect the leaf's null to a dereference after the root parse? */
#include <stdlib.h>
#include <string.h>
struct box { int type; int count; int *offsets; struct box *child; };
enum { CONT = 1, SAIO = 2 };
static struct box *parse(int depth, const int *types, int n);
static void saio_read(struct box *b, int count) { b->count = count; if (count) { b->offsets = malloc(count * sizeof(int)); if (!b->offsets) exit(1); } }
static void cont_read(struct box *b, int depth, const int *types, int n) { b->child = parse(depth + 1, types, n); }
static struct box *parse(int depth, const int *types, int n) {
  if (depth >= n) return NULL;
  struct box *b = malloc(sizeof *b); if (!b) exit(1); memset(b, 0, sizeof *b);
  b->type = types[depth];
  if (b->type == SAIO) saio_read(b, types[n]);       /* leaf */
  else if (b->type == CONT) cont_read(b, depth, types, n);  /* recursion */
  return b;
}
/* R1: one level, no recursion needed */
int r1_leaf(int count) { int t[2] = { SAIO, count }; struct box *b = parse(0, t, 1); return b->offsets[0]; }
/* R2: leaf below one container (recursion depth 2) */
int r2_nested(int count) { int t[3] = { CONT, SAIO, count }; struct box *b = parse(0, t, 2);
  if (!b->child) return -1; return b->child->offsets[0]; }
