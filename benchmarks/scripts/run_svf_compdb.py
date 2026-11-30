#!/usr/bin/env python3
"""Resolve a C project's indirect calls with SVF (wpa -ander|-fspta -print-fp), driven by a
compilation database.

usage: run_svf_compdb.py TREE COMPDB SVF OUT [--name NAME] [--include GLOB ...]
                         [--exclude GLOB ...] [--analysis ander|fspta] [--jobs 16]
                         [--steps compile,link,wpa,parse] [--timeout 5400] [--mem-gb 150]

  TREE    source tree, already configured and built (read-only; nothing is written there)
  COMPDB  compile_commands.json of that build (entries with directory/file/arguments)
  SVF     SVF install: a dir containing bin/wpa, or a venv with pysvf installed
  OUT     output dir: <analysis>.json, run_info.json and work/ (bitcode + raw wpa output)

  --include / --exclude  fnmatch patterns over unit paths relative to TREE ('*' also matches
          '/'). A unit goes into the whole-program module if it matches an --include pattern
          (default: every unit) and no --exclude pattern. --exclude is the list of units to
          leave out of the link (duplicate external definitions, other programs' main, ...).

Steps:
  compile  every translation unit of COMPDB -> OUT/work/bc/<relative path>.bc with its own
           flags plus EXTRA (dependency-file and link-only flags removed).
  link     one whole-program module OUT/work/NAME.bc from the selected units. The script
           aborts if any duplicate strong external definition remains (work/conflicts.json).
  wpa      wpa -<analysis> -print-fp -stat=false NAME.bc, under /usr/bin/time -v, killed after
           --timeout seconds or when its RSS exceeds --mem-gb.
  parse    "Function Pointer Targets" section of the wpa output -> <analysis>.json.
           Internal-linkage targets are written name@path/of/translation/unit.c (see parse()).
"""
import argparse, collections, fnmatch, glob, json, os, re, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor

EXTRA = ["-g", "-O0", "-Xclang", "-disable-O0-optnone", "-fno-discard-value-names", "-w"]
STRIP = {"-MD", "-MMD", "-MP", "-pie", "-c"}
STRIP_WITH_ARG = {"-o", "-MF", "-MT", "-MQ"}


def find_wpa(svf):
    pats = ["bin/wpa", "Release-build/bin/wpa",
            "lib/python*/site-packages/pysvf/SVF/Release-build/bin/wpa"]
    for p in pats:
        hits = glob.glob(os.path.join(svf, p))
        if hits:
            return hits[0]
    sys.exit(f"wpa not found under {svf}")


def rel(tree, path, cwd=None):
    if cwd and not os.path.isabs(path):
        path = os.path.join(cwd, path)
    return os.path.relpath(os.path.realpath(path), tree)


def bc_path(work, src):
    return os.path.join(work, "bc", os.path.splitext(src)[0] + ".bc")


def compile_all(tree, compdb, work, jobs):
    units = {}

    def one(e):
        src = rel(tree, e["file"], e["directory"])
        out = bc_path(work, src)
        os.makedirs(os.path.dirname(out), exist_ok=True)
        args, it = [], iter(e["arguments"][1:])
        for a in it:
            if a in STRIP_WITH_ARG:
                next(it)
            elif a in STRIP or a.startswith("-L") or a.endswith(".c"):
                continue
            else:
                args.append(a)
        cmd = [e["arguments"][0], "-c", "-emit-llvm", *args, *EXTRA,
               os.path.join(tree, src), "-o", out]
        r = subprocess.run(cmd, cwd=e["directory"], text=True, capture_output=True)
        return src, out, r.returncode, r.stderr

    failed = []
    with ThreadPoolExecutor(jobs) as ex:
        for src, out, rc, err in ex.map(one, compdb):
            if rc:
                failed.append(src)
                sys.stderr.write(f"FAILED {src}\n{err[-2000:]}\n")
            else:
                units[src] = out
    return units, failed


