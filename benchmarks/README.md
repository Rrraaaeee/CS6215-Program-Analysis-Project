# Null-pointer-dereference benchmarks (CWE-476)

Two sets of subjects with known null-pointer dereferences, for comparing static
analyzers against the neuro-symbolic analyzer.

## 1. Juliet CWE-476 (synthetic)

*Not used in the report and not included in this artifact; this section is kept only
to document the scripts `scripts/*juliet*`.*

Source: NIST SARD, Juliet Test Suite for C/C++ v1.3
(`https://samate.nist.gov/SARD/downloads/test-suites/2017-10-01-juliet-test-suite-for-c-cplusplus-v1-3.zip`).

- `juliet-cwe476/testcases/` — the unmodified `CWE476_NULL_Pointer_Dereference` directory.
- `juliet-cwe476/testcasesupport/` — headers and I/O helpers the cases include.
- `juliet-cwe476/cases.json`, `cases.csv` — index of the 270 C test cases (372 files; 66 cases span several files).

Ground truth: every case has a `<id>_bad()` function that contains the flaw and
`<id>_good()` functions that do not. `flaw_locations` gives the line after each
`/* FLAW */` or `/* POTENTIAL FLAW */` comment. Compile with `-DOMITGOOD` to keep
only the bad code, or `-DOMITBAD` to keep only the good code.

Example (Clang Static Analyzer, one file, bad code only):

    cd juliet-cwe476/testcases
    clang --analyze -Xclang -analyzer-checker=core.NullDereference \
          -Xclang -analyzer-output=text -I ../testcasesupport -DOMITGOOD \
          -o /dev/null CWE476_NULL_Pointer_Dereference__char_01.c

## 2. Real-world CVEs

Source: NVD entries tagged CWE-476 that reference a GitHub fix commit, for
JasPer, GPAC, radare2 and Vim (raw NVD responses in `realworld/nvd/`).

- `realworld/bugs.json`, `bugs.csv` — 57 entries (56 distinct CVEs): 40 GPAC, 7 JasPer, 6 radare2, 4 Vim.
- `realworld/repos/` — clones of the four projects (not committed; see below).

Each entry records `vulnerable_commit` (the parent of the fix, where the bug is
present), `fix_commit`, `patched_files` and `patched_functions` (taken from the
diff hunk headers), and the CVE description.

Ground truth: a tool finds a bug if it reports a null dereference at
`vulnerable_commit` in a patched function, and the report no longer applies at
`fix_commit`. Caveats:

- `patched_functions` comes from diff hunk headers and has not been checked by hand.
  The crash site can be in a different function from the one the fix changes.
- Six entries have fixes touching more than three source files, so their location
  is imprecise: `gpac-CVE-2025-60487`, `gpac-CVE-2026-134661`, `gpac-CVE-2026-134697`,
  `jasper-CVE-2016-10248`, `vim-CVE-2018-20786`, `vim-CVE-2022-0696`.
- Two GPAC CVEs share the fix commit `5e620eff3bea`.
- A few NVD descriptions say "invalid pointer dereference" or "segmentation
  violation" rather than null dereference; NVD still classifies them as CWE-476.

## Scripts (run from this directory)

| Script | Purpose |
|---|---|
| `scripts/fetch_subjects.sh` | Clone the four repositories into `realworld/repos/` |
| `scripts/checkout_bug.sh <bug-id>` | Check out a bug's vulnerable commit into `realworld/worktrees/<bug-id>` |
| `scripts/nvd_query.py <out-dir> <project>...` | Re-download the NVD CWE-476 records |
| `scripts/build_realworld_manifest.py .` | Rebuild `realworld/bugs.json` and `bugs.csv` |
| `scripts/build_juliet_manifest.py .` | Rebuild `juliet-cwe476/cases.json` and `cases.csv` |
