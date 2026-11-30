# Call targets observed in execution (ground truth for Table "resolve")

Produced by `experiments/dyntrace/` (see the top-level README). Per project:
`pairs.log.<tool>` (deduplicated tracer output), `observed.json` (targets per call
site, as `function@defining-file`), `scores*.json` (output of `nsa/devirt/score_dyn.py`).

| Project | Inputs | Sites traced | Observed pairs |
|---|---|---|---|
| JasPer 4549e05 | 17 bundled images, 3 tools, all formats and documented options (no JPEG library, so no JPEG codec) | 23 of 28 | 90 |
| radare2 59a9dfb, `libr/bin` scope | 491 files of radare2-testbins d089bd5 (`radare2/files.txt`; fuzzed/crash files excluded) | 476 of 768 | 837 |
| GPAC 24c0988, ISO-media scope | 78 media and 400 scene files of gpac/testsuite 6d67732 (`oss-fuzzers` not used) | 58 of 223 | 532 |

Scores on these sites (found of observed / returned):

| Resolver | JasPer | radare2 scope | GPAC scope |
|---|---|---|---|
| Signature | 90 / 527 | 830 / 15,701 | 455 / 9,764 |
| Struct field | 90 / 191 | 830 / 12,484 | 453 / 5,235 |
| SVF | 79 / 684 | did not finish | did not finish |
| KallGraph | 71 / 113 | 482 / 863 | 527 / 1,742 |
| LLM (after the signature check) | 90 / 141 | 836 / 1,037 | 231 / 374 |

Notes. Observed targets are a subset of the true ones: a miss is certain, an
unobserved returned target is not necessarily false. 428 of the 476 radare2 sites
call only `r_cons_printf`; on the other 48 the LLM finds 408 of 409 (609 returned)
and KallGraph 400 (701 returned). 300 of the LLM's 301 GPAC misses are at six
box-registry calls in `src/isomedia/box_funcs.c` that it marked incomplete; at the
51 sites it marked complete it finds 74 of 75. A function defined in an included
file (`.inc`, `.h`) is matched by name only. Some tool runs on these inputs crashed
or timed out on the old snapshots; pairs logged before that are kept.

Correction (30 Nov 2026). The signature and struct-field rows use the corrected
`resolve_types.py` (`results/devirt/types-fixed/`, scores in `scores-*.json` there). The earlier
rule counted directly called pointer-returning functions as address-taken and returned 537 /
31,077 / 9,764 (signature) and 191 / 26,576 / 5,235 (struct field); "found" did not change.
The stored `scores*.json` in this folder still hold the earlier type-based rows; the SVF,
KallGraph and LLM rows are unaffected. Recall and precision in the paper's table are
found / observed and found / returned.

Correction to the signature check (unprototyped calls). The first check rejected every LLM target
at a call through a pointer declared without a prototype (`T (*f)()`, compiled as `T(...)`): 92
targets at three GPAC calls, 29 of them observed. `nsa/devirt/sig_check_noproto.py` restores them
(key `checked_noproto`, `results/devirt/noproto/`). GPAC scope, LLM: 260 found / 416 returned
(was 231 / 374); radare2 unchanged. The paper's table uses the corrected numbers. The rewrites were
made with the first check (one of the three calls, `src/utils/module.c:367`, would now be rewritten)
and were not rerun.

Enumeration limit lifted. The scoped brief let the LLM stop after 40 functions per call; 15 calls
hit it (9 in GPAC, 6 in radare2; `nsa/work/scoped/full/sites-*.json`). They were resolved again
with the same brief and no limit, on the same blind source copies, after the traces existed
(answers: `blind/scoped/subject-{c,b}/out/targets-full.json`). `nsa/devirt/sig_check.py` merges
them and applies the signature check (`results/devirt/nolimit/`). Scores at the traced sites:
GPAC LLM 531 found / 1,725 returned (capped: 260 / 416); radare2 LLM 836 / 1,033 (capped:
836 / 1,037). At the nine GPAC registry calls the LLM's sets equal KallGraph's. All 15 calls have
more than eight targets, so the rewrites are unaffected.

Why the KallGraph configuration misses the radare2 PDB defect (pdb.c:834). Variants under
`results/devirt/scoped/radare2-59a9dfb/`: `kg8xL` (large budget) and `kg8x2t` (third target removed
at pdb.c:823) do not report it; `kg8xgn5` (KallGraph targets, but the LLM's five targets at
pdb.c:812 `get_name`, where KallGraph names nine and the call is therefore not rewritten) does.