def symbols(units, nm, jobs):
    """{unit: [(type letter, name)]} for defined symbols, from llvm-nm."""
    def one(kv):
        src, bc = kv
        r = subprocess.run([nm, "--defined-only", bc], text=True, capture_output=True, check=True)
        return src, [tuple(l.split()[-2:]) for l in r.stdout.splitlines() if l.strip()]
    with ThreadPoolExecutor(jobs) as ex:
        return dict(ex.map(one, units.items()))


def conflicts(syms):
    """strong external definitions (T/D/B/R..., not weak/common/local) defined by >1 unit"""
    where = collections.defaultdict(list)
    for src, lst in syms.items():
        for t, name in lst:
            if t.isupper() and t not in "WVCU":
                where[name].append(src)
    return {n: sorted(s) for n, s in where.items() if len(s) > 1}


def select(units, include, exclude):
    hit = lambda s, pats: any(fnmatch.fnmatchcase(s, p) for p in pats)
    chosen = {s: o for s, o in units.items() if hit(s, include) and not hit(s, exclude)}
    excluded = sorted(s for s in units if hit(s, include) and hit(s, exclude))
    not_included = sorted(s for s in units if not hit(s, include))
    return chosen, excluded, not_included


def link(chosen, work, name, llvm_link, nm, jobs):
    syms = symbols(chosen, nm, jobs)
    dup = conflicts(syms)
    json.dump(dup, open(os.path.join(work, "conflicts.json"), "w"), indent=1, sort_keys=True)
    if dup:
        pairs = collections.Counter(tuple(v) for v in dup.values())
        for p, n in pairs.most_common():
            sys.stderr.write(f"{n:5d} duplicate external definitions: {' | '.join(p)}\n")
        sys.exit("duplicate external definitions remain; extend --exclude (work/conflicts.json)")
    mod = os.path.join(work, name + ".bc")
    lst = os.path.join(work, name + ".units.txt")
    with open(lst, "w") as f:
        f.write("".join(chosen[s] + "\n" for s in sorted(chosen)))
    subprocess.run([llvm_link, "-o", mod, "@" + lst], check=True)
    return mod


def run_wpa(wpa, analysis, mod, raw, timeout, mem_gb):
    """Run wpa under /usr/bin/time -v; kill on wall-clock or RSS limit."""
    out, err = raw, raw[:-4] + ".stderr.txt"
    cmd = [wpa, "-" + analysis, "-print-fp", "-stat=false", mod]
    t0 = time.time()
    status = "finished"
    with open(out, "w") as fo, open(err, "w") as fe:
        p = subprocess.Popen(["/usr/bin/time", "-v", *cmd], stdout=fo, stderr=fe)
        peak = 0
        while p.poll() is None:
            time.sleep(5)
            rss = 0
            try:    # RSS of the wpa child of /usr/bin/time
                kids = subprocess.run(["pgrep", "-P", str(p.pid)], text=True,
                                      capture_output=True).stdout.split()
                for k in kids:
                    for l in open(f"/proc/{k}/status"):
                        if l.startswith("VmRSS:"):
                            rss += int(l.split()[1])
            except OSError:
                pass
            peak = max(peak, rss)
            over_t, over_m = time.time() - t0 > timeout, rss > mem_gb * 1024 * 1024
            if over_t or over_m:
                status = "killed: wall-time limit" if over_t else "killed: memory limit"
                subprocess.run(["pkill", "-KILL", "-P", str(p.pid)])
                p.wait()
                break
    secs = time.time() - t0
    m = re.search(r"Maximum resident set size \(kbytes\): (\d+)", open(err).read())
    return {"command": " ".join(cmd), "status": status, "exit_code": p.returncode,
            "wall_seconds": round(secs, 1),
            "limits": {"timeout_seconds": timeout, "mem_gb": mem_gb},
            "peak_rss_kb": int(m.group(1)) if m else peak,
            "peak_rss_source": "/usr/bin/time -v" if m else "polled VmRSS (5 s interval)"}


