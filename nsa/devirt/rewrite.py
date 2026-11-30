#!/usr/bin/env python3
"""Guarded source-level devirtualisation.

Rewrites each indirect call   (*X)(args)   into

    ((X) == t1 ? t1(args) : (X) == t2 ? t2(args) : (*X)(args))

for the targets t1, t2, ... that a resolver proposed for that call site. The
original indirect call stays as the last alternative, so the program's behaviour
is unchanged whatever the target list contains (X must be side-effect free; such
sites are skipped otherwise). The rewritten tree is meant for static analyzers.

Usage:
  rewrite.py --tree DIR --targets FILE.json --key NAME --out APPLIED.json
             (--cflags "..." | --compdb compile_commands.json) [--max-targets K]

--tree     copy of the project to rewrite IN PLACE (line/column numbers in the
           targets file must refer to its unmodified sources)
--targets  JSON list (or {"sites": [...]}) of {"file","line","col", NAME: [functions]}
--key      which field of each site holds the target list (e.g. field, flta, targets)
--max-targets  promote at most K targets per site; sites with more are left alone
A target is kept only if the rewritten file still compiles (a function that is
not visible at the call site cannot be named there); dropped targets are logged.
"""
import argparse, json, os, re, subprocess, collections, shlex

ap = argparse.ArgumentParser()
ap.add_argument("--tree", required=True); ap.add_argument("--targets", required=True)
ap.add_argument("--key", required=True); ap.add_argument("--out", required=True)
ap.add_argument("--cflags"); ap.add_argument("--compdb"); ap.add_argument("--max-targets", type=int, default=0)
ap.add_argument("--export", action="store_true", help="make targets that are static in another file, or not declared at the call site, nameable (see export() below)")
ap.add_argument("--assume", help="regex: at a site with targets matching it, keep only those targets and replace the fallback by abort(), i.e. analyse the variant of the program in which the pointer holds one of them (removes behaviours, adds none)")
a = ap.parse_args()
tree = os.path.abspath(a.tree)
data = json.load(open(a.targets))
sites = data["sites"] if isinstance(data, dict) else data

compdb = {}
if a.compdb:
    for e in json.load(open(a.compdb)):
        f = os.path.normpath(os.path.join(e["directory"], e["file"]))
        compdb[f] = (e["directory"], e.get("arguments") or shlex.split(e["command"]))

def compiles(path, orig_path=None):
    """Syntax-check `path`; with a compilation database, use the flags of orig_path."""
    if a.compdb:
        ent = compdb.get(orig_path or path)
        if not ent: return None, "no compile command"
        d, argv = ent
        cmd, skip = ["clang"], False
        for x in argv[1:]:
            if skip: skip = False; continue
            if x in ("-o", "-MF", "-MT", "-MQ"): skip = True; continue
            if x in ("-c", "-MD", "-MMD", "-MP") or os.path.normpath(os.path.join(d, x)) == (orig_path or path): continue
            cmd.append(x)
        cmd += ["-fsyntax-only", "-w", "-Wno-error", path]
    else:
        d = os.path.dirname(path)
        cmd = ["clang", "-fsyntax-only", "-w", "-Wno-error=implicit-function-declaration", "-Wno-error=int-conversion", "-Wno-error=incompatible-function-pointer-types", "-Wno-error=implicit-int",
               *shlex.split(a.cflags or ""), "-I", d, path]
    p = subprocess.run(cmd, cwd=d, capture_output=True, text=True)
    return p.returncode == 0, p.stderr

def match(s, i, o="(", c=")"):
    depth = 0
    while i < len(s):
        ch = s[i]
        if ch in "\"'":                       # skip string / char literals
            q = ch; i += 1
            while i < len(s) and s[i] != q: i += 2 if s[i] == "\\" else 1
        elif ch == o: depth += 1
        elif ch == c:
            depth -= 1
            if depth == 0: return i
        i += 1
    return -1

