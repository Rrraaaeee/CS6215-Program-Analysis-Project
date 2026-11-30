export const meta = {
  name: 'label-rewrite-reports',
  description: 'Label reports gained after the scoped rewrites and baseline samples; second labeller and judge for gained reports',
  phases: [ { title: 'Label', detail: 'two independent labellers (gained reports), one for baseline samples' }, { title: 'Judge', detail: 'resolve disagreements on gained reports' } ],
}
const ROOT = '/home/qingxuan/proj_cs6215'
const SRC = { b: `${ROOT}/blind/subject-b/src`, c: `${ROOT}/blind/subject-c/src` }
const RULES = `Read source only (Read/Grep/Glob, read-only shell such as grep, sed -n). Do not build, compile or run anything; no web access; no sub-agents. Do not open anything under ${ROOT}/results, ${ROOT}/report, ${ROOT}/nsa/work or ${ROOT}/benchmarks. Do not write test inputs or describe an input that would trigger a crash beyond a short phrase.`
const PROTO = `${ROOT}/nsa/prompts/label.md`
const ITEM_SCHEMA = { type: 'object', properties: { labels: { type: 'array', items: { type: 'object', properties: {
  item: { type: 'integer' }, label: { type: 'string', enum: ['TRUE', 'FALSE', 'ASSERT_ONLY', 'UNDECIDED'] }, trigger: { type: 'string' },
  cause: { type: 'string' }, target_feasible: { type: 'string' }, evidence: { type: 'string' }, rationale: { type: 'string' } },
  required: ['item', 'label', 'trigger', 'cause', 'evidence', 'rationale'] } } }, required: ['labels'] }

const CAUSES = `For every item also give "cause", one of:
- "TP_callee": TRUE, and the null source or the dereference lies inside a function that the trace enters through one of the promoted calls listed in promoted_calls_in_trace (a call the rewrite turned from indirect to direct).
- "TP_other": TRUE, and the path does not depend on a promoted call.
- "FP_infeasible_target": FALSE because the path enters, through a promoted call, a function that the function pointer cannot hold at that call for that object (wrong callee or wrong object kind).
- "FP_infeasible_state": FALSE although the callee is one the pointer can hold: the object state, a protocol invariant or a caller guard rules the null out.
- "FP_model": FALSE because of an analyzer modelling artefact (e.g. a zero-length copy treated as a dereference, a value the library guarantees non-null).
- "FP_other": FALSE for another reason (say which).
- "NA": the item is not TRUE/FALSE.
And "target_feasible": "true"/"false"/"n/a" for whether the promoted callee on the path can really be held by the pointer at that call site in that context.`

const items = args.items
const gained = items.filter(x => x.kind === 'gained-after-rewrite')
const chunk = (arr, n) => { const out = []; for (let i = 0; i < arr.length; i += n) out.push(arr.slice(i, i + n)); return out }

const prompt = (batch, who) => `You are ${who}, labelling static-analyzer null-dereference reports for a program-analysis study. ${RULES}
Read the labelling protocol first: ${PROTO} (labels TRUE / FALSE / ASSERT_ONLY / UNDECIDED; triggers input / allocation-failure / debug-only / n/a). Assertions are compiled out (NDEBUG) in both projects' builds.
Source trees: subject b -> ${SRC.b} ; subject c -> ${SRC.c}. File paths in items are relative to the tree of their subject. Line numbers match these trees.
Items of kind "gained-after-rewrite" were produced by Infer Pulse on a copy of the source in which some indirect calls (*fp)(args) were rewritten into guarded direct calls fp == t1 ? t1(args) : ... : (*fp)(args); promoted_calls_in_trace lists the functions so promoted that appear in the analyzer's trace. Judge every item against the ORIGINAL source: a path through a promoted call is feasible only if the pointer can really hold that function at that call for that object. Items of kind "baseline-sample" come from the unmodified program.
${CAUSES}
Be conservative: UNDECIDED when an assumption could not be verified. Give file:line evidence and a two-to-four sentence rationale.
Items: the objects in ${ROOT}/blind/relabel2/items.json whose "item" number is one of ${JSON.stringify(batch.map(x => x.item))}. Read that file and label exactly those items (each object has subject, kind, file, procedure, line, bug_type, message, trace and, for gained items, promoted_calls_in_trace).`

phase('Label')
const [A, B] = await Promise.all([
  pipeline(chunk(items, 9), (b, _, i) => agent(prompt(b, 'labeller A'), { label: `labelA:${i}`, phase: 'Label', schema: ITEM_SCHEMA })),
  pipeline(chunk(gained, 9), (b, _, i) => agent(prompt(b, 'labeller B (independent)'), { label: `labelB:${i}`, phase: 'Label', schema: ITEM_SCHEMA })),
])
const la = new Map(); A.filter(Boolean).forEach(r => r.labels.forEach(l => la.set(l.item, l)))
const lb = new Map(); B.filter(Boolean).forEach(r => r.labels.forEach(l => lb.set(l.item, l)))
const missingA = items.filter(x => !la.has(x.item)).map(x => x.item)
if (missingA.length) log(`labeller A missed items ${missingA.join(',')}`)
const disagree = gained.filter(x => la.has(x.item) && lb.has(x.item) && (la.get(x.item).label !== lb.get(x.item).label || la.get(x.item).cause !== lb.get(x.item).cause))
log(`${disagree.length} of ${gained.length} gained items disagree (label or cause)`)
phase('Judge')
const judged = await pipeline(disagree, x => agent(`Two independent labellers disagree on one static-analyzer report. Decide by reading the code yourself. ${RULES}
Protocol: ${PROTO}. Source tree: ${SRC[x.subject]}. Item: the object with "item": ${x.item} in ${ROOT}/blind/relabel2/items.json.
Labeller A: ${JSON.stringify(la.get(x.item))}
Labeller B: ${JSON.stringify(lb.get(x.item))}
${CAUSES}
Return one label for the item, with the cause and target_feasible, evidence and rationale (say which labeller was right and why).`, { label: `judge:${x.item}`, phase: 'Judge', schema: { type: 'object', properties: { item: { type: 'integer' }, label: { type: 'string', enum: ['TRUE', 'FALSE', 'ASSERT_ONLY', 'UNDECIDED'] }, trigger: { type: 'string' }, cause: { type: 'string' }, target_feasible: { type: 'string' }, evidence: { type: 'string' }, rationale: { type: 'string' } }, required: ['item', 'label', 'cause', 'rationale'] } }))
return { A: [...la.values()], B: [...lb.values()], judged: judged.filter(Boolean), missingA }