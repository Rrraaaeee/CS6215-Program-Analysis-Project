#!/usr/bin/env python3
"""List null-dereference reports that fall in the ground-truth sink functions, and count
null reports / distinct functions. Run from ROOT. The detected / near-miss verdict
(same pointer or not) is made by reading the listed messages."""
import json, re, sys, os, collections
ROOT = os.getcwd()
WT = ROOT + '/benchmarks/realworld/worktrees/gpac-24c0988/'
gt = json.load(open(ROOT + '/benchmarks/realworld/ground-truth-gpac.json'))

def enclosing(path, line, cache={}):
    """Function containing path:line (GPAC style: body opens with '{' in column 0)."""
    if path not in cache:
        cache[path] = open(WT + path, errors='replace').read().split('\n')
    L = cache[path]
    i = min(line, len(L)) - 1
    while i > 0 and not L[i].startswith('{'):
        # K&R-style header: "type name(args) {" starting in column 0
        if re.match(r'^[A-Za-z_].*\)\s*\{\s*$', L[i]): i += 1; break
        i -= 1
    hdr = ' '.join(L[max(0, i - 6):i])
    m = re.findall(r'([A-Za-z_][A-Za-z0-9_]*)\s*\(', hdr)
    m = [x for x in m if x not in ('if', 'while', 'for', 'switch', 'defined', 'sizeof')]
    return m[-1] if m else '?'

def sinks():
    for b in gt['bugs']:
        yield b['cve'], b['file'], set([b['function']] + b.get('related_functions', []))

def pulse(name):
    rep = json.load(open(ROOT + '/results/infer/gpac-24c0988/' + name))
    nul = [r for r in rep if 'NULL' in r['bug_type']]
    print('== %s: %d reports, %d null reports in %d distinct functions; types %s' % (
        name, len(rep), len(nul), len({(r['file'], r['procedure']) for r in nul}),
        dict(collections.Counter(r['bug_type'] for r in nul))))
    for cve, f, fns in sinks():
        for r in nul:
            if r['procedure'] in fns:
                print('  %s | %s:%d %s %s | %s' % (cve, r['file'].split('gpac-24c0988/')[-1], r['line'],
                                                  r['procedure'], r['bug_type'], r['qualifier'][:260]))

def clangsa():
    txt = open(ROOT + '/results/clangsa/gpac-24c0988/report.txt').read()
    pat = re.compile(r'^(\S+?):(\d+):\d+: warning: (.*) \[(core\.NullDereference|core\.NonNullParamChecker)\]$', re.M)
    reps = {(m.group(1).split('gpac-24c0988/')[-1], int(m.group(2)), m.group(3), m.group(4)) for m in pat.finditer(txt)}
    fns = {(f, enclosing(f, l)) for f, l, _, _ in reps}
    print('== clangsa: %d warnings total, %d distinct null reports in %d distinct functions' % (
        len(set(re.findall(r'^\S+:\d+:\d+: warning: .*$', txt, re.M))), len(reps), len(fns)))
    for cve, f, sf in sinks():
        for rf, l, msg, chk in sorted(reps):
            if enclosing(rf, l) in sf:
                print('  %s | %s:%d %s | %s' % (cve, rf, l, enclosing(rf, l), msg))

for a in sys.argv[1:]:
    clangsa() if a == 'clangsa' else pulse(a)
