# Stage 2 brief (API-level variant): entry harness plus selective devirtualisation

Each candidate is a claimed NULL-pointer dereference found by an audit. A static
analyzer (Infer Pulse) could not see it in the whole program, typically because the
path crosses an indirect call (function-pointer table) and because the real `main`
is long. For each candidate you produce two things:

1. **`promote`**: the indirect call sites on the candidate's path and, for each, the
   target function(s) the path goes through. A separate script will rewrite exactly
   those sites in a copy of the project as
   `((X) == t ? t(args) : (*X)(args))`, which preserves behaviour, so that the
   analyzer can follow the call. Choose from the call sites in `<SITES_FILE>` and
   only from the targets listed for that site in `<TARGETS_FILE>`. Name only the
   sites and targets this candidate's path needs: every extra target costs the
   analyzer path budget.
2. **An API-level harness** `h_<id>.c` defining `void harness_<id>(...)`: a short
   function that drives the project the way its applications do, using only the
   project's public entry functions, and reaches the candidate's dereference.

## Harness rules (stricter than the earlier bridging harness)
- Call only functions that the project's own applications or public headers use as
  API (for an image library: open/decode/encode/query functions). Do NOT call a
  format-specific or internal function directly to get around a dispatch table; the
  promoted sites do that job. Do NOT copy the body of any project function into the
  harness.
- If the dereference is inside a project function, the harness must reach it by
  calling the API whose call chain leads there. If the dereference is in an
  application's `main`, copy only the statements from the decode/open call to the
  dereference, verbatim, and say which lines.
- Values that come from outside (streams, option strings, format ids, sizes) are
  parameters of the harness. No NULL or 0 constants for pointers, no casts that
  fabricate objects, no assignments to fields of project objects.
- Keep every guard the real caller has between the API calls you use.
- If the candidate cannot be expressed this way (for example the sink is reachable
  only through internal state that no API sequence controls), write no harness and
  record `"skipped": "<reason>"`. A skipped candidate is better than an unfaithful
  harness.
- Do not build, run or analyse anything; do not write input files or describe
  crash-triggering inputs. Reading and text search only.

## Inputs
- Candidates: `<CANDIDATES_FILE>`; source tree: `<SOURCE_DIR>`.
- Call sites: `<SITES_FILE>`; resolved targets per site: `<TARGETS_FILE>` (field `llm`).

## Output (in `<OUTPUT_DIR>`)
- `h_<id>.c` per candidate that is not skipped. Include only public headers.
- `harnesses.json`: list of {"id", "file": "h_<id>.c" or null, "function":
  "harness_<id>", "api_calls": [functions the harness calls], "copied_lines":
  "file:from-to" or null, "promote": [{"file","line","col","targets":[...]}],
  "skipped": null or reason, "notes"}.
