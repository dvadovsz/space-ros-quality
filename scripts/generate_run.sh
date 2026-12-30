#!/usr/bin/env bash
# Copyright 2026 PickNik Inc.
# SPDX-License-Identifier: Apache-2.0
#
# Generate the report for one fetched run, from work/<run id>/ into site/runs/<run id>/.
# Usage: scripts/generate_run.sh <run id>
#
# This step reads the untrusted archive. It makes no GitHub calls, and the workflow runs it with
# no token. It needs process_sarif importable, for example PYTHONPATH=process_sarif.
set -euo pipefail

run_id="$1"
[[ "$run_id" =~ ^[0-9]+$ ]] || { echo "Not a run id: $run_id" >&2; exit 1; }
repo="${GITHUB_REPOSITORY:-dvadovsz/space-ros-quality}"
work="work/$run_id"
archive=$(find "$work" -maxdepth 1 -type f -name 'build_results_*.tar.bz2' | head -1)
[ -n "$archive" ] || { echo "Run $run_id has not been fetched" >&2; exit 1; }

# Compare a release with the release before it, and any other run with the run before it that is
# not a release.
mkdir -p site/runs
older=$(python3 - "$work/meta.json" <<'PY'
import json, pathlib, sys
meta = json.load(open(sys.argv[1]))
older = []
for path in pathlib.Path('site/runs').glob('*/meta.json'):
    other = json.loads(path.read_text())
    if other.get('release') == meta['release'] and other['created_at'] < meta['created_at']:
        older.append((other['created_at'], path.parent.name))
print(max(older)[1] if older else '')
PY
)
previous=()
[ -n "$older" ] && previous=(--previous "site/runs/$older/report.json")

out="site/runs/$run_id"
rm -rf "$out"
python3 -m process_sarif.report "$archive" -o "$out" \
  --config report_config.toml --known-issues known_issues.toml --rule-docs rule_docs.toml \
  --report-url "https://${repo%%/*}.github.io/${repo#*/}/runs/$run_id/" \
  --known-issues-url "https://github.com/$repo/edit/main/known_issues.toml" \
  --rerun-url "https://github.com/$repo/actions/workflows/report.yml" \
  "${previous[@]}"
python3 -c "import json, sys; r = json.load(open('$out/report.json')); sys.exit(not r['tools'] or not r['packages'])" \
  || { echo "The report for run $run_id has no analyzer output" >&2; exit 1; }
cp "$work/meta.json" "$out/meta.json"
# Release archives are kept so their report can be rebuilt after the upstream artifact expires.
if python3 -c "import json, sys; sys.exit(not json.load(open('$out/meta.json'))['release'])"; then
  cp "$archive" "$out/"
fi
