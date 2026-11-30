# CWE-derived pattern guide: NULL / near-NULL pointer dereference in C

Source: MITRE CWE (cwe.mitre.org, version 5.0 pages, retrieved 2026-11-25). Project-independent.
All code sketches are invented for this guide. A relationship marked **(inferred)** is this
guide's reasoning and is *not* stated on the CWE page; everything else was read on the site.

**How to use.** For every pointer dereference (`*p`, `p->f`, `p[i]`, `p(...)`, or passing `p`
to a callee that dereferences it), ask *"which upstream event could make this NULL, zero, or
never-assigned?"* — then walk the patterns below. Group C is where plain "missing NULL check"
audits miss bugs: the dereference site looks fine and the defect is somewhere else.

**CWE-476 relationship map (as stated on the site)**

- CWE-476 *NULL Pointer Dereference*: ChildOf CWE-754 and CWE-710. CanFollow CWE-252,
  CWE-362, CWE-789, CWE-1325. Its observed-example chains additionally name CWE-456
  (missing initialization), CWE-393 (wrong status code) and CWE-825 (expired pointer).
- CWE-690 is the named chain CWE-252 -> CWE-476.
- CWE-754 (parent) also has children CWE-252, CWE-253, CWE-394; CWE-754 ChildOf CWE-703 (pillar).
- Initialization family: CWE-665 > CWE-909 (CanPrecede 908) > CWE-456 (CanPrecede 457);
  CWE-665 > CWE-908 > CWE-457. CWE-665, 908, 456 and 824 all list observed examples ending
  in a NULL dereference.
- CWE-476's own mitigation text warns that a NULL check "does not address" races (CWE-362)
  or uninitialized variables (CWE-665).

---

## Group A — direct patterns

### A1. Unchecked NULL-returning call — CWE-252 / CWE-690
Route: a function that reports failure by returning NULL is called and the result is used.
CWE-690 lists allocators, tokenizers/searchers (e.g. a missing separator), parsers on
malformed input, and lookups that fail for valid-looking input.
```c
char *sep = strchr(line, ':');
*sep = '\0';                 /* no ':' in line -> NULL */
struct item *it = table_find(tbl, key);
use(it->value);              /* key absent -> NULL */
```
Ask: list every function (libc *and* project-local) that can return NULL — allocation,
`str*chr/str/tok`, `getenv`, `fopen`, lookup/find/get/next/first/pop/peek helpers, parsers.
For each call site, is the result tested before *every* use, including uses inside the
argument list of another call?
Guard: `if (!p) return ERR;` (or `goto fail`) dominating all uses; or a wrapper that aborts.

### A2. Wrong check of the return value — CWE-253 (ChildOf 754), CWE-394
Route: a check exists but tests the wrong thing, so NULL passes. CWE-253's own example tests
an allocator result with `< 0`. CWE-394: a value that is legal for the callee (NULL meaning
"none/empty/not found") is not expected by the caller.
```c
buf = malloc(n);
if (buf < 0) return -1;      /* never true for NULL */
e = map_get(m, k);           /* NULL == "not present", legit */
if (map_error(m)) return -1; /* checks error, not absence */
e->count++;
```
Ask: for each check after a call, is it the callee's actual failure convention (NULL vs -1
vs 0 vs errno vs out-param)? Is the checked variable the one that is dereferenced? Does
"success" imply non-NULL (empty result, EOF, zero items)?
Guard: test of the exact pointer later dereferenced, using the callee's documented sentinel.

### A3. Defective NULL-check expression — CWE-480 / 481 / 783 (inferred link to 476)
Route: assignment instead of comparison, `&&`/`||` swapped, precedence or inverted sense
makes the guard ineffective or dereferences inside the guard itself.
```c
if (p = NULL) return;            /* assigns; then falls through */
if (p == NULL && p->len == 0) …  /* deref exactly when NULL */
if (p != NULL || p->len > 0) …   /* same */
if (!p) log("null %s", p->name); /* error path derefs */
```
Ask: read each NULL test literally. Does the error/log/cleanup branch taken *because*
`p` is NULL use `p`? Does a loop condition test `p` after the body already used it?
Guard: `p && p->x` / `!p || p->x`, early return in the NULL branch.

