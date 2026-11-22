#!/bin/bash
# Download the latest self-tested Windows zip from the "<branch>-build" release into /mnt/user-data/outputs,
# so Claude can hand it to the PI (chat card + device_commit_files into his folder) without a GitHub sign-in.
#   tools/fetch_build.sh [branch]      prints: <zip path> <commit> <bytes>
set -euo pipefail
branch="${1:-nightly}"
repo="jungyeopoh/ncdl-plot"
out=/mnt/user-data/outputs
mkdir -p "$out"
rel=$(gh api "repos/$repo/releases/tags/$branch-build")
id=$(echo "$rel" | python3 -c "import json,sys; a=json.load(sys.stdin)['assets']; print(a[0]['id'])")
name=$(echo "$rel" | python3 -c "import json,sys; a=json.load(sys.stdin)['assets']; print(a[0]['name'])")
sha=$(echo "$rel" | python3 -c "import json,sys; print(json.load(sys.stdin)['name'].split()[-1])")
gh api -H "Accept: application/octet-stream" "repos/$repo/releases/assets/$id" > "$out/$name"
python3 -c "import zipfile,sys; zipfile.ZipFile(sys.argv[1]).testzip()" "$out/$name"
echo "$out/$name $sha $(stat -c %s "$out/$name")"
