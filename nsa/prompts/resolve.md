# Stage 0 brief: resolve indirect-call targets (LLM)

You are given a C source tree and a list of indirect call sites (calls through a
function pointer). For each site, determine the set of functions that the pointer
can refer to at run time when execution reaches that call.

## Inputs
- Source tree: `<SOURCE_DIR>`
- Call sites: `<SITES_FILE>` — JSON list of {"file", "line", "col", "caller", "text"};
  `file` is relative to the source tree, `col` is the column where the call
  expression starts (a tab counts as one column), `text` is the source line.

## Rules
- Read only files under `<SOURCE_DIR>` and the sites file. No web access, no git, no
  compiler or analysis tools, no sub-agents; use file reading and text search only.
- A function belongs in a site's target set only if you found, in the code, how its
  address gets into the pointer that the site calls: a table initialiser, an
  assignment to that struct field, a registration call, or an argument passed down a
  call chain. Give that evidence as file:line. Do not include a function because its
  name or signature merely looks similar.
- Be complete as well as precise: trace every place the field or variable is written,
  including struct copies and tables selected by an index or lookup.
- If the set depends on build configuration (#if), give the set for the default
  configuration and note the conditional members.
- If different call paths to the same site can only see different subsets (for
  example the pointer always comes from one specific table at this site), give the
  subset for this site, and explain.
- If you cannot determine the set, return an empty list and say why. Do not guess.

## Output
Write `<OUTPUT_FILE>`: a JSON list with one object per site, same order as the input:

    {"file": "...", "line": 0, "col": 0,
     "targets": ["function names"],
     "evidence": {"function name": "file:line and one phrase"},
     "complete": true | false,   // false if you believe other targets may exist that you could not find
     "notes": "..."}