### A4. Dereference before check; check not dominating — CWE-696 (inferred), CWE-754
Route: the pointer is used in a declaration initializer or earlier statement and only then
checked; or it is checked on one path and used after a join. The late check is evidence the
author believed NULL is possible. (Compilers may also delete the late check: CWE-733/758, inferred.)
```c
int n = ctx->count;          /* use */
if (!ctx) return -1;         /* check comes too late */
if (opt) len = opt->len;
memcpy(dst, opt->data, len); /* outside the guarded block */
```
Ask: for each `if (p)`/`if (!p)`, scan backwards and forwards in the same function for
uses not dominated by it. Any pointer checked *somewhere* in a function is a NULL candidate
*everywhere* in it.
Guard: check precedes first use; all uses lexically inside the guarded region.

---

## Group B — interprocedural / state-based patterns

### B1. Error detected but not acted on — CWE-390, CWE-755
Route: the NULL is noticed (logged, counted, flag set) but control continues to the use.
CWE-390/755 show exactly this with an allocation result.
```c
node = node_new();
if (!node)
    warn("out of memory");   /* no return / goto */
node->next = head;
```
Ask: for each NULL branch, does it leave the function or assign a valid fallback? Watch
macros that log-only in release builds, `if (!p) rc = -1;` with no jump, and missing braces.
Guard: branch ends in `return`, `goto`, `break`, `continue`, or `abort`-like noreturn call.

### B2. Callee hides the failure — CWE-392, CWE-393 (ChildOf 703/684)
Route: the callee hits an error but returns "success" (CWE-392 observed example: non-error
return leads to NULL dereference; CWE-476 lists a CWE-393 chain). The caller's check is
correct and still passes; the out-parameter or object field is NULL.
```c
int load(struct cfg *c, const char *path) {
    FILE *f = fopen(path, "r");
    if (!f) return 0;        /* 0 == OK in this code base */
    c->root = parse(f); return 0;
}
/* caller */ if (load(&c, p) == 0) walk(c.root->kids);
```
Ask: for every function with a status return *and* pointer out-params/fields: on each early
exit, is the status an error, or is the out-pointer set? Look for `rc` initialised to
success and never updated on a `goto out`, and for mixed conventions (0/1/-1/bool).
Guard: every error exit returns a distinct failure code; out-param set to valid on all OK exits.

### B3. Error code swallowed mid-chain — CWE-252 (non-pointer returns), CWE-754
Route: an `int`/`bool`-returning initialiser, parser step or setter fails; its status is
ignored or overwritten; the pointer it was supposed to fill stays NULL and is used later.
CWE-456 lists the chain 252 -> 456 -> 476.
```c
struct conn c = {0};
conn_open(&c, host);         /* status dropped; c.sock stays NULL */
rc = step1(&c); rc = step2(&c);   /* step1's rc overwritten */
send_all(c.sock->fd, msg);
```
Ask: grep calls whose result is discarded or cast to `(void)`, and `rc = f(); rc = g();`
sequences. For each, which pointers does the callee populate only on success?
Guard: each status checked before the next step; or populated pointer checked at use.

### B4. Nullable parameter / contract mismatch — CWE-628, CWE-687, CWE-688, CWE-475 (476 link partly inferred)
Route: caller passes NULL (literal, optional argument, wrong variable) to a callee that
assumes non-NULL. CWE-688 has an observed example where a wrong variable as argument ends in
a NULL dereference. Library functions with undefined behaviour on NULL input are CWE-475 (inferred).
```c
static size_t name_len(const struct user *u) { return strlen(u->name); }
…
report(name_len(find_user(id)));   /* find may return NULL */
render(win, NULL);                 /* "no options" — does render cope? */
```
Ask: for each function that dereferences a parameter without a check, enumerate callers:
any that pass NULL, a possibly-NULL result, a `?:` with NULL, or a field that is optional?
Do sibling functions in the same API check the same parameter (inconsistent contract)?
Does a public/exported entry point trust its arguments?
Guard: check at callee entry, or every caller proves non-NULL; `nonnull` annotations.

