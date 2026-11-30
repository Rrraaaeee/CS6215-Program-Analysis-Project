#!/usr/bin/env python3
"""Score resolvers against targets observed in dynamic traces.
usage: score_dyn.py OBSERVED.json [--sites FILE.json] NAME=FILE.json:KEY ...
--sites restricts the scored sites to those listed in FILE (same site set for all resolvers).
OBSERVED: output of experiments/dyntrace/symbolize.py. The observed targets of a
site are a subset of its true targets, so:
  missed      observed (site, target) pairs the resolver does not return: certain errors
  covers      sites whose set contains every observed target
  equal       sites whose set equals the observed one
  unobserved  returned targets never observed: an upper bound on false targets
Only sites reached by the traces are scored."""
import json, sys
obs = json.load(open(sys.argv[1]))
args = sys.argv[2:]
if args and args[0] == "--sites":
    d = json.load(open(args[1])); d = d["sites"] if isinstance(d, dict) else d
    keep = {(x["file"], x["line"]) for x in d}
    obs = [o for o in obs if (o["file"], o["line"]) in keep]; args = args[2:]
# Targets are `name` or `name@defining/file`; a plain name matches any file (as in score_targets.py).
def norm(L):
    items = {(t.partition("@")[0], t.partition("@")[2] or None) for t in L}
    return {(n, f) for n, f in items if f or not any(m == n and g for m, g in items)}
def obs_names(L):
    # A function defined in an included file (.inc, .h) is compiled into several units and the
    # resolvers name it by unit; the trace names it by the included file. Match those by name only.
    return [t if t.partition("@")[2].endswith(".c") else t.partition("@")[0] for t in L]
def match(R, G):
    G, tp = set(G), 0
    for n, f in sorted(R, key=lambda x: x[1] is None):
        hit = next((g for g in G if g[0] == n and (g[1] == f or f is None or g[1] is None)), None)
        if hit: G.discard(hit); tp += 1
    return tp
rows = []
for spec in args:
    label, rest = spec.split("=", 1); path, key = rest.rsplit(":", 1)
    d = json.load(open(path)); d = d["sites"] if isinstance(d, dict) else d
    byline = {}
    for s in d: byline.setdefault((s["file"], s["line"]), []).append(s)
    n = pairs = hit = covers = equal = extra = size = empty = 0
    for o in obs:
        c = byline.get((o["file"], o["line"]))
        if not c: continue
        s = min(c, key=lambda s: abs(s["col"] - o["col"]))
        R = norm(s.get(key) or []); G = norm(obs_names(o["targets"])); t = match(R, G)
        n += 1; pairs += len(G); hit += t; covers += t == len(G); equal += t == len(G) == len(R)
        extra += len(R) - t; size += len(R); empty += not R
    rows.append({"resolver": label, "sites": n, "observed_pairs": pairs, "found": hit, "missed": pairs - hit,
                 "recall": round(hit / max(pairs, 1), 3), "covers": covers, "equal": equal, "no_answer": empty,
                 "returned": size, "unobserved": extra, "share_observed": round(hit / max(size, 1), 3)})
    r = rows[-1]
    print("%-12s sites %3d  observed pairs %4d  found %4d (recall %.2f)  covers %3d  equal %3d  no answer %3d  returned %6d  observed share %.2f"
          % (label, n, pairs, hit, r["recall"], covers, equal, empty, size, r["share_observed"]))
json.dump(rows, open(sys.argv[1].replace("observed", "scores"), "w"), indent=1)
