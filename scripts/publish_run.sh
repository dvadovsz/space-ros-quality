#!/usr/bin/env bash
# Publish the report for one space-ros/space-ros Docker build run into site/runs/<run id>/.
# Usage: scripts/publish_run.sh <run id>   (needs gh, the report command on PATH, and ./site)
# Only successful Docker build runs from the upstream repository's schedule or its pushes to main
# and tags are published. Set FORCE=1 to also accept a run that did not succeed.
set -euo pipefail

run_id="$1"
upstream="${UPSTREAM:-space-ros/space-ros}"
[[ "$run_id" =~ ^[0-9]+$ ]] || { echo "Not a run id: $run_id" >&2; exit 1; }

work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
gh api "repos/$upstream/actions/runs/$run_id" --jq '{id, created_at, event, head_branch, head_sha,
  html_url, conclusion, path, head_repository: .head_repository.full_name}' > "$work/meta.json"
UPSTREAM="$upstream" FORCE="${FORCE:-}" python3 - "$work/meta.json" <<'EOF'
import json, os, sys
meta = json.load(open(sys.argv[1]))
problems = []
if meta['path'] != '.github/workflows/docker-build.yaml':
    problems.append(f"workflow is {meta['path']}")
if meta['head_repository'] != os.environ['UPSTREAM']:
    problems.append(f"code comes from {meta['head_repository']}")
if meta['event'] not in ('schedule', 'push'):
    problems.append(f"event is {meta['event']}")
if meta['conclusion'] != 'success' and not os.environ['FORCE']:
    problems.append(f"conclusion is {meta['conclusion']}")
if problems:
    sys.exit(f"Not publishing run {meta['id']}: " + ', '.join(problems))
# Docker build runs on pushes to main and to tags, so any other push is a release tag.
meta['release'] = meta['event'] == 'push' and meta['head_branch'] != 'main'
json.dump(meta, open(sys.argv[1], 'w'))
EOF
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
# The archive is untrusted input, so parse it without the GitHub token in the environment.
site_url="${SITE_URL:-https://dvadovsz.github.io/space-ros-quality}"
repo="${GITHUB_REPOSITORY:-dvadovsz/space-ros-quality}"
env -u GH_TOKEN -u GITHUB_TOKEN report "$archive" -o "$out" \
  --known-issues known_issues.toml --rule-docs rule_docs.toml \
  --tool-order ament_copyright,Cobra,cpplint,uncrustify,cppcheck \
  --report-url "$site_url/runs/$run_id/" \
  --known-issues-url "https://github.com/$repo/edit/main/known_issues.toml" \
  --rerun-url "https://github.com/$repo/actions/workflows/report.yml" \
  "${previous[@]}"
python3 -c "import json, sys; r = json.load(open('$out/report.json')); sys.exit(not r['tools'] or not r['packages'])" \
  || { echo "The report for run $run_id has no analyzer output" >&2; exit 1; }
cp "$work/meta.json" "$out/meta.json"
# Artifacts expire after 90 days. Keep the archive for release tags so their report can be rebuilt.
if python3 -c "import json, sys; sys.exit(not json.load(open('$out/meta.json'))['release'])"; then
  cp "$archive" "$out/"
fi
