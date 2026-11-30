# Stage 2 brief: bridging-harness synthesis

You are given candidate NULL-pointer-dereference findings for a C project. Each
candidate names a NULL source, a dereference, and a path between them. A symbolic
analyzer (Infer Pulse) will later be run on your output to check each candidate.
Pulse cannot follow calls through function pointers and loses track of values
that travel through long chains of unrelated code, so your job is to write, for
each candidate, a small **bridging harness**: one C function that connects the
claimed source to the claimed dereference using direct calls to the project's own
functions.

## Rules for a harness
1. One file per candidate, `h_<id>.c`, defining exactly one function
   `harness_<id>(...)`. Start the file with a comment giving the candidate id and
   one sentence on what is bridged (for example which indirect call is replaced by
   a direct call).
2. The harness must obtain the possibly-NULL pointer by **calling the project
   function(s) the candidate names as the source**. It must not create the NULL
   itself: no `NULL`, `0` or `(void *)0` may be assigned to, or passed as, any
   pointer, except where the project's own callers pass a literal 0 for an
   unrelated optional argument (say so in a comment).
3. Every value that comes from outside (streams, option strings, sizes, flags)
   must be a parameter of the harness, so the analyzer treats it as unknown. Do
   not hard-code values chosen to force the bug.
4. The harness must then **call the project function that contains the
   dereference**, passing the object through unchanged. Only if that function
   cannot be called from another file (it is `main`, or the dereference is in a
   macro expansion inside `main`) may the harness repeat the dereferencing
   statement itself, copied verbatim; say so in the comment.
5. Keep the checks the real path performs between source and dereference (for
   example `if (!image) return 0;` when the real caller checks the result). Do not
   remove a real guard; do not add guards the real path lacks.
6. If the source or the dereferencing function is `static`, the harness file may
   `#include` that project `.c` file to gain access. Use this only when needed.
7. If a candidate needs no bridging because the source and the dereference are in
   the same function, the harness simply declares the function's parameters and
   calls it.
8. If you cannot write a faithful harness under these rules, do not write one;
   record the reason instead.

## Output
- Harness files in the given output directory.
- `harnesses.json` in the same directory: an array of
  `{"id": <candidate id>, "file": "h_<id>.c" | null, "function": "harness_<id>" | null,
    "bridged": "what was bridged", "source_call": "project function providing the pointer",
    "sink_call": "project function containing the dereference (or 'inline copy')",
    "includes_c_file": true|false, "skipped_reason": null | "..."}`.
- Each harness must pass a syntax check with the command given in the task.
