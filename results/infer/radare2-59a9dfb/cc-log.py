#!/usr/bin/env python3
# Compiler wrapper: append one compile_commands entry per "-c <file>.c" invocation, then exec clang.
import sys, os, json, fcntl
args = sys.argv[1:]
log = os.environ.get("CC_LOG")
if log and "-c" in args:
    srcs = [a for a in args if a.endswith((".c", ".cc", ".cpp")) and not a.startswith("-")]
    cwd = os.getcwd()
    with open(log, "a") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        for s in srcs:
            f.write(json.dumps({"directory": cwd, "file": os.path.normpath(os.path.join(cwd, s)),
                                "arguments": ["/usr/bin/clang"] + args}) + "\n")
os.execv("/usr/bin/clang", ["clang"] + args)
