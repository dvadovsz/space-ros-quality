#!/usr/bin/env bash
# Copyright 2026 PickNik Inc.
# SPDX-License-Identifier: Apache-2.0
#
# Fetch one space-ros/space-ros Docker build run into work/<run id>/: its metadata and its build
# results archive. Usage: scripts/fetch_run.sh <run id>   (needs gh and ./site)
#
# Only successful Docker build runs from the upstream repository's schedule or its pushes to main
# and tags are fetched. A release archive already kept under site/runs/<run id>/ is reused, because
# upstream artifacts expire after 90 days.
set -euo pipefail

run_id="$1"
upstream=space-ros/space-ros
[[ "$run_id" =~ ^[0-9]+$ ]] || { echo "Not a run id: $run_id" >&2; exit 1; }

work="work/$run_id"
rm -rf "$work"
mkdir -p "$work"
gh api "repos/$upstream/actions/runs/$run_id" --jq '{id, created_at, event, head_branch, head_sha,
  html_url, conclusion, path, head_repository: .head_repository.full_name}' > "$work/meta.json"
UPSTREAM="$upstream" python3 - "$work/meta.json" <<'EOF'
import json, os, sys
meta = json.load(open(sys.argv[1]))
problems = []
if meta['path'] != '.github/workflows/docker-build.yaml':
    problems.append(f"workflow is {meta['path']}")
if meta['head_repository'] != os.environ['UPSTREAM']:
    problems.append(f"code comes from {meta['head_repository']}")
if meta['event'] not in ('schedule', 'push'):
    problems.append(f"event is {meta['event']}")
if meta['conclusion'] != 'success':
    problems.append(f"conclusion is {meta['conclusion']}")
if problems:
    sys.exit(f"Not publishing run {meta['id']}: " + ', '.join(problems))
# Docker build runs on pushes to main and to tags, so any other push is a release tag.
meta['release'] = meta['event'] == 'push' and meta['head_branch'] != 'main'
json.dump(meta, open(sys.argv[1], 'w'))
EOF

kept=""
if [ -d "site/runs/$run_id" ]; then
  kept=$(find "site/runs/$run_id" -maxdepth 1 -type f -name 'build_results_*.tar.bz2' | head -1)
fi
if [ -n "$kept" ]; then
  cp "$kept" "$work/"
else
  gh run download "$run_id" -R "$upstream" --pattern 'build_results_*' -D "$work/artifact"
  # gh run download puts each artifact in a directory named after it, so match files only.
  archive=$(find "$work/artifact" -type f -name 'build_results_*.tar.bz2' | head -1)
  [ -n "$archive" ] || { echo "No build results archive in run $run_id" >&2; exit 1; }
  mv "$archive" "$work/"
  rm -rf "$work/artifact"
fi
