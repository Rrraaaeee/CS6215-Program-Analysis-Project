/* Does Pulse connect a null left in a box field by a reader to a later dereference,
   when the calls are DIRECT? Reduction of the GPAC box-registry CVEs (e.g. CVE-2021-31260:
   saio_box_read leaves saio->offsets NULL for entry_count 0; MergeTrack later reads
   saio->offsets[0] after fetching the box from the track's child list).
   Variants differ only in how the sink obtains the box. All calls are direct. */
#include <stdlib.h>
#include <string.h>
struct list { void *items[8]; int n; };
static void list_add(struct list *l, void *p) { if (l->n < 8) l->items[l->n++] = p; }
static void *list_get(struct list *l, int i) { if (i < 0 || i >= l->n) return NULL; return l->items[i]; }
struct box { int type; int entry_count; int *offsets; };
enum { SAIO = 1 };
/* reader: leaves offsets NULL when entry_count == 0 (the source) */
static int saio_read(struct box *b, int count) {
  b->entry_count = count;
  if (count) { b->offsets = calloc(count, sizeof(int)); if (!b->offsets) exit(1); }
  return 0;
}
static struct box *box_parse(int type, int count) {
  struct box *b = malloc(sizeof *b); if (!b) exit(1); memset(b, 0, sizeof *b);
  b->type = type; if (type == SAIO) saio_read(b, count);
  return b;
}
/* V1: sink right after the parse, same caller (adjacent) */
int v1_adjacent(int count) { struct box *b = box_parse(SAIO, count); return b->offsets[0]; }
/* V2: box stored in a child list and fetched back in the same caller */
int v2_list_same_caller(int count) {
  struct list kids = {0}; list_add(&kids, box_parse(SAIO, count));
  struct box *b = list_get(&kids, 0); if (!b) return -1; return b->offsets[0];
}
/* V3: parse and sink in separate functions that share the list through an object */
struct track { struct list kids; };
void v3_parse(struct track *t, int count) { list_add(&t->kids, box_parse(SAIO, count)); }
static int v3_merge(struct track *t) {
  for (int i = 0; i < t->kids.n; i++) { struct box *b = list_get(&t->kids, i);
    if (b && b->type == SAIO) return b->offsets[0]; }
  return -1;
}
int v3_open_then_merge(int count) { struct track t = {0}; v3_parse(&t, count); return v3_merge(&t); }
/* V4: the sink is a separate API entry point; no analysed caller links parse and merge */
int v4_merge_api(struct track *t) { return v3_merge(t); }