def parse_call(text, pos):
    """Return (end, X, args) for the call expression starting at text[pos]."""
    if text[pos] == "(":
        j = match(text, pos)
        inner = text[pos + 1:j].strip()
        x = inner[1:].strip() if inner.startswith("*") else inner
        k = j + 1
    else:
        k = pos
        while k < len(text):
            m = re.match(r"[A-Za-z_]\w*|->|\.", text[k:])
            if m: k += m.end()
            elif text[k] == "[": k = match(text, k, "[", "]") + 1
            else: break
        x = text[pos:k]
    while k < len(text) and text[k] in " \t\n": k += 1
    if k >= len(text) or text[k] != "(" or not x: return None
    e = match(text, k)
    if e < 0 or re.search(r"\+\+|--|[^=!<>]=[^=]|\(", x): return None
    return e + 1, x, text[k + 1:e]

# ---- --export: make targets nameable at the call site (linkage change only) ----
# A target that is static in another file, or defined in another file without a declaration
# visible at the call site, cannot be named there. With --export the rewriter
#   * drops `static`/`inline` from that function's definition (and prototypes) in its own file,
#     renaming it (file-locally) to NAME__dvN when other files define a function of the same name;
#   * prepends an `extern` prototype to the line that starts the calling function.
# No lines are added anywhere, so line numbers of reports stay comparable. Every modified file
# must still compile, otherwise the change is reverted and the target dropped.
def tu_files():
    if a.compdb: return sorted(p for p in compdb if p.startswith(tree + "/"))
    return sorted(os.path.join(dp, f) for dp, _, fs in os.walk(tree) for f in fs if f.endswith(".c"))

def skip_ws_comments(s, i):
    while i < len(s):
        if s[i].isspace(): i += 1
        elif s.startswith("/*", i): j = s.find("*/", i + 2); i = len(s) if j < 0 else j + 2
        elif s.startswith("//", i): j = s.find("\n", i); i = len(s) if j < 0 else j + 1
        else: break
    return i

DEF_RE = re.compile(r"^(?![\s#])(?!(?:typedef|return|else|do)\b)[^;{}=()\n]*?\b([A-Za-z_]\w*)\s*\(", re.M)
KEYWORDS = {"if", "while", "for", "switch", "sizeof", "return", "defined"}
_defs = None
def scan_file(p):
    """[(name, header_start, header_end)] for the function definitions in file p."""
    out = []
    try: s = open(p, errors="surrogateescape").read()
    except OSError: return out
    for m in DEF_RE.finditer(s):
        name = m.group(1)
        if name in KEYWORDS: continue
        pe = match(s, m.end() - 1)
        if pe < 0: continue
        k = skip_ws_comments(s, pe + 1)
        if k >= len(s) or s[k] != "{": continue
        hs = m.start()
        if m.start(1) == m.start():                 # GNU style: return type on the line before
            prev = s.rfind("\n", 0, max(m.start() - 1, 0)) + 1
            pl = s[prev:m.start()].strip()
            if pl and not pl.endswith((";", "}", "*/", "\\")) and not pl.startswith("#"): hs = prev
        out.append((name, hs, pe + 1))
    return out

def definitions():
    """name -> [(path, header_start, header_end)] for function definitions in the TUs."""
    global _defs
    if _defs is None:
        _defs = collections.defaultdict(list)
        for p in tu_files():
            for name, hs, he in scan_file(p): _defs[name].append((p, hs, he))
    return _defs

def rescan(p):
    """Refresh the definition index for a file whose text has changed."""
    for name in list(_defs):
        _defs[name] = [d for d in _defs[name] if d[0] != p]
    for name, hs, he in scan_file(p): _defs[name].append((p, hs, he))

STRIP_RE = re.compile(r"\b(?:static|inline|__inline__|__inline|R_IPI|R_API|GF_EXPORT)\b\s*")
exported = {}          # (name, def path) -> (call-site name, prototype) or (None, reason)
file_backup = {}       # def path -> original text (for files changed by exports)

