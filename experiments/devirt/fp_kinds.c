#include <stdlib.h>
struct img { int n; };
typedef struct img *(*dec_t)(int);
struct ops { dec_t decode; };
static struct img *dec_null(int x) { if (x > 3) return NULL; struct img *i = malloc(sizeof *i); if (!i) exit(1); i->n = x; return i; }

/* A: direct call */
int a_direct(int x) { struct img *i = dec_null(x); return i->n; }
/* B: function pointer assigned in the same function */
int b_local(int x) { dec_t f = dec_null; struct img *i = (*f)(x); return i->n; }
/* C: function pointer passed as a parameter from a caller that names it */
static int c_callee(dec_t f, int x) { struct img *i = (*f)(x); return i->n; }
int c_param(int x) { return c_callee(dec_null, x); }
/* D: constant global table */
static const struct ops table[] = { { dec_null } };
int d_table(int x) { struct img *i = (*table[0].decode)(x); return i->n; }
/* E: struct field set in the same function */
int e_field(int x) { struct ops o; o.decode = dec_null; struct img *i = (*o.decode)(x); return i->n; }
/* F: struct received from outside */
int f_unknown(struct ops *o, int x) { struct img *i = (*o->decode)(x); return i->n; }
/* G: registered at run time into a global, used elsewhere */
static struct ops reg; void g_init(void) { reg.decode = dec_null; }
int g_registered(int x) { struct img *i = (*reg.decode)(x); return i->n; }
