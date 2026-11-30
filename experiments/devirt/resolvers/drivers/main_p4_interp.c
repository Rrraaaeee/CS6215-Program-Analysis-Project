#include "p4_interp.c"
int main(int c, char **v) { struct vm vm = { 0, 10 }; unsigned char code[2] = { (unsigned char)atoi(v[1]), 1 }; return p4_run(&vm, code, 2) < 0; }
