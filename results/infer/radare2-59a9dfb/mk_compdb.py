#!/usr/bin/env python3
# cc.jsonl (wrapper log) -> compile_commands.json (snapshot TUs, last command per file)
# and compile_commands.capstone.json (downloaded capstone 4.0.2 TUs, not analysed).
import json, sys
log, out, out_cs = sys.argv[1:4]
last = {}
for l in open(log):
    e = json.loads(l); last[e["file"]] = e
snap = [e for f, e in sorted(last.items()) if "/shlr/capstone/" not in f]
cs = [e for f, e in sorted(last.items()) if "/shlr/capstone/" in f]
json.dump(snap, open(out, "w"), indent=1); json.dump(cs, open(out_cs, "w"), indent=1)
print(len(snap), "snapshot TUs;", len(cs), "capstone TUs")
