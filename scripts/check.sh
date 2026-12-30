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

# The made-up run: one package with a finding and a config error, like the real archives.
mkdir -p work/1/archive/build/rcl/test_results/rcl
python3 - <<'PY'
import json
result = lambda rule, line: {
    'ruleId': rule, 'level': 'warning', 'message': {'text': rule},
    'locations': [{'physicalLocation': {
        'artifactLocation': {'uri': '/spaceros_ws/src/rcl/rcl/src/a.c'},
        'region': {'startLine': line}}}]}
sarif = {'version': '2.1.0', 'runs': [{'tool': {'driver': {'name': 'cppcheck'}},
                                       'results': [result('nullPointer', 3),
                                                   result('misra-config', 4)]}]}
json.dump(sarif, open('work/1/archive/build/rcl/test_results/rcl/cppcheck.sarif', 'w'))
open('work/1/archive/timestamp', 'w').write('20260101T000000Z\n')
json.dump({'id': 1, 'created_at': '2026-01-01T00:00:00Z', 'event': 'schedule', 'release': False,
           'head_branch': 'main', 'head_sha': '0' * 40, 'conclusion': 'success',
           'html_url': 'https://github.com/space-ros/space-ros/actions/runs/1'},
          open('work/1/meta.json', 'w'))
PY
tar -cjf work/1/build_results_20260101T000000Z.tar.bz2 -C work/1/archive .
rm -rf work/1/archive

generate() {
  rm -rf site
  scripts/generate_run.sh 1
  scripts/build_index.py
  find site -type f -not -name badge.json -exec sha256sum {} + | sort -k2
}
first=$(generate)
second=$(generate)
[ "$first" = "$second" ] || { echo "Generating the same run twice gave different files" >&2; exit 1; }

python3 - <<'PY'
import json
report = json.load(open('site/report.json'))
assert report['summary']['status'] == 'amber', report['summary']
results = json.load(open('site/runs/1/packages/rcl.json'))
assert [r['line'] for r in results['cppcheck']['nullPointer']] == [3], results
page = open('site/index.html').read()
assert 'data-results="runs/1/packages/"' in page
assert '<a href="https://' not in page
PY
echo "check passed"
