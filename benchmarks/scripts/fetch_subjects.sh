#!/usr/bin/env bash
# Clone the three real-world subject repositories (blobless, full history).
# Usage: scripts/fetch_subjects.sh   (run from the benchmarks directory)
set -euo pipefail
mkdir -p realworld/repos
while read -r name url; do
    [ -d "realworld/repos/$name" ] || git clone --filter=blob:none "$url" "realworld/repos/$name"
done <<'LIST'
jasper  https://github.com/jasper-software/jasper.git
gpac    https://github.com/gpac/gpac.git
radare2 https://github.com/radareorg/radare2.git
LIST
