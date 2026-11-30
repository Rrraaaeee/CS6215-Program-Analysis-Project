#include "b1_use_after_free.c"
int main(int c, char **v) { struct stream s; s.b = calloc(1, sizeof *s.b); stream_init(&s, atoi(v[1])); return b1_use(&s) < 0; }