### B5. Pointer cleared, freed or detached elsewhere, then used — CWE-415/416/825, CWE-1341, CWE-672, CWE-826, CWE-911
Route: CWE-415/416/825/1341 recommend setting a pointer to NULL after release; CWE-416 notes
the result is that a later access becomes a NULL dereference instead. So any "free and NULL"
or "detach" helper creates a state in which fields are NULL while the owner object is still
reachable. Premature release via reference-count errors (CWE-911, CWE-826 CanPrecede 672) is the same shape.
```c
void sess_close(struct sess *s) { free(s->buf); s->buf = NULL; }
…
sess_close(s);
if (more) sess_write(s, d, n);   /* writes through s->buf */
```
Ask: grep `= NULL` assignments to fields/globals outside constructors. For each, which
functions can run afterwards on the same object (callbacks, retry loops, second close,
"reset then reuse", iteration that continues after removing the current element)?
Guard: state flag or NULL test in every later user; object unlinked from all containers first.

### B6. Check-then-use race on a shared pointer — CWE-362 (CanPrecede 476), CWE-367, CWE-366, CWE-364/828/479, CWE-609/543
Route: the pointer is checked, then another thread, signal handler, callback or re-entrant
call (CWE-1265, inferred) sets it to NULL before the use. CWE-476's mitigation says to lock
*before* the check. CWE-364 notes a window exists even when a freed pointer is nulled.
```c
if (g_cur)                       /* check: no lock held */
    g_cur->hits++;               /* another thread: g_cur = NULL */
if (obj->cb) { unlock(m); obj->cb(obj); }  /* field re-read after unlock */
```
Ask: for globals/shared struct fields that are ever set to NULL: is the field read twice
(check and use) without a lock or local copy? Is the lock dropped between check and use?
Can the callee invoked between them (callback, event dispatch, allocator hook) clear it?
Lazy init without synchronisation (CWE-543/609) can expose a half-built object.
Guard: `tmp = shared; if (tmp) use(tmp);` under lock/atomic load; refcount held across use.

### B7. Use before or without initialisation call; continuing after failed init — CWE-665, CWE-908, CWE-455, CWE-696
Route: an API has an `init()`/`open()`/`setup()` step that fills pointers; another entry
point is reachable before it, after it failed, or after `shutdown()`. CWE-665/908 observed
examples: structures accessed before initialisation completes; entry points that do not
verify the structure was initialised. CWE-824 observed: an auxiliary routine invoked
before the primary initialisation function.
```c
static struct pool *g_pool;      /* static storage: NULL */
int  mod_init(void) { g_pool = pool_new(); return g_pool ? 0 : -1; }
void mod_put(void *x) { pool_add(g_pool, x); }   /* no "initialised?" test */
```
Ask: for each file-scope/static pointer, which functions assign it and which exported
functions read it? Is there a call order (including init failure whose status the caller
ignores, CWE-455/252) in which a reader runs first? Same for per-object `->priv`, `->ops`,
`->ctx` fields filled by a later "attach/bind/start" step.
Guard: `if (!g_pool) return ERR;` in each entry point; init failure aborts start-up.

---

## Group C — vague / indirect patterns (root cause is a different weakness)

### C1. Partially initialised struct: constructor paths that skip a pointer field — CWE-456, CWE-909 -> CWE-908/457 -> CWE-824/476
Route: an object is zero-allocated (`calloc`, `memset`, `= {0}`, static) and only some
construction paths fill a pointer member; a consumer assumes the member is always set.
CWE-824 observed: "pointer in structure is not initialized, leading to NULL pointer
dereference"; CWE-456 notes static-storage variables "might be zero or NULL".
```c
struct img *img_new(int kind) {
    struct img *im = calloc(1, sizeof *im);
    if (!im) return NULL;
    if (kind == KIND_INDEXED) im->palette = pal_new();
    return im;                    /* other kinds: palette == NULL */
}
int img_color(struct img *im, int i) { return im->palette->rgb[i]; }
```
Ask: **for each struct with pointer fields, list every construction path** (alloc
functions, copy/clone, deserialise, stack `= {0}`, static instances, "reset" functions) and
tabulate which fields each path leaves unset. Then for each such field find readers that
do not check it. Pay attention to fields set by an optional later step (parser sees an
optional section, a setter the caller may not invoke) and to clone functions that forget a field.
Guard: field set on all paths, or reader tests the field / tests the discriminating `kind`.

