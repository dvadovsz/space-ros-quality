#!/usr/bin/env bash
# Publish the report for one space-ros/space-ros Docker build run into site/runs/<run id>/.
# Usage: scripts/publish_run.sh <run id>   (needs gh, the report command on PATH, and ./site)
set -euo pipefail

run_id="$1"
upstream="${UPSTREAM:-space-ros/space-ros}"
[[ "$run_id" =~ ^[0-9]+$ ]] || { echo "Not a run id: $run_id" >&2; exit 1; }

work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
gh api "repos/$upstream/actions/runs/$run_id" \
  --jq '{id, created_at, event, head_branch, head_sha, html_url, conclusion}' > "$work/meta.json"
gh run download "$run_id" -R "$upstream" --pattern 'build_results_*' -D "$work/artifact"
# gh run download puts each artifact in a directory named after it, so match files only.
archive=$(find "$work/artifact" -type f -name 'build_results_*.tar.bz2' | head -1)
[ -n "$archive" ] || { echo "No build results archive in run $run_id" >&2; exit 1; }

# Compare with the newest published run older than this one.
mkdir -p site/runs
older=$(find site/runs -mindepth 1 -maxdepth 1 -type d -printf '%f\n' \
  | awk -v id="$run_id" '$1 < id' | sort -n | tail -1)
previous=()
[ -n "$older" ] && previous=(--previous "site/runs/$older/report.json")

out="site/runs/$run_id"
rm -rf "$out"
report "$archive" -o "$out" --known-issues known_issues.toml "${previous[@]}"
python3 -c "import json, sys; sys.exit(not json.load(open('$out/report.json'))['packages'])" \
  || { echo "The report for run $run_id has no packages" >&2; exit 1; }
cp "$work/meta.json" "$out/meta.json"
# Artifacts expire after 90 days. Keep the archive for release tags so their report can be rebuilt.
if python3 -c "import json, sys; m = json.load(open('$out/meta.json')); sys.exit(m['event'] != 'push' or m['head_branch'] == 'main')"; then
  cp "$archive" "$out/"
fi