def export(name, tf):
    defs = definitions().get(name, [])
    if tf: defs = [d for d in defs if os.path.relpath(d[0], tree) == tf]
    if len(defs) != 1: return None, "export: %d matching definitions" % len(defs)
    p, hs, he = defs[0]
    if (name, p) in exported: return exported[(name, p)]
    s = open(p, errors="surrogateescape").read()
    header = s[hs:he]
    pre = header[:header.find(name)]
    is_static = re.search(r"\bstatic\b", pre) is not None
    new = name
    if len(definitions()[name]) > 1: new = "%s__dv%d" % (name, len(exported))   # several files define NAME: use a unique name
    t2 = s
    if new != name:                                 # rename the file-local function, not fields
        t2 = re.sub(r"(?<![\w.>])%s\b" % re.escape(name), new, t2)
    if is_static:                                   # drop static/inline on its definition and prototypes
        lines = t2.split("\n")
        for i, l in enumerate(lines):
            if l[:1].strip() and re.search(r"\b%s\s*\(" % re.escape(new), l):
                lines[i] = re.sub(r"\b(?:static|inline|__inline__|__inline)\b\s*", "", l)
                if l.lstrip().startswith(new) and i > 0 and lines[i - 1][:1].strip():
                    lines[i - 1] = re.sub(r"\b(?:static|inline|__inline__|__inline)\b\s*", "", lines[i - 1])
        t2 = "\n".join(lines)
    proto = "extern " + STRIP_RE.sub("", " ".join(header.split())).replace(name + "(", new + "(", 1).replace(name + " (", new + " (", 1) + ";"
    if t2 != s:
        file_backup.setdefault(p, s)
        open(p, "w", errors="surrogateescape").write(t2)
        ok, err = compiles(p)
        if ok is not False:                          # files that #include the changed .c file must compile too
            base = os.path.basename(p)
            for q in tu_files():
                if q != p and re.search(r'#\s*include\s*[<"][^>"]*\b%s[>"]' % re.escape(base), open(q, errors="surrogateescape").read()):
                    ok2, _ = compiles(q)
                    if ok2 is False: ok = False; break
        if ok is False:
            open(p, "w", errors="surrogateescape").write(s)
            exported[(name, p)] = (None, "export: definition file does not compile after the change")
            return exported[(name, p)]
        rescan(p)
    exported[(name, p)] = (new, proto)
    return exported[(name, p)]

def caller_line(text, starts, site_line, caller):
    """Index of the line that starts the definition of `caller` before site_line, or None."""
    caller = (caller or "").partition("@")[0]
    if not caller: return None
    for i in range(site_line - 1, -1, -1):
        l = text[starts[i]:starts[i + 1] - 1] if i + 1 < len(starts) else text[starts[i]:]
        if l[:1].strip() and not l.startswith("#") and re.search(r"\b%s\s*\(" % re.escape(caller), l):
            if i > 0:
                pl = text[starts[i - 1]:starts[i] - 1]
                if l.lstrip().startswith(caller) and pl[:1].strip() and not pl.rstrip().endswith((";", "}", "*/")) and not pl.startswith("#"):
                    return i - 1
            return i
    return None

