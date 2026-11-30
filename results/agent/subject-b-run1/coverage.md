# Coverage (scoped run)

Method: source reading and text search only. Nothing was built or executed.

## Examined in depth (every function read)
- `libr/bin/format/ne/ne.c` (all functions: `__get_target_os`, `__translate_perms`, `__read_nonnull_str_at`,
  `__func_name_from_ord`, `r_bin_ne_get_segments`, `__find_symbol_by_paddr`, `r_bin_ne_get_symbols`,
  `__resource_type_str`, `__free_resource_entry`, `__free_resource`, `__ne_get_resources`,
  `r_bin_ne_get_imports`, `r_bin_ne_get_entrypoints`, `r_bin_ne_get_relocs`, `__init`, `r_bin_ne_free`,
  `r_bin_ne_new_buf`)
- `libr/bin/p/bin_ne.c` (all functions: `check_buffer`, `load_buffer`, `destroy`, `header`, `info`,
  `entries`, `symbols`, `imports`, `sections`, `relocs`)
- `libr/core/canal.c` lines 1-6062, every function read once top to bottom.

## Skimmed
- `libr/bin/format/ne/ne.h`, `ne_specs.h`: not opened; struct layout inferred from use in ne.c.
- Callee/caller checks by targeted search only (not audited): `libr/util/list.c`, `libr/util/pj.c`,
  `libr/util/vector.c`, `libr/include/r_vector.h`, `libr/anal/block.c` (recurse_depth_first, switch case),
  `libr/anal/switch.c`, `libr/anal/function.c` (constructor), `libr/anal/jmptbl.c` (excerpt), `libr/anal/anal.c`
  (r_anal_use), `libr/flag/flag.c` (r_flag_rename), `libr/cons/cons.c`, `libr/core/cmd.c` (r_core_cmd_str),
  `libr/core/cmd_anal.c` (call sites), `libr/core/cbin.c` (entry flags), `libr/bin/bfile.c`, `libr/bin/bobj.c`,
  `libr/util/graph.c`, `libr/util/ubase64.c`, `libr/util/str_trim.c`, `libr/anal/data.c`, `shlr/sdb/src/sdb.c`.

## Looked at and not reported (guard found, or dereference outside the scoped units, or unverified)
- canal.c `r_core_callgraph` GML output: `pj_end`/`pj_string` called with NULL `pj` (lines 2567-2568); callees
  tolerate NULL (assertion warning only), no dereference.
- canal.c `function_rename`: `r_flag_rename` with a NULL flag item is rejected by the callee's check.
- canal.c `r_core_anal_address` line 286 (`r_io_map_get` result used unchecked): could not locate the callee
  definition by search, left unverified.
- canal.c `r_core_anal_search` line 3799 and `esilbreak_reg_write` line 4888 (`core->rasm->cur->name`): no
  evidence found that the current assembler plugin can be NULL; not reported.
- canal.c `r_core_anal_autoname_all_golang_fcns` line 505 (`section->name`): nullable in principle, plugins not
  enumerated; not reported.
- canal.c `r_core_anal_inflags`: NULL `glob` goes to callees that check; in-tree caller passes non-NULL.
- canal.c `r_core_print_bb_gml` (unchecked hash table), `fcn_list_table` (unchecked table), `r_core_anal_graph_to`
  (unchecked list/hash): dereference would be inside callees outside scope.
- ne.c `r_bin_ne_get_relocs`: NULL module/function name strings only flow into `%s` formatting; out-of-bounds
  indexing (`modref[rel.index - 1]`, `segment_entries[segnum - 1]`) and the dangling `bin->segments` after
  `r_bin_ne_get_entrypoints` frees the list are memory-safety issues but not NULL dereferences, so not listed.
- canal.c `r_core_anal_fcn_merge`: use of `f2` after delete (not a NULL dereference).

## Not reached
- No function of the scoped units was skipped. Depth was limited for the long printing functions in canal.c
  (`hint_node_print`, `print_hint_h_format`, `core_anal_graph_construct_edges`, `r_core_anal_callgraph`,
  `r_core_anal_search`, `r_core_anal_search_xrefs`, `r_core_search_value_in_range`): read once, callees not traced.
- The rest of the source tree is out of scope for this run and was not audited.