LOC = re.compile(r'Location: CallICFGNode: (\{[^}]*\})')
FUN = re.compile(r'^CallSite: CallICFGNode\d+ \{fun: (.*?)\{ "ln"')


def function_table(mod, llvm_dis, tree, work):
    """{IR function name: (is_internal, translation unit relative to tree)} from the module.

    llvm-link renames colliding internal functions to name.N; the IR name is what wpa prints.
    The translation unit is the file of the DICompileUnit that the function's DISubprogram
    belongs to, i.e. the .c file that was compiled, also for a static function whose source
    text is in a header or an included .inc/.c file."""
    ll = os.path.join(work, os.path.basename(mod)[:-3] + ".ll")
    subprocess.run([llvm_dis, mod, "-o", ll], check=True)
    files, cus, subs, funcs = {}, {}, {}, {}
    rf = re.compile(r'^(!\d+) = !DIFile\(filename: "([^"]*)", directory: "([^"]*)"')
    rc = re.compile(r'^(!\d+) = distinct !DICompileUnit\(.*?file: (!\d+)')
    rs = re.compile(r'^(!\d+) = distinct !DISubprogram\(.*?unit: (!\d+)')
    rd = re.compile(r'^define (.*?)@("[^"]+"|[\w.$-]+)\(')
    rdbg = re.compile(r'\) .*?!dbg (!\d+)')
    with open(ll, errors="replace") as f:
        for l in f:
            if l.startswith("define "):
                m = rd.match(l)
                d = re.search(r'!dbg (!\d+)', l)
                q = m.group(1).split()
                funcs[m.group(2).strip('"')] = ("internal" in q or "private" in q,
                                                d.group(1) if d else None)
            elif l.startswith("!"):
                m = rf.match(l)
                if m:
                    files[m.group(1)] = os.path.join(m.group(3), m.group(2))
                    continue
                m = rc.match(l)
                if m:
                    cus[m.group(1)] = m.group(2)
                    continue
                m = rs.match(l)
                if m:
                    subs[m.group(1)] = m.group(2)
    table = {}
    for name, (internal, dbg) in funcs.items():
        fl = files.get(cus.get(subs.get(dbg)))
        table[name] = (internal, rel(tree, fl) if fl else None)
    os.remove(ll)
    return table


