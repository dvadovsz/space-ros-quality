#!/usr/bin/env bash
# Copyright 2026 PickNik Inc.
# SPDX-License-Identifier: Apache-2.0
#
# Dry run of the report pipeline on a small made-up archive, with no network and no publishing.
# Usage: PYTHONPATH=<process_sarif checkout> scripts/check.sh
set -euo pipefail

PYTHONPATH=$(realpath "${PYTHONPATH:?Set PYTHONPATH to a process_sarif checkout}")
export PYTHONPATH
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
cp -r scripts report_config.toml known_issues.toml rule_docs.toml "$tmp/"
cd "$tmp"

# Two made-up runs of one package, like the real archives: the second adds one finding.
make_run() {
  id=$1
  mkdir -p "work/$id/archive/build/rcl/test_results/rcl"
  RUN_ID=$id python3 - <<'PY'
import json, os
run = int(os.environ['RUN_ID'])
result = lambda rule, line: {
    'ruleId': rule, 'level': 'warning', 'message': {'text': rule},
    'locations': [{'physicalLocation': {
        'artifactLocation': {'uri': '/spaceros_ws/src/rcl/rcl/src/a.c'},
        'region': {'startLine': line}}}]}
results = [result('nullPointer', 3), result('misra-config', 4)]
if run == 2:
    results.append(result('leak', 9))
sarif = {'version': '2.1.0', 'runs': [{'tool': {'driver': {'name': 'cppcheck'}},
                                       'results': results}]}
work = f'work/{run}'
json.dump(sarif, open(f'{work}/archive/build/rcl/test_results/rcl/cppcheck.sarif', 'w'))
open(f'{work}/archive/timestamp', 'w').write(f'2026010{run}T000000Z\n')
json.dump({'id': run, 'created_at': f'2026-01-0{run}T00:00:00Z', 'event': 'schedule',
           'release': False, 'head_branch': 'main', 'head_sha': '0' * 40,
           'conclusion': 'success',
           'html_url': f'https://github.com/space-ros/space-ros/actions/runs/{run}'},
          open(f'{work}/meta.json', 'w'))
PY
  tar -cjf "work/$id/build_results_2026010${id}T000000Z.tar.bz2" -C "work/$id/archive" .
  rm -rf "work/$id/archive"
}
make_run 1
make_run 2

generate() {
  rm -rf site
  scripts/generate_run.sh 1
  scripts/build_index.py
  find site -type f -not -name badge.json -exec sha256sum {} + | sort -k2
}
first=$(generate)
second=$(generate)
[ "$first" = "$second" ] || { echo "Generating the same run twice gave different files" >&2; exit 1; }

scripts/generate_run.sh 2
scripts/build_index.py

python3 - <<'PY'
import json
first = json.load(open('site/runs/1/report.json'))
assert first['summary']['status'] == 'amber', first['summary']
report = json.load(open('site/report.json'))
assert report['changes'] == {'rcl': {'added': 1, 'removed': 0}}, report['changes']
changes = json.load(open('site/runs/2/packages/rcl.json'))
assert [r['rule'] for r in changes['added']] == ['leak'], changes['added']
assert '<svg' in open('site/runs/index.html').read()
results = json.load(open('site/runs/1/packages/rcl.json'))
assert [r['line'] for r in results['results']['cppcheck']['nullPointer']] == [3], results
page = open('site/index.html').read()
assert 'data-results="runs/2/packages/"' in page
assert '<a href="https://' not in page
PY
echo "check passed"
