export const meta = {
  name: 'report-audit-and-evidence',
  description: 'Audit the report against the rubric, re-verify the 28 CVE paths, and LLM-resolve indirect calls in the GPAC and radare2 analysis scopes',
  phases: [
    { title: 'Resolve', detail: 'LLM target resolution for scoped call sites (read-only, writes JSON)' },
    { title: 'CVE paths', detail: 'blind re-trace of each CVE, then reconcile with the earlier record' },
    { title: 'Audit', detail: 'five read-only lenses over the report' },
  ],
}

const ROOT = '/home/qingxuan/proj_cs6215'
const RULES = `Hard rules: read files only (Read/Grep/Glob, read-only shell such as grep, sed -n, git show/log on the repos under ${ROOT}/benchmarks/realworld/repos). Do NOT build, compile or run any project code, Infer, Clang analyzer, SVF or any other analysis tool. No web access. Do not write any test input and do not describe an input that would trigger a crash beyond a short phrase. Do not spawn sub-agents.`

// ---------- Resolve ----------
const RESOLVE = (c) => `You resolve indirect-call targets for a static-analysis study. ${RULES}
Do not open anything under ${ROOT}/results, ${ROOT}/benchmarks, ${ROOT}/nsa/work or ${ROOT}/report.

Source tree: ${c.src}
Call sites: ${c.sites} (${c.n} sites; JSON list of {file, line, col, caller, text}; file is relative to the source tree; col is where the call expression starts, a tab counts as one column).

For each site, determine the set of functions that the called pointer can hold when execution reaches that call.
- A function belongs in the set only if you found, in the code, how its address gets into the pointer called at the site: a table initialiser, an assignment to that struct field, a registration call, or an argument passed down a call chain. Give that evidence as file:line. Never include a function because its name or signature merely looks similar.
- Be complete as well as precise: trace every place the field or variable is written, including struct copies and tables selected by an index or lookup. For plugin or registry tables, enumerate the members (e.g. every plugin struct that sets that member).
- Use the default build configuration; note conditional members.
- If different call paths can only see a subset at this site, give the subset and explain.
- If the set is very large (more than 40 functions), you may stop enumerating after you have established that it exceeds 40: return the functions found so far, set "complete": false and "too_many": true.
- If you cannot determine the set, return an empty list and say why. Do not guess.
- A function that is static in a file other than the call site's file is still a target: list it by name with "@<its file>" appended (e.g. "saio_box_read@src/isomedia/box_code_base.c").

Write ${c.out}: a JSON list with one object per input site, same order:
{"file":"...","line":0,"col":0,"targets":["name or name@file"],"evidence":{"name":"file:line, phrase"},"complete":true,"too_many":false,"notes":"..."}
Write the file before you finish (write it in pieces if needed, but the final file must contain all ${c.n} sites). Return a short structured summary.`

const RES_SCHEMA = { type: 'object', properties: {
  written: { type: 'boolean' }, sites: { type: 'integer' }, empty_sets: { type: 'integer' }, too_many: { type: 'integer' }, notes: { type: 'string' } },
  required: ['written', 'sites'] }

// ---------- CVE paths ----------
const TRACE = (c) => `For a program-analysis study, trace ONE known vulnerability: ${c.cve} in ${c.project}. ${RULES}
Do not open ${ROOT}/results, ${ROOT}/blind/cve-paths.json, ${ROOT}/report or ${ROOT}/nsa.
Source snapshot (the vulnerable version): ${c.src}. Ground truth and fix commit: ${c.gt}. Recorded sink: ${c.sink}.
Read the sink function and the fix, then trace back to where the dereferenced pointer becomes null (or invalid). Answer precisely:
1. is_null_deref: is the defect a dereference of a NULL pointer (true) or something else (uninitialised field, out-of-bounds index, type confusion, short buffer)?
2. source_kind: how the value becomes null: "explicit_null" (assigned 0/NULL or a function returns NULL), "zero_init_calloc" (field of an object allocated by calloc, never assigned), "zero_init_memset" (field zeroed by memset or a macro that calls memset, never assigned), "alloc_failure", "uninitialised", "not_null", or "other".
3. source and sink: file:line each.
4. indirect_between: does control between source and sink pass through a call made through a function pointer, so that an analyzer that cannot resolve that call cannot connect them? Give the site file:line and the call text.
5. link: how does the null value travel from source to sink? "same_function", "return_value" (returned through direct calls), "argument" (passed down through direct calls), "heap_common_caller" (stored in an object or container and fetched later, but one analysed function calls both the code that stores it and the code that reads it, directly or through direct callees), "heap_separate_entry" (stored in one API call and read in another; no single function in the library calls both), or "other". Explain in one sentence, naming the common caller if any.
6. reader_chain: if the source is in a parser called through a dispatch table (e.g. a box/atom reader registry or a plugin), list the chain of table-dispatched calls that must succeed for the object holding the null to be created and stored (e.g. moov -> trak -> mdia -> ...). Otherwise "none".
7. reach_indirect: is the function containing the sink reachable from program entry points only through an indirect call? Give the site if found.
Cite file:line evidence for every answer and give a confidence (high/medium/low).`

