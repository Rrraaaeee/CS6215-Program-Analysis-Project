/* Pattern 4: interpreter dispatch loop over an opcode table. */
#include "common.h"
struct vm { struct img *acc; int sp; };
typedef struct img *(*op_fn)(struct vm *, int);
static struct img *op_load(struct vm *vm, int a) { (void)vm; return mk(a); }
static struct img *op_find(struct vm *vm, int a) { if (a > vm->sp) return NULL; return mk(a); }
static struct img *op_dup(struct vm *vm, int a) { return mk(vm->acc ? vm->acc->n + a : a); }
static const op_fn optable[] = { op_load, op_find, op_dup };
int p4_run(struct vm *vm, const unsigned char *code, int len) {
  int total = 0;
  for (int pc = 0; pc + 1 < len; pc += 2) {
    struct img *r = (/*DEVIRT*/ (optable[code[pc] % 3]) == op_dup ? op_dup(vm, code[pc + 1]) : (optable[code[pc] % 3]) == op_find ? op_find(vm, code[pc + 1]) : (optable[code[pc] % 3]) == op_load ? op_load(vm, code[pc + 1]) : (*optable[code[pc] % 3])(vm, code[pc + 1]));
    total += r->n;
    free(r);
  }
  return total;
}
