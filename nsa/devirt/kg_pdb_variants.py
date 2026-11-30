#!/usr/bin/env python3
"""Target files for the test of why the KallGraph configuration misses the radare2 PDB defect.

Writes two copies of KallGraph's targets for radare2:
  OUT/kg-two-targets.json   third target removed at libr/bin/pdb/pdb.c:823 (get_index)
  OUT/kg-getname5.json      the LLM's five targets at libr/bin/pdb/pdb.c:812 (get_name),
                            where KallGraph names nine and the call is not rewritten
Run each with: EXPORT=1 nsa/devirt/run_scoped_variant.sh radare2-59a9dfb libr/bin/ NAME FILE kallgraph 8
(stored results: results/devirt/scoped/radare2-59a9dfb/{kg8x2t,kg8xgn5}; kg8xL is kg8x with LARGE_CAP=20m).

usage: kg_pdb_variants.py OUT_DIR
"""
import json, os, sys
out = sys.argv[1]; os.makedirs(out, exist_ok=True)
KG = "results/devirt/kallgraph/radare2/sites-with-kallgraph.json"
LLM = "results/devirt/nolimit/llm-targets-radare2.json"
def sites(d): return d["sites"] if isinstance(d, dict) else d
llm = {(s["file"], s["line"], s["col"]): s for s in sites(json.load(open(LLM)))}
d = json.load(open(KG))
for s in sites(d):
    if s["file"].endswith("pdb/pdb.c") and s["line"] == 823:
        s["kallgraph"] = [t for t in s["kallgraph"] if not t.startswith("get_onemethod_index")]
json.dump(d, open(os.path.join(out, "kg-two-targets.json"), "w"))
d = json.load(open(KG))
for s in sites(d):
    if s["file"].endswith("pdb/pdb.c") and s["line"] == 812:
        s["kallgraph"] = llm[(s["file"], s["line"], s["col"])]["checked"]
json.dump(d, open(os.path.join(out, "kg-getname5.json"), "w"))
print("wrote", out)