const TRACE_SCHEMA = { type: 'object', properties: {
  is_null_deref: { type: 'boolean' }, source_kind: { type: 'string' }, source: { type: 'string' }, sink: { type: 'string' },
  indirect_between: { type: 'boolean' }, indirect_site: { type: 'string' }, link: { type: 'string' }, link_explanation: { type: 'string' },
  reader_chain: { type: 'string' }, reach_indirect: { type: 'boolean' }, reach_site: { type: 'string' },
  evidence: { type: 'string' }, confidence: { type: 'string' } },
  required: ['is_null_deref', 'source_kind', 'indirect_between', 'link', 'confidence'] }

const JUDGE = (c, fresh) => `Two independent analysts traced ${c.cve} (${c.project}). Reconcile them by reading the code yourself where they disagree. ${RULES}
Source snapshot: ${c.src}. Ground truth/fix: ${c.gt}.
Earlier record (analyst A): the object with "cve": "${c.cve}" in ${ROOT}/blind/cve-paths.json.
New trace (analyst B, blind to A): ${JSON.stringify(fresh)}
For each field (is_null_deref, source_kind, indirect_between, link, reader_chain, reach_indirect) decide the correct value. Where A and B differ, check the code and say who was right and why. Be skeptical of both: default to the answer best supported by file:line evidence. Use B's field vocabulary (link: same_function/return_value/argument/heap_common_caller/heap_separate_entry/other; source_kind: explicit_null/zero_init_calloc/zero_init_memset/alloc_failure/uninitialised/not_null/other).`

const JUDGE_SCHEMA = { type: 'object', properties: {
  cve: { type: 'string' }, is_null_deref: { type: 'boolean' }, source_kind: { type: 'string' }, indirect_between: { type: 'boolean' }, indirect_site: { type: 'string' },
  link: { type: 'string' }, common_caller: { type: 'string' }, reader_chain: { type: 'string' }, reach_indirect: { type: 'boolean' },
  disagreements: { type: 'string' }, confidence: { type: 'string' }, one_line: { type: 'string' } },
  required: ['cve', 'is_null_deref', 'source_kind', 'indirect_between', 'link', 'disagreements', 'confidence', 'one_line'] }

// ---------- Audit ----------
const AUD_BASE = `You audit a course-project report on static analysis (read-only). ${RULES}
Files: the report source ${ROOT}/report/main.tex and ${ROOT}/report/sections/*.tex (the compiled PDF is ${ROOT}/report/main.pdf); the source of every number: ${ROOT}/results/SUMMARY.md; the course brief and grading rubric: ${ROOT}/course-project-doc.pdf; the artifact README: ${ROOT}/README.md.
Intended central idea of the report (the author's): an LLM identifies the targets of indirect calls (calls through stored function pointers), and a script rewrites (devirtualises / "flattens") those calls into guarded direct calls in the source, so that unmodified symbolic analyzers (Infer Pulse, Clang Static Analyzer) can trace null values through hard-to-reach regions. The report should focus on evaluation methodology: control experiments, a clear and strong baseline, representative workloads, ablations, root-cause breakdown of contributors, classification of code patterns that cause true positives, false positives and false negatives, and a clear statement of what the method cannot achieve.
Return findings with a precise location (section file and line, or figure/table label), what is wrong or missing, why it matters for the rubric or the central idea, and a concrete fix. Rank by impact on the grade.`

