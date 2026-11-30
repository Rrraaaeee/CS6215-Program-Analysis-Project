/* Pattern 3: callback registered by initialisation code, called later. */
#include "common.h"
struct handler { struct img *(*on_event)(int); };
static struct handler handlers[4];
static int nhandlers;
void reg(struct img *(*cb)(int)) { if (nhandlers < 4) handlers[nhandlers++].on_event = cb; }
static struct img *on_open(int x) { if (x == 0) return NULL; return mk(x); }
static struct img *on_close(int x) { return mk(-x); }
void init(void) { reg(on_open); reg(on_close); }
int p3_fire(int k, int x) {
  if (k < 0 || k >= nhandlers) return -1;
  struct img *i = (/*DEVIRT*/ (handlers[k].on_event) == mk ? mk(x) : (handlers[k].on_event) == on_close ? on_close(x) : (handlers[k].on_event) == on_open ? on_open(x) : (*handlers[k].on_event)(x));
  int n = i->n;
  free(i);
  return n;
}
