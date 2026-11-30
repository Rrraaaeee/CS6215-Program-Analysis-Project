#!/usr/bin/env python3
"""Symbolic indirect-call resolution baselines on LLVM IR (no LLM).

For every indirect call site in a C project this computes two target sets:
  flta   first-layer type analysis: address-taken functions whose signature
         equals the call's function type;
  field  one-layer struct-field analysis (the idea behind MLTA): functions
         stored anywhere into the same (struct type, field index) that the
         called pointer is loaded from; falls back to flta when the pointer is
         not loaded from a struct field.

Usage: resolve_types.py --src TREE --out FILE.json [--cflags "..."] DIR_OR_FILE...
Static functions are reported as name@file. Each .c file is compiled with `clang -S -emit-llvm -g -O0` (unoptimised IR keeps
the load/getelementptr shape the field analysis relies on).
"""
import argparse, json, os, re, subprocess, sys, tempfile, collections

ap = argparse.ArgumentParser()
ap.add_argument("--src", required=True)
ap.add_argument("--out", required=True)
ap.add_argument("--cflags", default="")
ap.add_argument("--compdb", help="compile_commands.json; analyse its translation units with their own flags")
ap.add_argument("--jobs", type=int, default=16)
ap.add_argument("paths", nargs="*")
args = ap.parse_args()
src = os.path.abspath(args.src)

ATTRS = re.compile(r"\b(noundef|signext|zeroext|nonnull|noalias|nocapture|readonly|writeonly|returned|inreg|"
                   r"captures\([^)]*\)|align \d+|dereferenceable(_or_null)?\(\d+\)|range\([^)]*\))\b")

def split_top(s):
    out, depth, cur = [], 0, ""
    for ch in s:
        if ch in "([{<": depth += 1
        elif ch in ")]}>": depth -= 1
        if ch == "," and depth == 0:
            out.append(cur.strip()); cur = ""
        else:
            cur += ch
    if cur.strip(): out.append(cur.strip())
    return out

def ty(arg):
    a = ATTRS.sub("", arg).strip()
    if a == "...": return a
    m = re.match(r"(\{.*\}|\[.*\]|<.*>|%?[\w.\"]+)(\s*\*)*", a)
    return m.group(1) if m else a

def match_paren(s, i):
    depth = 0
    for j in range(i, len(s)):
        if s[j] == "(": depth += 1
        elif s[j] == ")":
            depth -= 1
            if depth == 0: return j
    return -1

import shlex, concurrent.futures
jobs = []                                   # (source file, clang argv prefix, cwd)
if args.compdb:
    seen = set()
    for e in json.load(open(args.compdb)):
        f = os.path.normpath(os.path.join(e["directory"], e["file"]))
        if f in seen or not f.endswith(".c") or not f.startswith(src): continue
        seen.add(f)
        argv, keep, skip = e.get("arguments") or shlex.split(e["command"]), [], False
        for x in argv[1:]:
            if skip: skip = False; continue
            if x in ("-o", "-MF", "-MT", "-MQ"): skip = True; continue
            if x in ("-c", "-MD", "-MMD", "-MP") or x.startswith("-O") or os.path.normpath(os.path.join(e["directory"], x)) == f: continue
            keep.append(x)
        jobs.append((f, keep, e["directory"]))
else:
    files = []
    for p in args.paths:
        p = os.path.abspath(p)
        if os.path.isdir(p):
            for d, _, fs in os.walk(p):
                files += [os.path.join(d, f) for f in fs if f.endswith(".c")]
        else:
            files.append(p)
    jobs = [(f, [*args.cflags.split(), "-I", os.path.dirname(f)], os.path.dirname(f)) for f in sorted(files)]
jobs.sort()

defs = {}                                   # function name -> signature
addr_taken = set()
field_store = collections.defaultdict(set)  # (struct, index) -> functions
sites = []
tmp = tempfile.mkdtemp()

def emit(n):
    f, flags, cwd = jobs[n]
    ll = os.path.join(tmp, "%d.ll" % n)
    cmd = ["clang", "-S", "-emit-llvm", "-g", "-O0", "-w", "-Wno-error=implicit-function-declaration", "-Wno-error=int-conversion",
           "-Wno-error=incompatible-function-pointer-types", "-Wno-error=implicit-int", "-Wno-error=incompatible-pointer-types",
           *flags, f, "-o", ll]
    return n, subprocess.run(cmd, cwd=cwd, capture_output=True).returncode == 0

with concurrent.futures.ThreadPoolExecutor(args.jobs) as ex:
    compiled = dict(ex.map(emit, range(len(jobs))))
