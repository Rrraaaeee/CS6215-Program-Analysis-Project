# The rewrites as patches

Each patch is the complete source rewrite of one configuration of Table 4: the indirect
calls with resolved targets are replaced by guarded direct calls (marked `/*DEVIRT*/`),
and, with export, the `static` callees they name are made visible. Applying a patch to the
original project gives exactly the code the analyzers were run on.

| Patch | Project and commit | Targets from |
|---|---|---|
| `jasper-kallgraph.patch` | JasPer `4549e056f82d182a51e30ab93c30aa5f9ce72b2f` | KallGraph |
| `jasper-llm.patch` | JasPer, same commit | LLM |
| `radare2-kallgraph.patch` | radare2 `59a9dfb60acf8b5c0312061cffd9693fc9526053` | KallGraph |
| `radare2-llm.patch` | radare2, same commit | LLM |
| `gpac-kallgraph.patch` | GPAC `24c0988016bfc3721f2775b1ca03af1bc2554e57` | KallGraph |
| `gpac-llm.patch` | GPAC, same commit | LLM |
| `gpac-logging-callback-only.patch` | GPAC, same commit | only the two calls of the logging callback (Section 4.2, point 3) |

Repositories: https://github.com/jasper-software/jasper, https://github.com/radareorg/radare2,
https://github.com/gpac/gpac.

Apply, for example:

    git clone https://github.com/radareorg/radare2 && cd radare2
    git checkout 59a9dfb60acf8b5c0312061cffd9693fc9526053
    git apply /path/to/artifact/patches/radare2-llm.patch

Every patch was checked with `git apply --check` against its commit. A patch rewrites every
call in the project for which the resolver gave at most eight visible targets; the analysis
of radare2 and GPAC then covers only the scope named in the report (`libr/bin/`, and
`src/isomedia/`, `src/utils/`, `src/odf/`, `src/media_tools/`). The rewritten code is meant
for analysis only, not for building a release. The patches are produced by
`nsa/devirt/rewrite.py` from the target files listed in the main README; the list of
rewritten calls per configuration is the `applied.json` of the corresponding run in
`results/devirt/`.
