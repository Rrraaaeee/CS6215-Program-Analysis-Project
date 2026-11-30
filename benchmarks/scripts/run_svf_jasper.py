#!/usr/bin/env python3
"""Resolve JasPer's indirect calls with SVF (wpa -print-fp).

usage: run_svf_jasper.py TREE SVF OUT [--analyses ander,fspta]   (also accepted: steens, vfspta, type, ...)

  TREE  JasPer source tree, already ./configure'd (read-only; nothing is written there)
  SVF   SVF install: a dir containing bin/wpa, or a venv with pysvf installed
  OUT   output dir: <analysis>.json, <analysis>.per_module.json, run_info.json,
        and work/ (bitcode + raw wpa output)

Builds one module per app (libjasper + {jasper,imginfo,imgcmp,tmrdemo}.c), runs wpa on
each, and unions targets per call site (file, line, col).
"""
import argparse, glob, json, os, re, subprocess, sys, time

APPS = ["jasper", "imginfo", "imgcmp", "tmrdemo"]          # jiv.c needs OpenGL: skipped
SKIP = {"src/libjasper/jpg/jpg_dec.c", "src/libjasper/jpg/jpg_enc.c"}  # need libjpeg; the
# configured tree builds jpg_dummy.c instead (see src/libjasper/jpg/Makefile.am)
CFLAGS = ["-g", "-O0", "-DHAVE_CONFIG_H",
          "-Xclang", "-disable-O0-optnone", "-fno-discard-value-names",
          # 2016-era C that clang >= 16 rejects by default; downgrade to warnings
          "-Wno-error=implicit-function-declaration", "-Wno-error=implicit-int",
          "-Wno-error=incompatible-function-pointer-types", "-w"]


def sh(cmd, **kw):
    return subprocess.run(cmd, check=True, text=True, **kw)


def find_wpa(svf):
    pats = ["bin/wpa", "Release-build/bin/wpa",
            "lib/python*/site-packages/pysvf/SVF/Release-build/bin/wpa"]
    for p in pats:
        hits = glob.glob(os.path.join(svf, p))
        if hits:
            return hits[0]
    sys.exit(f"wpa not found under {svf}")


def build(tree, work, clang, llvm_link):
    bc = os.path.join(work, "bc")
    os.makedirs(bc, exist_ok=True)
    srcs = sorted(os.path.relpath(p, tree) for p in
                  glob.glob(os.path.join(tree, "src/libjasper/**/*.c"), recursive=True))
    srcs = [s for s in srcs if s not in SKIP] + [f"src/appl/{a}.c" for a in APPS]
    objs = {}
    for s in srcs:
        o = os.path.join(bc, s[:-2].replace("/", "_") + ".bc")
        sh([clang, "-c", "-emit-llvm", *CFLAGS, "-I", f"{tree}/src/libjasper/include",
            "-I", os.path.dirname(f"{tree}/{s}"), f"{tree}/{s}", "-o", o])
        objs[s] = o
    lib = [o for s, o in objs.items() if s.startswith("src/libjasper/")]
    mods = {}
    for a in APPS:
        mods[a] = os.path.join(work, f"libjasper+{a}.bc")
        sh([llvm_link, *lib, objs[f"src/appl/{a}.c"], "-o", mods[a]])
    return mods, len(lib)


LOC = re.compile(r'Location: CallICFGNode: (\{[^}]*\})')
FUN = re.compile(r'^CallSite: CallICFGNode\d+ \{fun: (.*?)\{ "ln"')


def parse(text, tree):
    """Parse the LAST 'Function Pointer Targets' section of wpa -print-fp output
    (-fspta prints the Andersen pre-analysis section first, then its own)."""
    text = text.rsplit("==================Function Pointer Targets==================", 1)[1]
    sites = []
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
                targets.append(l.strip())
        else:
            assert "!!!has no targets!!!" in block, block
        fl = loc.get("fl")
        sites.append({"file": os.path.relpath(os.path.realpath(fl), tree) if fl else None,
                      "line": loc.get("ln"), "col": loc.get("cl"),
                      "caller": caller, "targets": sorted(set(targets))})
    return sites


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("tree"); ap.add_argument("svf"); ap.add_argument("out")
    ap.add_argument("--analyses", default="ander,fspta")
    ap.add_argument("--clang", default="clang"); ap.add_argument("--llvm-link", default="llvm-link")
    a = ap.parse_args()
    tree, out = os.path.realpath(a.tree), os.path.abspath(a.out)
    work = os.path.join(out, "work")
    os.makedirs(work, exist_ok=True)
    wpa = find_wpa(a.svf)
    t0 = time.time()
    mods, nlib = build(tree, work, a.clang, a.llvm_link)
    info = {"wpa": wpa, "lib_files": nlib, "modules": sorted(mods),
            "build_seconds": round(time.time() - t0, 2), "wpa_seconds": {}, "commands": []}
    for an in a.analyses.split(","):
        merged, per_mod, secs = {}, {}, {}
        for name, bc in mods.items():
            cmd = [wpa, f"-{an}", "-print-fp", "-stat=false", bc]
            t = time.time()
            r = sh(cmd, capture_output=True)
            secs[name] = round(time.time() - t, 2)
            info["commands"].append(" ".join(cmd))
            with open(os.path.join(work, f"{name}.{an}.txt"), "w") as f:
                f.write(r.stdout)
            sites = parse(r.stdout, tree)
            per_mod[name] = sites
            for s in sites:
                k = (s["file"], s["line"], s["col"])
                e = merged.setdefault(k, {**s, "targets": set()})
                e["targets"] |= set(s["targets"])
        res = [{**e, "targets": sorted(e["targets"])} for _, e in
               sorted(merged.items(), key=lambda kv: (kv[0][0] or "", kv[0][1] or 0, kv[0][2] or 0))]
        json.dump(res, open(os.path.join(out, f"{an}.json"), "w"), indent=1)
        json.dump(per_mod, open(os.path.join(out, f"{an}.per_module.json"), "w"), indent=1)
        info["wpa_seconds"][an] = secs
        n = [len(e["targets"]) for e in res]
        print(f"{an}: {len(res)} sites; 0 targets: {n.count(0)}, 1: {n.count(1)}, "
              f">1: {sum(x > 1 for x in n)}; wpa time {sum(secs.values()):.1f}s over {len(mods)} modules")
    json.dump(info, open(os.path.join(out, "run_info.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