### C2. Variable assigned only on some branches — CWE-457 / CWE-456, CWE-478, CWE-484
Route: a local pointer is initialised to NULL (or not at all) and assigned inside an
`if`/`switch`/loop; one path reaches the use without assignment. CWE-456/457/909 all show a
pointer assigned in only one branch; CWE-457 shows a `switch` that leaves a variable unset.
A NULL initialiser silences compiler warnings but leaves the bug (inferred).
```c
const struct codec *c = NULL;
switch (hdr.type) {
case T_A: c = &codec_a; break;
case T_B: c = &codec_b; break;
}                                 /* no default */
c->decode(buf, n);
```
Ask: for each pointer local declared `= NULL` or uninitialised, enumerate paths to its
first dereference: missing `else`, missing `default`, enum value added later, `if` chains
whose conditions are not exhaustive, `goto` into the middle, early `break` from a loop.
Guard: `default:`/`else` that returns; explicit `if (!c)` after the selection.

### C3. Search loop that may find nothing; loop that may run zero times — CWE-606 / CWE-1284 / CWE-839 (inferred link), CWE-457
Route: a "result" pointer is set inside a loop; when the count is zero, negative, or no
element matches, the pointer keeps its NULL initial value (or the iterator ends as NULL)
and is dereferenced after the loop.
```c
struct ent *best = NULL;
for (i = 0; i < n; i++)           /* n == 0, or nothing matches */
    if (tab[i].score > min) best = &tab[i];
return best->id;
for (p = head; p && p->key != k; p = p->next) ;
p->refs++;                        /* not found -> p == NULL */
```
Ask: after every loop that assigns a pointer or advances a list cursor, is the
"not found / empty" outcome handled? Can the bound be 0 or negative from input (CWE-1284),
with only an upper-bound check (CWE-839)?
Guard: post-loop `if (!best)`; pre-loop `if (n <= 0) return`.

