#!/usr/bin/env bash
# Copyright 2026 PickNik Inc.
# SPDX-License-Identifier: Apache-2.0
#
# Dry run of the report pipeline on made-up runs, with no network and no publishing.
# Usage: PYTHONPATH=<process_sarif checkout> scripts/check.sh
set -euo pipefail

PYTHONPATH=$(realpath "${PYTHONPATH:?Set PYTHONPATH to a process_sarif checkout}")
export PYTHONPATH
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
cp -R scripts report_config.toml known_issues.toml rule_docs.toml "$tmp/"
cd "$tmp"

# Run validation: a scheduled run of the upstream repository passes, and a fork's does not.
meta() {
  python3 -c "import json, sys; json.dump({'id': 1, 'path': '.github/workflows/docker-build.yaml',
    'head_repository': sys.argv[1], 'event': sys.argv[2], 'head_branch': sys.argv[3],
    'conclusion': 'success'}, open('meta.json', 'w'))" "$@"
}
meta space-ros/space-ros schedule main && scripts/validate_run.py meta.json false
meta someone/space-ros pull_request main
if scripts/validate_run.py meta.json false 2> /dev/null; then
  echo "A fork's pull request run passed validation" >&2; exit 1
fi
meta space-ros/space-ros push feature
if scripts/validate_run.py meta.json false 2> /dev/null; then
  echo "A push to a branch that is not a tag passed validation" >&2; exit 1
fi
meta space-ros/space-ros push jazzy-2026.01.0 && scripts/validate_run.py meta.json true
python3 -c "import json; assert json.load(open('meta.json'))['release'] is True"

# Made-up runs of one package: release 1, then nightlies 2 and 3. Nightly 3 adds one finding.
make_run() {
  id=$1 release=$2
  mkdir -p "work/$id/archive/build/rcl/test_results/rcl"
  RUN_ID=$id RELEASE=$release python3 - <<'PY'
import json, os
run, release = int(os.environ['RUN_ID']), os.environ['RELEASE'] == 'true'
result = lambda rule, line: {
    'ruleId': rule, 'level': 'warning', 'message': {'text': rule},
    'locations': [{'physicalLocation': {
        'artifactLocation': {'uri': '/spaceros_ws/src/rcl/rcl/src/a.c'},
        'region': {'startLine': line}}}]}
results = [result('nullPointer', 3), result('misra-config', 4)]
if run == 3:
    results.append(result('leak', 9))
sarif = {'version': '2.1.0', 'runs': [{'tool': {'driver': {'name': 'cppcheck'}},
                                       'results': results}]}
work = f'work/{run}'
json.dump(sarif, open(f'{work}/archive/build/rcl/test_results/rcl/cppcheck.sarif', 'w'))
open(f'{work}/archive/timestamp', 'w').write(f'2026010{run}T000000Z\n')
json.dump({'id': run, 'created_at': f'2026-01-0{run}T00:00:00Z',
           'event': 'push' if release else 'schedule', 'release': release,
           'head_branch': 'jazzy-2026.01.0' if release else 'main', 'head_sha': '0' * 40,
           'conclusion': 'success',
           'html_url': f'https://github.com/space-ros/space-ros/actions/runs/{run}'},
          open(f'{work}/meta.json', 'w'))
PY
  tar -cjf "work/$id/build_results_2026010${id}T000000Z.tar.bz2" -C "work/$id/archive" .
  rm -rf "work/$id/archive"
}
make_run 1 true
make_run 2 false
make_run 3 false

generate() {
  rm -rf site
  scripts/generate_run.sh 1
  scripts/generate_run.sh 2
  scripts/build_index.py
  find site -type f -not -name badge.json -exec sha256sum {} + | sort -k2
}
first=$(generate)
second=$(generate)
[ "$first" = "$second" ] || { echo "Generating the same runs twice gave different files" >&2; exit 1; }

scripts/generate_run.sh 3
scripts/build_index.py

python3 - <<'PY'
import json
# The first nightly has no earlier nightly. It is not compared with the release.
assert 'changes' not in json.load(open('site/runs/2/report.json'))
report = json.load(open('site/report.json'))
assert report['summary']['status'] == 'amber', report['summary']
assert report['changes'] == {'rcl': {'added': 1, 'removed': 0}}, report['changes']
changes = json.load(open('site/runs/3/packages/rcl.json'))
assert [r['rule'] for r in changes['added']] == ['leak'], changes['added']
results = json.load(open('site/runs/2/packages/rcl.json'))
assert [r['line'] for r in results['results']['cppcheck']['nullPointer']] == [3], results
runs = open('site/runs/index.html').read()
assert '<svg' in runs and 'jazzy-2026.01.0' in runs
page = open('site/index.html').read()
assert 'data-results="runs/3/packages/"' in page
assert 'href="runs/3/packages/rcl.json"' in page
assert 'Latest release snapshot' in page
assert '<a href="https://' not in page
# The made-up runs are from 2026-01, so the top page and the badge say they are not current.
badge = json.load(open('site/badge.json'))
assert badge == {'schemaVersion': 1, 'label': 'static analysis',
                 'message': 'amber, not current', 'color': 'red'}, badge
PY
echo "check passed"
