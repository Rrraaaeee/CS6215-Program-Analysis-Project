#!/usr/bin/env python3
"""Turn `make -n -B -w` output into compile_commands.json. Usage: mk_compdb.py dryrun.log out.json"""
import json, re, shlex, sys
stack, out = [], []
for line in open(sys.argv[1]):
    m = re.match(r"make(\[\d+\])?: Entering directory '(.*)'", line)
    if m: stack.append(m.group(2)); continue
    if re.match(r"make(\[\d+\])?: Leaving directory", line): stack.pop(); continue
    if line.startswith('clang ') and ' -c ' in line:
        args = shlex.split(line)
        src = [a for a in args if a.endswith(('.c', '.cpp'))][-1]
        out.append({"directory": stack[-1], "arguments": args, "file": src})
json.dump(out, open(sys.argv[2], 'w'), indent=1)
print(len(out), "entries")