skipped = 0
for n, (f, _, _) in enumerate(jobs):
    ll = os.path.join(tmp, "%d.ll" % n)
    if not compiled[n]:
        skipped += 1; print("skip (does not compile):", os.path.relpath(f, src), file=sys.stderr); continue
    text = open(ll).read()
    lines = text.split("\n")
    rel = os.path.relpath(f, src)
    internal = set(re.findall(r"^define internal .*?@([\w.]+)\(", text, re.M))
    q = lambda name: name + "@" + rel if name in internal else name
    loc = {m.group(1): (int(m.group(2)), int(m.group(3) or 0))
           for m in re.finditer(r"^(!\d+) = !DILocation\(line: (\d+)(?:, column: (\d+))?", text, re.M)}
    # global initialisers: positions of function pointers inside %struct.T { ... }
    for l in lines:
        if not l.startswith("@") or "@" not in l[1:]: continue
        for m in re.finditer(r"@([\w.]+)", l.split("=", 1)[1]): addr_taken.add(q(m.group(1)))
        stack = []
        for m in re.finditer(r"(%struct\.[\w.]+) \{|\{|\}|,|ptr @([\w.]+)", l.split("=", 1)[1]):
            t = m.group(0)
            if t.endswith("{"): stack.append([m.group(1), 0])
            elif t == "}":
                if stack: stack.pop()
            elif t == ",":
                if stack: stack[-1][1] += 1
            elif stack and stack[-1][0]:
                field_store[(stack[-1][0], stack[-1][1])].add(q(m.group(2)))
    cur, vals = None, {}
    for l in lines:
        m = re.match(r"define .*?@([\w.]+)\(", l)
        if m:
            cur, vals = m.group(1), {}
            qcur = q(cur)
            i = l.index("@" + cur) + len(cur) + 1
            j = match_paren(l, i)
            ret = ty(re.sub(r"^define\s+((dso_local|internal|hidden|noundef|signext|zeroext|nonnull)\s+)*", "", l[:l.index("@" + cur)]))
            defs[qcur] = ret + "(" + ",".join(ty(a) for a in split_top(l[i + 1:j])) + ")"
            continue
        if cur is None: continue
        if l == "}": cur = None; continue
        m = re.match(r"\s+(%[\w.]+) = (.*)", l)
        body = m.group(2) if m else l.strip()
        if m:
            g = re.match(r"getelementptr (?:inbounds |nuw |nusw )*(%struct\.[\w.]+), ptr (%[\w.]+|@[\w.]+), i32 0, i32 (\d+)$", body.split(", !dbg")[0])
            if g: vals[m.group(1)] = ("gep", g.group(1), int(g.group(3)))
            g = re.match(r"load ptr, ptr (%[\w.]+)", body)
            if g: vals[m.group(1)] = ("load", g.group(1))
        g = re.match(r"store ptr @([\w.]+), ptr (%[\w.]+)", body)
        if g:
            addr_taken.add(q(g.group(1)))
            d = vals.get(g.group(2))
            if d and d[0] == "gep": field_store[(d[1], d[2])].add(q(g.group(1)))
        c = re.search(r"\b(?:call|invoke) (.*?)(%[\w.]+)\(", body)
        if c and not re.search(r"@[\w.]+\($", body[:c.end()]):
            j = match_paren(body, c.end() - 1)
            call_args = split_top(body[c.end():j])
            pre = ATTRS.sub("", re.sub(r"\b(tail|musttail|notail|fastcc|ccc)\b", "", c.group(1))).strip()
            fm = re.match(r"(.*?)\s*\((.*)\)$", pre)       # explicit function type (varargs)
            sig = (ty(fm.group(1)) + "(" + ",".join(ty(a) for a in split_top(fm.group(2))) + ")") if fm \
                else ty(pre) + "(" + ",".join(ty(a) for a in call_args) + ")"
            key = None
            d = vals.get(c.group(2))
            if d and d[0] == "load":
                d2 = vals.get(d[1])
                if d2 and d2[0] == "gep": key = (d2[1], d2[2])
            dbg = re.search(r"!dbg (!\d+)", body)
            line, col = loc.get(dbg.group(1), (0, 0)) if dbg else (0, 0)
            sites.append({"file": os.path.relpath(f, src), "line": line, "col": col, "caller": qcur, "sig": sig, "key": key})
        else:
            # the callee of a direct call is not a use of its address (it would match "ptr @f" when f returns a pointer)
            rest = re.sub(r"(\b(?:call|invoke) [^@]*?)@[\w.]+\(", r"\1(", body, count=1)
            for g in re.finditer(r"ptr (?:noundef )?@([\w.]+)", rest):   # function passed or stored as a value
                addr_taken.add(q(g.group(1)))

addr_taken &= set(defs)
for s in sites:
    s["flta"] = sorted(n for n in addr_taken if defs[n] == s["sig"])
    if s["key"]:
        s["field"] = sorted(n for n in field_store.get(tuple(s["key"]), ()) if n in defs)
        s["key"] = "%s#%d" % tuple(s["key"])
    if not s.get("field"):          # no typed store seen (e.g. anonymous initialiser): fall back, as MLTA does
        s["field"], s["field_fallback"] = s["flta"], True
json.dump({"translation_units": len(jobs) - skipped, "skipped": skipped, "functions": len(defs), "address_taken": len(addr_taken), "sites": sites}, open(args.out, "w"), indent=1)
print("functions %d, address-taken %d, indirect call sites %d" % (len(defs), len(addr_taken), len(sites)))
