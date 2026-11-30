#include "p2_record.c"
int main(int c, char **v) { struct stream s; stream_init(&s, atoi(v[1])); return p2_use(&s, 5) < 0; }
