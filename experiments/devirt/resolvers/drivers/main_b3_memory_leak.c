#include "b3_memory_leak.c"
int main(int c, char **v) { static struct buf b; struct type t; t.cached = &b; type_init(&t, atoi(v[1])); return b3_use(&t) < 0; }
