/* Runtime for -fsanitize-coverage=edge,indirect-calls,trace-pc.
   Logs each distinct (call site, callee) pair once, appended to
   <DYNTRACE_OUT>.<basename of the executable>, one line per pair:
     <caller module> <caller address> <callee module> <callee address>
   Addresses are relative to the module's load base, except for non-PIE
   executables, where they are absolute (what llvm-symbolizer expects).
   Build without instrumentation: clang -O2 -fPIC -c rt.c  (or -shared). */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <elf.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <fcntl.h>
#include <unistd.h>
#define N (1u << 21)
static uintptr_t tab[N][2];
static int fd = -2;
static __thread int busy;
void __sanitizer_cov_trace_pc(void) {}
static void where(uintptr_t a, const char **mod, uintptr_t *off) {
  Dl_info i;
  *mod = "?"; *off = a;
  if (dladdr((void *)a, &i) && i.dli_fname && i.dli_fbase) {
    const Elf64_Ehdr *h = (const Elf64_Ehdr *)i.dli_fbase;
    *mod = i.dli_fname;
    *off = h->e_type == ET_EXEC ? a : a - (uintptr_t)i.dli_fbase;
  }
}
void __sanitizer_cov_trace_pc_indir(uintptr_t callee) {
  uintptr_t caller = (uintptr_t)__builtin_return_address(0);
  uint32_t h = (uint32_t)((caller * 0x9E3779B97F4A7C15ull) ^ (callee * 0xC2B2AE3D27D4EB4Full)) & (N - 1);
  for (uint32_t i = 0; i < N; i++, h = (h + 1) & (N - 1)) {
    if (tab[h][0] == caller && tab[h][1] == callee) return;
    if (!tab[h][0]) break;
  }
  if (busy) return;
  busy = 1;
  tab[h][0] = caller; tab[h][1] = callee;
  if (fd == -2) {
    const char *p = getenv("DYNTRACE_OUT");
    char exe[4096], path[8192];
    ssize_t k = readlink("/proc/self/exe", exe, sizeof exe - 1);
    if (p && k > 0) {
      exe[k] = 0;
      const char *base = strrchr(exe, '/');
      snprintf(path, sizeof path, "%s.%s", p, base ? base + 1 : exe);
      fd = open(path, O_WRONLY | O_CREAT | O_APPEND, 0644);
    } else fd = -1;
  }
  if (fd >= 0) {
    const char *m1, *m2; uintptr_t o1, o2; char buf[9000];
    where(caller, &m1, &o1); where(callee, &m2, &o2);
    int n = snprintf(buf, sizeof buf, "%s %lx %s %lx\n", m1, (unsigned long)o1, m2, (unsigned long)o2);
    if (n > 0 && write(fd, buf, n) < 0) {}
  }
  busy = 0;
}
