#!/usr/bin/env python3
"""Score resolvers against a call-target ground truth.
usage: score_targets.py GT.json NAME=FILE.json:KEY ...   [--lenient]
GT entries: {"file","line","col","targets":[...]} (+ optional "overapprox_only", added with --lenient).
A target is `name` or `name@defining/file`; a plain name matches any file."""
import json, sys
lenient = "--lenient" in sys.argv
argv = [a for a in sys.argv[1:] if a != "--lenient"]
gt = json.load(open(argv[0]))
def norm(L):
    items = {(t.partition("@")[0], t.partition("@")[2] or None) for t in L}
    return {(n, f) for n, f in items if f or not any(m == n and g for m, g in items)}   # drop plain twin of a qualified name
def match(R, G):
    G, tp = set(G), 0
    for n, f in sorted(R, key=lambda x: x[1] is None):
        hit = next((g for g in G if g[0] == n and (g[1] == f or f is None or g[1] is None)), None)
        if hit: G.discard(hit); tp += 1
    return tp
for spec in argv[1:]:
    name, rest = spec.split("=", 1); path, key = rest.rsplit(":", 1)
    d = json.load(open(path)); d = d["sites"] if isinstance(d, dict) else d
    idx = {(s["file"], s["line"], s["col"]): s for s in d}
    tp = fp = fn = exact = empty = size = 0
    for g in gt:
        G = norm(g["targets"] + (g.get("overapprox_only", []) if lenient else []))
        s = idx.get((g["file"], g["line"], g["col"]))
        R = norm(s.get(key) or []) if s else set()
        t = match(R, G); tp += t; fp += len(R) - t; fn += len(G) - t
        exact += (t == len(R) == len(G)); empty += (not R and bool(G)); size += len(R)
    print("%-10s exact %2d/%d  empty-but-nonempty-truth %2d  mean size %6.1f  P %.2f  R %.2f" %
          (name, exact, len(gt), empty, size / len(gt), tp / max(tp + fp, 1), tp / max(tp + fn, 1)))
