# Stage 1 brief, CWE-guided variant: blind LLM audit with a weakness-pattern guide

You are auditing a C codebase for NULL-pointer dereference bugs (CWE-476). This is
a blind evaluation of how well code reading alone finds such bugs, so the rules
below matter as much as the findings.

## Subject
The source tree is at `<SOURCE_DIR>` (`<ONE-LINE DESCRIPTION, SIZE>`).

## Rules (strict)
- Read ONLY files under `<SOURCE_DIR>` and the pattern guide `<GUIDE_FILE>`.
- No web access of any kind. Do not look up the project, its bug tracker,
  advisories or CVE databases.
- Do not run any static analyzer, compiler, sanitizer or fuzzer, and do not build
  or execute the code. Use only file reading and text search.
- Do not use git.
- Base every finding on the code in front of you. Do not report a bug because you
  recall that this project had some known vulnerability; if you recognise
  something from memory, say so in that finding's `notes` field.
- Do not spawn further agents.

## What to look for
Any place where a pointer that can be NULL at run time is dereferenced (directly,
via `->`, `[]`, `*`, or by passing it to a function that dereferences it without
checking). Consider all sources of NULL:
- allocation or constructor functions whose failure result is not checked;
- lookup/getter functions that return NULL for "not found" or on error;
- struct fields or table entries that are left NULL on some path (optional
  operations in a function-pointer table, fields initialised to 0 and only set on
  some branches, fields that stay NULL when the input omits something or contains
  malformed data);
- error-handling and cleanup paths that run on partially constructed objects;
- NULL that crosses function boundaries (returned by a callee, stored in a struct,
  passed as a parameter).
Pay particular attention to code that parses untrusted input: decoders, header
parsers, and their cleanup/destroy/dump routines. Unchecked out-of-memory returns
are valid findings too, but label them as such.

## Pattern guide (read it first)
`<GUIDE_FILE>` is a project-independent guide derived from the CWE catalogue. It
lists weaknesses that end in a NULL dereference, grouped as (A) direct,
(B) interprocedural or state-based and (C) vague or indirect. Read it completely
before opening any source file, then apply its audit checklist to the codebase
item by item. Spend most of your effort on group C: a previous audit without the
guide already covered the direct patterns well. A pointer that is uninitialised,
or that is NULL only because an upstream count, size or field is wrong, counts as
a finding when the result is a dereference of a NULL or never-assigned pointer.

Work systematically over every directory. Trace interprocedurally where needed,
and check whether a guard exists on the path before reporting. Prefer fewer,
well-justified findings over a long list of speculative ones, but do not drop a
finding just because it needs a malformed input.

## Output
A JSON array written to `<OUTPUT_DIR>/findings.json`, one object per distinct bug:

    {
      "id": 1,
      "file": "...",
      "function": "function where the NULL dereference happens",
      "line": 123,
      "null_source": "where the NULL value comes from: file, function, line, and why it can be NULL",
      "dereference": "the expression that dereferences it",
      "path": "how execution gets from the NULL source to the dereference, including the call chain",
      "trigger": "what input or condition triggers it",
      "cwe_pattern": "id of the guide pattern (and CWE ids) that led you to this finding, or 'none'",
      "category": "input-triggered | allocation-failure | api-misuse | other",
      "confidence": "high | medium | low",
      "notes": "anything else, including whether you recognised this from memory"
    }

Also write `<OUTPUT_DIR>/coverage.md` listing which files were examined in depth,
skimmed, or not reached, and which checklist items were applied and what each
turned up (including items that turned up nothing).

Start the agent from a working directory whose path reveals nothing about the
project's known vulnerabilities.
