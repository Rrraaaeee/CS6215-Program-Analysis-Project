# Known CVEs of bug types other than CWE-476 (GPAC 24c0988)

Selection (`benchmarks/scripts/nvd_query_all.py`, `build_othertypes_manifest.py`;
output `benchmarks/realworld/bugs-other-types.json`): all NVD entries of the three
projects with a fix commit in the project repository, of a CWE type for which the
stored Pulse runs have an issue type (CWE-416/825 use after free, CWE-415 double
free, CWE-401/772 memory leak, CWE-908/457/824/909 uninitialised read), present at
the evaluated snapshot by the same rule as the 28 (fix not an ancestor, fix diff
applies). JasPer: 3 candidates, none present. radare2: 15, none present.
GPAC: 96 candidates, 19 distinct CVEs present (4 leak, 6 double free, 7 use after
free, 2 uninitialised read). Buffer overflows and other types are excluded: the
stored runs have no checker for them.

Detection rule (fixed before reading the reports): a run detects a CVE if it
reports an issue of the CVE's type in a function the fix patches, on the object
the fix protects. `nsa/devirt/score_other_types.py` shortlists reports of the
matching type in the patched files (`shortlist.json`); every hit inside a patched
function was read against the fix diff by hand. No new analyzer run was made.

| CVE | type | function | baseline default | baseline large | whole-project struct-field rewrite default | large | scoped variants (field/KG/LLM, with and without export) |
|---|---|---|---|---|---|---|---|
| CVE-2021-33366 | leak | gf_isom_oinf_read_entry (`op`, line 3375) | detected | detected | lost | detected | lost in all six |
| CVE-2021-33361 | leak | afra_box_read (`ae`, lines 380-392) | detected | detected | lost | detected | lost in all six |
| CVE-2021-33365 | leak | gf_isom_get_root_od (`od`/`iod`, line 697) | detected | detected | detected | detected | detected in all six |
| CVE-2021-33363 | leak | infe_box_read | missed | missed | missed | missed | missed |
| CVE-2026-130797 | uninitialised read | xmt_parse_element (`info`, line 1505) | missed | detected | missed | missed | file outside the scope |
| CVE-2025-71471 | uninitialised read | stbl_* | missed | missed | missed | missed | missed |
| 7 use-after-free and 6 double-free CVEs | | | missed | missed | missed | missed | missed (where the file is in scope) |

Reruns of the unrewritten copy (whole project and scope, default budget) give the
same detections. Large-budget noise was not measured. In the scoped variants the
two lost functions have no report of any type; the call sites in
`src/utils/bitstream.c` are not rewritten in five of the six variants, so the loss
is not explained by rewritten bitstream calls.
