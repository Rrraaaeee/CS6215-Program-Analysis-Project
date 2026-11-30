#include "b5_buffer_overrun.c"
int main(int c, char **v) { struct table t; table_init(&t, atoi(v[1])); return b5_use(&t) == 99; }
