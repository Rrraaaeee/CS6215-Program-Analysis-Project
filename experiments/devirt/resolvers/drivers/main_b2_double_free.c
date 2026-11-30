#include "b2_double_free.c"
int main(int c, char **v) { struct codec k; codec_init(&k, atoi(v[1])); b2_use(&k); return 0; }
