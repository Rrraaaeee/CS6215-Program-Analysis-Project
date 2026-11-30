# Labelling protocol for null-dereference reports

Used for every report of every tool (static analyzers and LLM stages). The
labeller reads source only; nothing is built or executed, no inputs are written,
and no input that would trigger a crash is described beyond a phrase such as "a
header that declares zero components".

For each report decide whether, in the snapshot's ORIGINAL source (not the
rewritten copy), there is a feasible execution in which the named pointer is NULL
(or was never assigned) at the reported dereference.

Labels
- TRUE: a feasible path exists; cite the lines that establish the NULL source, the
  absence of a guard, and the dereference.
- FALSE: no such path; cite the guard, invariant or impossibility (e.g. the
  reported path calls a function that the function pointer can never hold at
  that call site, or pairs a callee with an object of another kind).
- ASSERT_ONLY: the only guard is an assert(); with assertions enabled the program
  aborts instead of dereferencing.
- UNDECIDED: could not be settled by reading; say what is missing.

Fields per report
- label; trigger: input | allocation-failure | debug-only | n/a
  (input = reachable from untrusted file content or command-line options with all
  allocations succeeding; allocation-failure = needs malloc or a wrapper to fail;
  debug-only = needs a non-default debug level or build option)
- line_correct: whether the reported line is the dereference (true/false)
- bug_key: a short stable name for the underlying defect; reports of the same
  defect share a key. Reuse an existing key from results/labels/*.json when the
  defect is the same.
- cve: the CVE id if the defect is one of the snapshot's ground-truth CVEs
  (decided from the fix commit: same function, same pointer or field), else null
- duplicate_of: id of an earlier report in the same batch with the same sink and
  the same NULL source, else null
- evidence: file:line references; rationale: two to four sentences.
Be conservative: when the path needs an assumption you could not verify, use
UNDECIDED, not TRUE.
