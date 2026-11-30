#!/usr/bin/env bash
# Check out the vulnerable (pre-fix) version of one bug into realworld/worktrees/<bug-id>.
# Usage: scripts/checkout_bug.sh <bug-id>     e.g. jasper-CVE-2016-8690
set -euo pipefail
id="$1"
read -r project commit < <(python3 -c '
import json, sys
b = next(b for b in json.load(open("realworld/bugs.json")) if b["id"] == sys.argv[1])
print(b["project"], b["vulnerable_commit"])' "$id")
dest="realworld/worktrees/$id"
[ -d "$dest" ] || git -C "realworld/repos/$project" worktree add --detach "$PWD/$dest" "$commit"
echo "$dest @ $commit"
