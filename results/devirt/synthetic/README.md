# Resolvers on the synthetic programs (Table "resolve", column "Synthetic")

Nine programs with one indirect call each: the four coding patterns
(`experiments/devirt/patterns/src`) and the five bug types (`experiments/devirt/bugtypes/src`),
copied one per directory to `experiments/devirt/resolvers/src/`. `fp_kinds.c` (a callee-form
demonstration) and the heap-flow programs (no indirect call) are not part of this experiment.
Every resolver analyses each program alone.

| File | Content |
|---|---|
| `sites.json` | The 9 call sites given to the LLM |
| `llm-answers.json` | LLM answers (one read-only agent, brief `nsa/prompts/resolve.md`, Claude Fable 5.2, 44k tokens), written before the traces were made |
| `types-<program>.json` | Signature (`flta`) and struct-field (`field`) targets, `nsa/devirt/resolve_types.py` |
| `svf.json` | SVF 3.4 `wpa -ander -print-fp` on the program alone; with the driver: `svf-with-driver/` |
| `observed/`, `kallgraph/`, `types-before-fix/` | Trace pairs and observed targets per program; KallGraph targets; type-based targets before the correction below |
| `scores.json` | Output of `experiments/devirt/resolvers/score.py` |
| `rewrite-summary.txt` | Analyzer reports after rewriting each program with the exact targets (`run_rewrite.sh`) |

Ground truth: `experiments/devirt/resolvers/drivers/main_<program>.c` calls the program so that every
stored function is reached; built with the tracer of `experiments/dyntrace/rt.c`, one process per
case (three cases trigger the planted bug; the pair is logged before the callee runs). 19 pairs
at 9 sites, equal to the functions in the programs' initialisers and registration calls.

| Resolver | Found of 19 | Returned | False targets |
|---|---|---|---|
| Signature | 19 | 19 | 0 |
| Struct field | 19 | 19 | 0 |
| SVF, program with driver (reported) | 14 | 14 | 0 |
| SVF, program alone | 2 | 2 | 0 |
| KallGraph | 19 | 19 | 0 |
| LLM (raw and after the signature check) | 19 | 19 | 0 |

SVF returns no target at `p1_table.c:9` and `p4_interp.c:12`, the two constant tables
(default options are reported, as for JasPer). Cause at `p1_table.c:9`, checked on the program
alone: clang emits the initialiser of `formats` with the type `{ i32, [4 x i8], ptr }` (explicit
padding member), while the call reads field 1 of `%struct.fmt = { i32, ptr }`; SVF numbers
fields by position, so the store and the load fall on different fields. With `long id` (no
padding) SVF returns both decoders; with `-field-limit=0` (field-insensitive) it returns all
targets at both sites. `-model-arrays=true` does not help at `p1_table.c:9` and returns one of
three targets at `p4_interp.c:12`. Without a driver it resolves only `p3_callback`, since no caller creates the objects.

Correction made during this experiment: `resolve_types.py` counted the callee of a direct call
that returns a pointer as address-taken (`call ptr @f(` matched the "function used as a value"
pattern). Before the fix the two type-based resolvers returned the helper `mk` at two sites
(21 returned, 2 false). Corrected outputs for the real projects are in
`results/devirt/types-fixed/`; see `results/devirt/dyntrace/README.md`.
