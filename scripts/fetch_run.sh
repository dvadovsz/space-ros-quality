#!/usr/bin/env bash
# Copyright 2026 PickNik Inc.
# SPDX-License-Identifier: Apache-2.0
#
# Fetch one space-ros/space-ros Docker build run into work/<run id>/: its metadata and its build
# results archive. Usage: scripts/fetch_run.sh <run id>   (needs gh and ./site)
#
# scripts/validate_run.py decides whether the run may be published. A release archive already
# kept under site/runs/<run id>/ is reused, because upstream artifacts expire, after 90 days by
# default.
set -euo pipefail

run_id="$1"
upstream=space-ros/space-ros
# The build results archives so far are under 1 MB compressed.
max_artifact_bytes=$((64 * 1024 * 1024))
[[ "$run_id" =~ ^[0-9]+$ ]] || { echo "Not a run id: $run_id" >&2; exit 1; }

work="work/$run_id"
rm -rf "$work"
mkdir -p "$work"
gh api "repos/$upstream/actions/runs/$run_id" --jq '{id, created_at, event, head_branch, head_sha,
  html_url, conclusion, path, head_repository: .head_repository.full_name}' > "$work/meta.json"
is_tag=false
branch=$(python3 -c "import json, sys; print(json.load(open(sys.argv[1]))['head_branch'])" \
  "$work/meta.json")
if [ "$branch" != main ] && gh api "repos/$upstream/git/ref/tags/$branch" > /dev/null 2>&1; then
  is_tag=true
fi
scripts/validate_run.py "$work/meta.json" "$is_tag"

kept=""
if [ -d "site/runs/$run_id" ]; then
  kept=$(find "site/runs/$run_id" -maxdepth 1 -type f -name 'build_results_*.tar.bz2' | head -1)
fi
if [ -n "$kept" ]; then
  cp "$kept" "$work/"
  exit 0
fi

# Exactly one build results artifact, still available and of a sane size, before downloading it.
artifacts=$(gh api "repos/$upstream/actions/runs/$run_id/artifacts" \
  --jq '[.artifacts[] | select(.name | startswith("build_results_"))]
        | map({name, size: .size_in_bytes, expired})')
python3 - "$artifacts" "$max_artifact_bytes" <<'EOF'
import json, sys
artifacts, limit = json.loads(sys.argv[1]), int(sys.argv[2])
if len(artifacts) != 1:
    sys.exit(f'Expected one build results artifact, found {len(artifacts)}')
if artifacts[0]['expired'] or artifacts[0]['size'] > limit:
    sys.exit(f'The build results artifact is expired or larger than {limit} bytes')
EOF
gh run download "$run_id" -R "$upstream" --pattern 'build_results_*' -D "$work/artifact"
# gh run download puts each artifact in a directory named after it, so match files only.
archive=$(find "$work/artifact" -type f -name 'build_results_*.tar.bz2' | head -1)
[ -n "$archive" ] || { echo "No build results archive in run $run_id" >&2; exit 1; }
[ "$(stat -c %s "$archive")" -le "$max_artifact_bytes" ] \
  || { echo "The archive is larger than $max_artifact_bytes bytes" >&2; exit 1; }
mv "$archive" "$work/"
rm -rf "$work/artifact"