by_file = collections.defaultdict(list)
for s in sites: by_file[s["file"]].append(s)
log = []
for rel, ss in sorted(by_file.items()):
    path = os.path.join(tree, rel)
    orig = open(path, errors="surrogateescape").read()
    starts = [0]
    for l in orig.split("\n"): starts.append(starts[-1] + len(l) + 1)
    plan = []
    for s in ss:
        r = {"file": rel, "line": s["line"], "col": s["col"], "proposed": list(s.get(a.key) or []), "applied": [], "dropped": {}}
        log.append(r)
        if not s["line"] or s["line"] > len(starts) - 1: r["status"] = "no location"; continue
        try: pc = parse_call(orig, starts[s["line"] - 1] + max(s["col"], 1) - 1)
        except IndexError: pc = None
        if not pc: r["status"] = "unsupported call syntax"; continue
        if not r["proposed"]: r["status"] = "no targets"; continue
        if a.max_targets and len(r["proposed"]) > a.max_targets: r["status"] = "too many targets"; continue
        r["status"] = "rewritten"
        cl = caller_line(orig, starts, s["line"], s.get("caller")) if a.export else None
        r["protos"] = {}                         # call-site name -> prototype (prepended to line cl)
        for t in r["proposed"]:                 # name@file marks a static function of that file
            name, _, tf = t.partition("@")
            if tf and tf != rel:
                if not a.export: r["dropped"][t] = "static in another file"; continue
                if cl is None: r["dropped"][t] = "export: calling function not found"; continue
                new, proto = export(name, tf)
                if not new: r["dropped"][t] = proto; continue
                if new not in r["applied"]: r["applied"].append(new); r["protos"][new] = proto
            elif name not in r["applied"]: r["applied"].append(name)
        plan.append((starts[s["line"] - 1] + max(s["col"], 1) - 1, pc, r, cl))
    plan.sort(key=lambda t: -t[0])
    while True:
        edits = []                               # (position, replace_end, text)
        for pos, (end, x, args), r, cl in plan:
            if not r["applied"]: continue
            flat = " ".join(args.split())                      # copies stay on one line: line numbers are preserved
            sel = [t for t in r["applied"] if a.assume and re.search(a.assume, t)]
            if sel:
                r["assumed"] = sel
                alts = "".join("(%s) == %s ? %s(%s) : " % (x, t, t, flat) for t in sel)
                edits.append((pos, end, "(/*DEVIRT-ASSUME*/ " + alts + "(abort(), (*%s)(%s)))" % (x, flat)))
            else:
                alts = "".join("(%s) == %s ? %s(%s) : " % (x, t, t, flat) for t in r["applied"])
                edits.append((pos, end, "(/*DEVIRT*/ " + alts + "(*%s)(%s))" % (x, args)))
        protos = collections.defaultdict(list)
        for pos, pc, r, cl in plan:
            for t in r["applied"]:
                pr = r["protos"].get(t)
                if pr and pr not in protos[cl]: protos[cl].append(pr)
        for cl, prs in protos.items(): edits.append((starts[cl], starts[cl], "/*DEVIRT-EXPORT*/ " + " ".join(prs) + " "))
        text = orig
        for pos, end, rep in sorted(edits, key=lambda e: -e[0]): text = text[:pos] + rep + text[end:]
        tmp = path + ".devirt.c"
        open(tmp, "w", errors="surrogateescape").write(text)
        ok, err = compiles(tmp, path)
        os.remove(tmp)
        if ok or ok is None: break
        if os.environ.get("DEVIRT_DEBUG"): print("compile error in", rel, ":", next((l for l in err.split("\n") if " error: " in l), "")[-300:])
        bad = set(re.findall(r"undeclared (?:identifier|function) '(\w+)'", err))
        bad_lines = {int(n) for n in re.findall(r"\.devirt\.c:(\d+):\d+: error", err)}
        first = next((l for l in err.split("\n") if " error: " in l), "")[-160:]
        hit = False
        for _, _, r, cl in plan:                 # undeclared target: export it (prototype only) or drop it
            for t in list(r["applied"]):
                if t not in bad: continue
                if a.export and cl is not None and t not in r["protos"]:
                    new, proto = export(t, None)
                    if new == t: r["protos"][t] = proto; hit = True; continue
                r["applied"].remove(t); r["dropped"][t] = "not visible at call site"; hit = True
        if not hit and protos:                   # a prototype line does not compile: drop those exports
            for _, _, r, cl in plan:
                if cl is not None and (cl + 1) in bad_lines:
                    for t in [t for t in r["applied"] if t in r["protos"]]:
                        r["applied"].remove(t); r["dropped"][t] = "export: prototype does not compile"; hit = True
        if not hit:                     # some other error: drop the sites on the offending lines, retry
            for pos, (end, x, args), r, cl in plan:
                l0 = orig.count("\n", 0, pos) + 1; l1 = orig.count("\n", 0, end) + 1
                if r["applied"] and any(l0 <= n <= l1 for n in bad_lines):
                    for t in r["applied"]: r["dropped"][t] = "rewrite does not compile"
                    r["applied"] = []; r["status"] = "compile error"; r["error"] = first; hit = True
        if not hit:                     # error not attributable to a site: give up on this file
            for _, _, r, cl in plan:
                if r["applied"]:
                    for t in r["applied"]: r["dropped"][t] = "rewrite does not compile"
                    r["applied"] = []; r["status"] = "compile error"; r["error"] = first
            text = orig; break
    for _, _, r, cl in plan:
        if r["status"] == "rewritten" and not r["applied"]: r["status"] = "no visible target"
        r["exported"] = sorted(t for t in r["applied"] if t in r["protos"]); del r["protos"]
    if text != orig: open(path, "w", errors="surrogateescape").write(text)

json.dump(log, open(a.out, "w"), indent=1)
c = collections.Counter(r["status"] for r in log)
print(dict(c), "| targets applied:", sum(len(r["applied"]) for r in log), "dropped:", sum(len(r["dropped"]) for r in log),
      "| exported:", sum(len(r.get("exported", [])) for r in log), "definition files changed:", len(file_backup))
