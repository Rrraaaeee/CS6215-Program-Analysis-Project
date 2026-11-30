#include "p3_callback.c"
int main(int c, char **v) { init(); return p3_fire(atoi(v[1]), 1) == 99; }
