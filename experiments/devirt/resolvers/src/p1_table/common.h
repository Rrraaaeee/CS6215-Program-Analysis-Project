#include <stdlib.h>
struct img { int n; };
static struct img *mk(int x) { struct img *i = malloc(sizeof *i); if (!i) exit(1); i->n = x; return i; }