def parse(text, tree, table):
    """Parse the LAST 'Function Pointer Targets' section of wpa -print-fp output."""
    text = text.rsplit("==================Function Pointer Targets==================", 1)[1]

    def qualify(t):
        internal, fl = table.get(t, (False, None))
        if not internal:
            return t
        base = re.sub(r"\.\d+$", "", t)          # undo llvm-link's rename of colliding statics
        return f"{base}@{fl}" if fl else t

    def plain(t):                                # caller: plain source name, as in the JasPer run
        return re.sub(r"\.\d+$", "", t) if table.get(t, (False, None))[0] else t

    sites = {}
    for block in text.split("\nNodeID: ")[1:]:
        lines = block.split("\n")
        caller = FUN.match(lines[1]).group(1)
        m = LOC.search(lines[2])
        loc = json.loads(m.group(1)) if m else {}
        targets = []
        if "with Targets:" in lines[2]:
            for l in lines[3:]:
                if not l.startswith("\t"):
                    break
                targets.append(qualify(l.strip()))
        else:
            assert "!!!has no targets!!!" in block, block
        fl = loc.get("fl")
        k = (rel(tree, fl) if fl else None, loc.get("ln"), loc.get("cl"), plain(caller))
        sites.setdefault(k, set()).update(targets)
    return [{"file": k[0], "line": k[1], "col": k[2], "caller": k[3], "targets": sorted(v)}
            for k, v in sorted(sites.items(), key=lambda kv: (kv[0][0] or "", kv[0][1] or 0,
                                                              kv[0][2] or 0, kv[0][3]))]


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("tree"); ap.add_argument("compdb"); ap.add_argument("svf"); ap.add_argument("out")
    ap.add_argument("--name", default="program", help="base name of the linked module")
    ap.add_argument("--include", nargs="*", default=["*"])
    ap.add_argument("--exclude", nargs="*", default=[])
    ap.add_argument("--analysis", default="ander", choices=["ander", "fspta"])
    ap.add_argument("--jobs", type=int, default=16)
    ap.add_argument("--steps", default="compile,link,wpa,parse")
    ap.add_argument("--timeout", type=int, default=90 * 60)
    ap.add_argument("--mem-gb", type=int, default=150)
    ap.add_argument("--llvm-bin", default="/usr/bin")
    a = ap.parse_args(argv)
    tree, out = os.path.realpath(a.tree), os.path.abspath(a.out)
    work = os.path.join(out, "work")
    os.makedirs(work, exist_ok=True)
    tool = lambda n: os.path.join(a.llvm_bin, n)
    steps = a.steps.split(",")
    info_path = os.path.join(out, "run_info.json")
    info = json.load(open(info_path)) if os.path.exists(info_path) else {}
    save = lambda: json.dump(info, open(info_path, "w"), indent=1)
    compdb = json.load(open(a.compdb))
    units = {s: bc_path(work, s) for s in (rel(tree, e["file"], e["directory"]) for e in compdb)}
    mod = os.path.join(work, a.name + ".bc")
    raw = os.path.join(work, f"{a.name}.{a.analysis}.txt")

    if "compile" in steps:
        t = time.time()
        units, failed = compile_all(tree, compdb, work, a.jobs)
        info.update(compile_seconds=round(time.time() - t, 1), compiled_units=len(units),
                    compile_failed=failed, extra_cflags=EXTRA, jobs=a.jobs)
        save()
        print(f"compile: {len(units)} ok, {len(failed)} failed, {info['compile_seconds']}s")
    if "link" in steps:
        t = time.time()
        units = {s: o for s, o in units.items() if os.path.exists(o)}
        chosen, excluded, not_included = select(units, a.include, a.exclude)
        mod = link(chosen, work, a.name, tool("llvm-link"), tool("llvm-nm"), a.jobs)
        info.update(link_seconds=round(time.time() - t, 1), module_units=len(chosen),
                    include=a.include, exclude=a.exclude,
                    dropped_units=excluded, not_in_module=not_included,
                    module_bytes=os.path.getsize(mod))
        save()
        print(f"link: {len(chosen)} units -> {mod}, {info['link_seconds']}s")
    key = "wpa" if a.analysis == "ander" else "wpa_" + a.analysis
    if "wpa" in steps:
        info[key] = run_wpa(find_wpa(a.svf), a.analysis, mod, raw, a.timeout, a.mem_gb)
        save()
        print("wpa:", info[key])
        if info[key]["status"] != "finished" or info[key]["exit_code"] != 0:
            sys.exit("wpa did not finish; no result file written")
    if "parse" in steps:
        table = function_table(mod, tool("llvm-dis"), tree, work)
        res = parse(open(raw).read(), tree, table)
        json.dump(res, open(os.path.join(out, a.analysis + ".json"), "w"), indent=1)
        n = [len(e["targets"]) for e in res]
        dist = {"0": n.count(0), "1": n.count(1), "2-8": sum(2 <= x <= 8 for x in n),
                "9-50": sum(9 <= x <= 50 for x in n), ">50": sum(x > 50 for x in n)}
        pre = "" if a.analysis == "ander" else a.analysis + "_"
        info.update({pre + "sites": len(res), pre + "target_set_sizes": dist})
        save()
        print(f"{a.analysis}: {len(res)} sites; {dist}")


if __name__ == "__main__":
    main()