const LENSES = [
  { key: 'rubric', p: `LENS: rubric compliance. Go criterion by criterion through the rubric and the "Final Report" requirements of the brief (Preliminaries 10%, Evaluation Setting 10%, Neuro-symbolic design 30%, Comparative evaluation 30%, Writing 10% incl. AI Usage Statement, Artifact 10%; page limits; name/ID; repository link; resource budget statement and how it shaped scope; design iterations and abandoned versions; representative successes/failures, FP/FN, negative results; what the student designed vs infrastructure; inspiration from prior work and the difference; the brief lists KallGraph (S&P 2025) as an example indirect-call baseline). For each criterion say what the report already provides, what is missing or weak, and the fix.` },
  { key: 'coherence', p: `LENS: coherence and orphans. Read the report end to end. Does every section, paragraph, figure and table serve the central idea? List: (a) content that no longer fits the central idea or is a leftover of earlier exploratory directions (e.g. CWE-guided audits, harness/LLM-audit material presented as a second method, terms defined but never used), (b) repetition across sections, (c) logical gaps where a result is stated without the question it answers, (d) places where the research questions, findings and conclusion do not line up, (e) inconsistent terminology. Propose a target section outline that tells one story, and for each existing paragraph say keep / move / cut / merge.` },
  { key: 'method', p: `LENS: evaluation methodology. Inventory what the evaluation already contains, using results/SUMMARY.md as the inventory of experiments actually run: baselines (analyzers and call resolvers), controls (same-pipeline unrewritten copy, run-to-run noise, fixed-version control, imprecise-target variants, etc.), workloads (Juliet, small pattern programs, three real projects, 28 CVEs, call-site samples), ablations (resolver, K, site selection, guarded vs specialised variants), root-cause breakdowns, TP/FP/FN pattern classification, limitations. Then list gaps a strict reviewer would flag: missing controls, unfair comparisons, baselines that are weak or reimplemented, places where the central method (LLM targets + rewrite) was not actually what was run (e.g. struct-field targets used instead of LLM targets on the large projects), counts that depend on lenient matching rules, results from a single run, conclusions not supported by the data. For each gap propose the cheapest experiment or analysis that would close it, and say what can only be stated as a limitation.` },
  { key: 'numbers', p: `LENS: number and claim fact-check. For every number, count and quantitative claim in the report (abstract, introduction, figures, tables, findings, discussion, conclusion), find its source in results/SUMMARY.md (or the data file SUMMARY.md points to) and check it. Report every mismatch, every number without a source, every inconsistency between two places in the report, and every claim worded more strongly than the data allows. Quote the report text and the source text.` },
  { key: 'artifact', p: `LENS: artifact and reproducibility. Check README.md against the repository: every path it names exists (use ls/find), every script it names exists and its usage line matches the script's own usage/argparse, every result file the report relies on is present, the steps reproduce each figure/table of the report, newer scripts and experiments are documented (experiments/devirt/patterns, experiments/devirt/heapflow, nsa/devirt/score_by_pattern.py, nsa/devirt/run_gpac_spec.sh, rewrite.py --assume, results/labels/cve-paths.json, results/labels/site-patterns.json, results/labels/second-labeller/). List missing or stale items and the fix. Also say whether an agent (Claude Code/Codex) could reproduce the results from the README alone and what instruction file would help.` },
]
const AUD_SCHEMA = { type: 'object', properties: {
  summary: { type: 'string' },
  findings: { type: 'array', items: { type: 'object', properties: {
    location: { type: 'string' }, problem: { type: 'string' }, why: { type: 'string' }, fix: { type: 'string' }, impact: { type: 'string', enum: ['high', 'medium', 'low'] } },
    required: ['location', 'problem', 'fix', 'impact'] } },
  outline: { type: 'string' } },
  required: ['summary', 'findings'] }

const SRC = { gpac: `${ROOT}/blind/subject-c/src`, radare2: `${ROOT}/blind/subject-b/src`, jasper: `${ROOT}/blind/subject-a/src` }
const GT = { gpac: `${ROOT}/benchmarks/realworld/ground-truth-gpac.json and ${ROOT}/benchmarks/realworld/bugs.json (fix commit; clone at ${ROOT}/benchmarks/realworld/repos/gpac)`,
  radare2: `${ROOT}/benchmarks/realworld/ground-truth-radare2.json and ${ROOT}/benchmarks/realworld/bugs.json (clone at ${ROOT}/benchmarks/realworld/repos/radare2)`,
  jasper: `${ROOT}/benchmarks/realworld/bugs.json (fix commit; clone at ${ROOT}/benchmarks/realworld/repos/jasper)` }

const chunks = args.chunks
const cves = args.cves.map(c => ({ ...c, src: SRC[c.project], gt: GT[c.project] }))

const [resolved, cvePaths, audits] = await Promise.all([
  pipeline(chunks, c => agent(RESOLVE(c), { label: `resolve:${c.subject}:${c.sites.split('/').pop()}`, phase: 'Resolve', schema: RES_SCHEMA })),
  pipeline(cves,
    c => agent(TRACE(c), { label: `trace:${c.cve}`, phase: 'CVE paths', schema: TRACE_SCHEMA }),
    (fresh, c) => fresh ? agent(JUDGE(c, fresh), { label: `judge:${c.cve}`, phase: 'CVE paths', schema: JUDGE_SCHEMA }) : null),
  parallel(LENSES.map(l => () => agent(AUD_BASE + '\n\n' + l.p, { label: `audit:${l.key}`, phase: 'Audit', schema: AUD_SCHEMA }).then(r => r ? { lens: l.key, ...r } : null))),
])
const missing = chunks.filter((c, i) => !resolved[i] || !resolved[i].written).map(c => c.sites)
if (missing.length) log(`resolution not written for ${missing.length} chunks: ${missing.join(', ')}`)
return { resolved: resolved.map((r, i) => ({ chunk: chunks[i].sites, ...r })), missing, cvePaths: cvePaths.filter(Boolean), audits: audits.filter(Boolean) }