### C4. Empty container / zero count: `first`, `last`, `[0]`, `[n-1]` — CWE-20, CWE-129, CWE-1284, CWE-230 (inferred link)
Route: code takes the head/tail/current element of a list, queue, stack or table that
input can leave empty. `list->head`, `stack[top]`, `arr[count-1]` yield NULL or an element
whose pointer members are zero. Also arrays of pointers that are zero-filled and sparsely populated.
```c
struct tok *t = q->head;          /* empty queue -> NULL */
if (t->kind == TK_END) …
struct frame *f = st->frames[st->depth - 1];   /* depth == 0 */
h = handlers[op];                 /* sparse table: slot never set */
h->run(arg);
```
Ask: for each `->head/->first/->tail/->cur/->top/->parent/->next->x` access and each
`ptr_table[idx]` access, can the container be empty or the slot unpopulated at that point
(empty input, zero-length section, pop without matching push, root node's parent, last
node's next, valid-in-range index whose slot is NULL)? A range check on `idx` (CWE-129) does
not prove the slot is non-NULL.
Guard: `if (!q->head)`, `if (depth == 0)`, `if (!handlers[op])` before use.

### C5. Zero-size or failed allocation caused by arithmetic or input — CWE-789 & CWE-1325 (both CanPrecede 476), CWE-190/191/131/1284 (inferred link)
Route (stated): an untrusted large size makes allocation fail (CWE-789; CWE-690 observed:
large length field -> allocation returns NULL -> dereference); many small allocations
exhaust memory (CWE-1325). Route (inferred): count or size wraps/underflows to 0 or is 0
from input; `malloc(0)`/`realloc(p,0)` may return NULL, or the element array is legitimately
NULL while a separate field still claims elements exist.
```c
n = read_u32(in);
v->items = n ? calloc(n, sizeof *v->items) : NULL;   /* n==0 -> NULL by design */
v->len = n; …
first = v->items[0].name;         /* assumes at least one item */
buf = malloc(hdr.len - HDR_SZ);   /* len < HDR_SZ wraps: huge -> NULL */
buf[0] = tag;
```
Ask: where does each allocation size come from? Can it be 0, negative, wrapped
(`a*b`, `a-b`, `a+1` with `a==MAX`) or huge? Is the result checked, and is the *checked
status* distinguishable from "legitimately empty"? Does later code index the array
without consulting the count? Does `realloc` failure overwrite the only pointer with NULL
while the old length is kept?
Guard: explicit bounds on size (`0 < n && n <= MAX`), allocation result check, count check at use.

### C6. Count/pointer inconsistency inside one object — CWE-1288, CWE-130, CWE-240 (inferred link)
Route: two fields that must agree (`len` and `data`, `nkids` and `kids`, a `has_x` flag and
`x`) are set from separate inputs or on separate paths. One says "present", the other is
NULL. Consumers trust the flag/count and skip the NULL test.
```c
m->nattr = hdr.nattr;                 /* from header */
if (body_ok) m->attr = parse_attrs(in, m->nattr);   /* may be skipped */
for (i = 0; i < m->nattr; i++) puts(m->attr[i].key);
```
Ask: for each (count, pointer) or (flag, pointer) pair in a struct, find every writer of
either member. Is there a path that updates one only (error exit after setting the count,
truncation, "clear" that frees the array but leaves the count, merge/copy of one field)?
Guard: both updated together; consumer tests the pointer itself, not only the count.

### C7. Missing / optional element in input leaves a field NULL — CWE-230, CWE-166, CWE-228/237/239, CWE-20
Route: a parser creates an object and fills fields as it meets elements; a required-in-
practice element is absent, empty or incomplete, so the field stays NULL. CWE-690 observed
examples: missing separator; parse API setting its output to NULL when a component is absent.
CWE-20/230 demonstrate the null-on-missing-value case.
```c
while ((kv = next_pair(in)))
    if (!strcmp(kv->k, "name")) r->name = dup(kv->v);
…
if (r->name[0] == '#') …          /* input had no "name" */
```
Ask: for each parsed/deserialised record, which pointer fields are filled only when a
specific token/section/attribute appears? Is there a post-parse validation that every
field later dereferenced is present? What about empty strings, zero-length sections,
truncated input (EOF mid-record), duplicate elements that free and re-set a field?
Guard: post-parse "required fields" validation; defaults assigned in the constructor.

### C8. Optional callback / ops-table slot called without test — CWE-456 -> CWE-476 (stated chain), CWE-824
Route: a function pointer in a vtable/ops struct/handler array is left NULL for an
unimplemented or unregistered operation and is called unconditionally. CWE-456 and CWE-665
list an observed chain: an unimplemented operation pointing to an uninitialised handler
causes a NULL dereference. CWE-824: an uninitialised pointer "used as a function call".
```c
static const struct ops file_ops = { .read = f_read, .close = f_close };  /* .seek unset */
…
return h->ops->seek(h, off);
if (cfg->on_error) …;  cfg->on_done(ctx);   /* one hook checked, sibling not */
```
Ask: for each struct of function pointers, list all instances (designated initialisers
omit members silently) and all call sites; which members are NULL in some instance and
called without `if (ops->m)`? Are registration functions able to store NULL? Is the `ops`
pointer itself set for every object kind? Is a hook cleared on unregister while calls can still arrive?
Guard: `if (ops && ops->m)`, default stub functions, registration rejecting NULL.

### C9. Assertion as the only guard — CWE-617 (ChildOf 670/705)
Route: CWE-617's example is `assert(x != null)` on externally supplied data. In C the
assertion either aborts (reachable assertion) or, when compiled out with `NDEBUG` or a
project debug macro, leaves no guard at all and the dereference follows (the NDEBUG
consequence is inferred).
```c
struct pkt *p = queue_pop(q);
assert(p != NULL);                /* compiled out in release */
DBG_CHECK(p->hdr);                /* project macro: no-op unless DEBUG */
handle(p->hdr->type);
```
Ask: grep `assert`, `ASSERT`, `*_CHECK`, `BUG_ON`-style macros whose argument is a pointer.
Read the macro definition: does it survive release builds, and does it return or merely
log? Can the asserted condition be false for some input or failure (not just programmer error)?
Guard: a real `if (!p) return ERR;` in addition to, or instead of, the assertion.

### C10. Cleanup / error path over a half-built object — CWE-404 / CWE-459 (inferred link), CWE-824, CWE-390, CWE-239
Route: construction fails midway and jumps to a shared `fail:` label or calls the generic
destructor, which dereferences members not yet created (`obj->a->b`, `list_del(obj->node)`,
`obj->ops->destroy`). The same happens when a destructor is called on a never-opened or
already-closed object, or twice. CWE-824 observed examples describe releasing pointers in
structures left uninitialised after a failed request.
```c
int dev_open(struct dev **out) {
    struct dev *d = calloc(1, sizeof *d);
    if (!d) goto fail;            /* d == NULL at fail */
    if (!(d->bus = bus_get())) goto fail;
    …
fail:
    chan_close(d->chan->fd);      /* d or d->chan may be NULL */
    free(d); return -1;
}
```
Ask: for each `goto` label / destructor / `*_free`, `*_close`, `*_reset`: which members
does it dereference (not merely pass to `free`)? For each jump or call site, which of those
are still NULL? Does the destructor tolerate a NULL object itself, a zeroed object, and a
second call? Do cleanup loops (`for i < n: free(a[i]->x)`) handle slots not yet filled?
Guard: per-member `if (d && d->chan)`; staged labels unwinding only what was built.

### C11. Type confusion / wrong union member read as pointer — CWE-843 (CanPrecede 119), CWE-588, CWE-704 (476 link inferred)
Route: a tagged union, `void *` user-data, or "base struct" cast is accessed as the wrong
type; an integer 0, a small enum, or a zeroed different-layout struct is then read as a
pointer (NULL or near-NULL). CWE-456 lists a chain where an unset union member leads to an
invalid-pointer access.
```c
struct val { int tag; union { long i; char *s; struct list *l; } u; };
size_t n = strlen(v->u.s);        /* tag not checked: v->u.i == 0 */
struct btn *b = (struct btn *)widget;   /* widget is really a label */
b->on_click->fn(b);
```
Ask: for each union with a pointer member and each downcast from `void *`/base type: is
the discriminator checked on *this* path? Can input pick the tag independently of the
payload? Do container-of style casts run on NULL bases (yielding small non-NULL addresses
that defeat `if (p)` checks)?
Guard: `if (v->tag != T_STR) return ERR;` immediately before the access.

### C12. Near-NULL: offset from a NULL base — CWE-823 / CWE-129 (CanPrecede 823), CWE-476 (inferred)
Route: the base pointer is NULL and the code computes `&base->field`, `base + off` or
`base[idx]`; the address is small but non-zero, so later NULL tests pass and the fault
occurs far from the cause. Includes pointer arithmetic on a failed search result.
```c
struct hdr *h = find_hdr(buf);    /* may be NULL */
uint8_t *payload = (uint8_t *)h + sizeof *h;
if (payload) consume(payload[0]);
char *ext = strrchr(name, '.') + 1;   /* NULL + 1 */
```
Ask: grep arithmetic applied directly to call results (`f(...) + k`, `&f(...)->m`,
`f(...)[i]`) and member-address computations on unchecked pointers. Is a later `if (p)`
testing the derived pointer rather than the base?
Guard: NULL test on the *base* before any arithmetic.

### C13. Stale "known non-NULL" fact after mutation — CWE-754 / CWE-367 shape, single-threaded (inferred)
Route: a pointer was checked or is "obviously" valid, but an intervening call reallocates,
removes, resets or re-looks-up the object so the field is now NULL: `realloc`-style grow
that failed, a helper that pops the current element, a re-parse that clears fields, a loop
iteration that consumes the last item.
```c
if (!s->cur) return;
advance(s);                       /* may set s->cur = NULL at end */
emit(s->cur->text);
p = realloc(p, n * 2);            /* failure: p = NULL, old block leaked */
p[n] = x;
```
Ask: between each NULL check and each use, list calls that take the owner object (or have
access via globals). Can any of them clear or replace the checked field? In loops, is the
check re-done after the cursor moves?
Guard: re-check after the mutating call; use a local snapshot when the object can't be freed.

### C14. Resource-exhaustion induced NULL deep in a call chain — CWE-1325, CWE-789, CWE-770 -> CWE-476
Route: the allocation that fails is inside a helper several levels down; intermediate
layers convert "NULL" into a default-initialised object, an empty result, or an ignored
status (B2/B3), so the top-level code never sees a failure. Especially duplicators
(`strdup`-like, clone, intern) and container growth.
```c
static void set_name(struct u *u, const char *s) { u->name = dup_str(s); }  /* void: failure lost */
…
set_name(u, in);  len = strlen(u->name);
```
Ask: for `void` functions and setters that allocate internally, how does a failure
propagate? For each struct field assigned from an allocating call, is it checked there or
at the readers? Is allocation in a loop bounded by input (CWE-1325)?
Guard: setter returns status and caller checks; or allocation wrapper never returns NULL.

---

## Look-alikes (not CWE-476; do not report as NULL dereference)

- CWE-170 / CWE-463 *null termination / sentinel*: "null" here is the `'\0'` byte or an
  end marker; the result is over-read (CWE-126), not a NULL pointer. Only relevant when a
  missing *NULL-pointer* sentinel in a pointer array is involved.
- CWE-824 with indeterminate (non-zero) stack garbage, CWE-416/825 dangling pointers, CWE-822
  untrusted pointer values: invalid but not NULL. Report as their own class; note it if the
  uninitialised storage is zeroed (static/`calloc`) because then it *is* C1/C2.
- CWE-369 divide by zero, CWE-617 pure abort: same crash symptom, different weakness.

---

## Audit checklist

1. Which functions (libc and local) can return NULL, and is every call site's result checked before all uses? (A1)
2. Does each check test the right variable with the callee's real failure convention? (A2)
3. Is any NULL test malformed (`=`, `&&`/`||` swapped) or does its NULL branch use the pointer? (A3)
4. Is any pointer dereferenced earlier in the function than it is checked, or after the guarded block? (A4)
5. Does every "pointer is NULL" branch actually leave the path (return/goto), not just log? (B1)
6. Can a callee return success while leaving its out-pointer/field NULL? (B2)
7. Which status returns are discarded or overwritten, and what pointers did those calls populate? (B3)
8. For each function that dereferences a parameter unchecked, can any caller pass NULL or a nullable result? (B4)
9. Which fields are set to NULL after free/close/detach, and who can still run on that object? (B5)
10. Is a shared pointer read twice (check, then use) without a lock or a local copy; is the lock dropped in between? (B6)
11. Can an exported function run before init, after failed init, or after shutdown? (B7)
12. For each struct with pointer fields: which constructor/clone/reset paths leave which fields NULL, and who reads them unchecked? (C1)
13. Can a pointer local reach its dereference without assignment (missing else/default, non-exhaustive chain)? (C2)
14. After each search loop or list walk, is the "not found / zero iterations" case handled? (C3)
15. Can a container be empty, a stack depth zero, or an in-range table slot NULL where head/top/slot is used? (C4)
16. Can an allocation size or element count be 0, wrapped, or huge, and do count and pointer always agree? (C5, C6)
17. Which fields does the parser fill only if an optional/missing input element appears, and is presence validated? (C7)
18. Are all function-pointer slots (ops tables, hooks, handler arrays) tested or filled in every instance before being called? (C8)
19. Is an `assert`-style macro the only thing between a nullable pointer and its dereference? (C9)
20. Do error labels, destructors and cleanup loops dereference members of half-built, zeroed, or already-released objects? (C10)
21. Is a union/`void *` payload read as a pointer without checking its tag; is arithmetic done on a possibly-NULL base; does a call between check and use clear the pointer? (C11–C13)
