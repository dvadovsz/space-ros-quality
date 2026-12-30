#!/usr/bin/env python3
# Copyright 2026 PickNik Inc.
# SPDX-License-Identifier: Apache-2.0
"""Check a space-ros/space-ros run's metadata before it is published, and mark release runs.

Usage: scripts/validate_run.py <meta.json> <is tag: true or false>

Only successful Docker build runs of the upstream repository itself, started by its schedule or
by a push to main or to a tag, are published. A push is a release when its branch is a tag, which
fetch_run.sh looks up. The file is rewritten with a "release" field, or the script exits non-zero.
"""

import json
import sys

UPSTREAM = 'space-ros/space-ros'
WORKFLOW = '.github/workflows/docker-build.yaml'


def problems(meta: dict, is_tag: bool) -> list:
    found = []
    if meta.get('path') != WORKFLOW:
        found.append(f'workflow is {meta.get("path")}')
    if meta.get('head_repository') != UPSTREAM:
        found.append(f'code comes from {meta.get("head_repository")}')
    if meta.get('event') not in ('schedule', 'push'):
        found.append(f'event is {meta.get("event")}')
    if meta.get('event') == 'push' and meta.get('head_branch') != 'main' and not is_tag:
        found.append(f'{meta.get("head_branch")} is neither main nor a tag')
    if meta.get('conclusion') != 'success':
        found.append(f'conclusion is {meta.get("conclusion")}')
    return found


def main():
    path, is_tag = sys.argv[1], sys.argv[2] == 'true'
    with open(path, encoding='utf-8') as f:
        meta = json.load(f)
    found = problems(meta, is_tag)
    if found:
        sys.exit(f'Not publishing run {meta.get("id")}: ' + ', '.join(found))
    meta['release'] = meta['event'] == 'push' and is_tag
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(meta, f)


if __name__ == '__main__':
    main()
