#include "b4_uninitialised.c"
int main(int c, char **v) { static struct buf b; struct file f; f.b = &b; file_init(&f, atoi(v[1])); return b4_use(&f) < 0; }
