#!/usr/bin/env python3
"""Build site/index.html, site/runs/index.html, and site/badge.json from site/runs/*/."""

import html
import json
import pathlib
import re
import shutil
import urllib.parse

SITE = pathlib.Path('site')
UPSTREAM = 'https://github.com/space-ros/space-ros'


def load_runs():
    runs = []
    for run_dir in (SITE / 'runs').iterdir():
        if (run_dir / 'meta.json').is_file() and (run_dir / 'report.json').is_file():
            meta = json.loads((run_dir / 'meta.json').read_text())
            summary = json.loads((run_dir / 'report.json').read_text()).get('summary', {})
            runs.append({**meta, 'dir': run_dir.name, 'summary': summary})
    return sorted(runs, key=lambda run: run['created_at'], reverse=True)


def kind_of(run):
    if run['release']:
        return 'Release snapshot'
    return 'Nightly' if run['event'] == 'schedule' else 'Push to main'


def describe(run, prefix=''):
    """Return an HTML fragment naming a run: UTC date, ref, and links to the commit and the run."""
    esc = html.escape
    date = esc(run['created_at'].replace('T', ' ').replace('Z', ' UTC'))
    ref = esc(run['head_branch'])
    if run['release']:
        tag = urllib.parse.quote(run['head_branch'], safe='')
        ref = f'<a href="{UPSTREAM}/releases/tag/{tag}">{ref}</a>'
    sha = esc(run['head_sha'])
    commit = f'<a href="{UPSTREAM}/commit/{sha}">{sha[:7]}</a>'
    report = f'<a href="{prefix}{esc(run["dir"])}/">report</a>'
    source = f'<a href="{esc(run["html_url"])}">run {esc(run["dir"])}</a>'
    return date, ref, commit, report, source


def new_tab(page):
    """External links open in a new tab, as they do in the report."""
    target = r'<a target="_blank" rel="noopener noreferrer" href="\1'
    return re.sub(r'<a href="(https?://)', target, page)


def main():
    runs = load_runs()
    for run in runs:
        page_path = SITE / 'runs' / run['dir'] / 'index.html'
        page = page_path.read_text()
        if '<p class="nav">' not in page:
            date, ref, commit, _, source = describe(run)
            kind = kind_of(run)
            nav = (f'<p class="nav">{kind} of {date} on {ref} at {commit}, {source}. '
                   '<a href="../">All runs</a>.</p>')
            page_path.write_text(new_tab(page.replace('</h1>', '</h1>\n' + nav, 1)))
    rows = []
    for run in runs:
        date, ref, commit, report, source = describe(run)
        status = run['summary'].get('status', 'unknown')
        checks = {c['name']: c['detail'] for c in run['summary'].get('checks', [])}
        rows.append(
            f'<tr><td>{date}</td><td>{"release " if run["release"] else ""}{ref}</td>'
            f'<td>{commit}</td><td class="{status}">{status}</td>'
            f'<td>{html.escape(checks.get("Findings", ""))}</td>'
            f'<td>{report}</td><td>{source}</td></tr>')
    (SITE / 'runs' / 'index.html').write_text(new_tab(f"""<!DOCTYPE html>
<html lang="en">
<head><meta charset="utf-8"><title>Space ROS static analysis runs</title>
<style>
body {{ font-family: sans-serif; margin: 2em; }}
table {{ border-collapse: collapse; }}
th, td {{ border: 1px solid #ccc; padding: 0.3em 0.6em; text-align: left; }}
.green {{ background: #d9ead3; }} .amber {{ background: #fce5cd; }} .red {{ background: #f4cccc; }}
</style></head>
<body>
<h1>Space ROS static analysis runs</h1>
<p><a href="../">Latest nightly</a></p>
<table>
<tr><th>Date (UTC)</th><th>Ref</th><th>Commit</th><th>Status</th><th>Findings</th><th>Report</th>
<th>Source</th></tr>
{''.join(rows)}
</table>
</body>
</html>
"""))

    nightly = next((run for run in runs if run['event'] == 'schedule'), None)
    release = next((run for run in runs if run['release']), None)
    if nightly is None:
        (SITE / 'index.html').write_text(
            '<!DOCTYPE html><html lang="en"><meta charset="utf-8">'
            '<title>Space ROS static analysis results</title>'
            '<p>No nightly run is published yet. See <a href="runs/">all runs</a>.</p></html>\n')
        return
    nav = []
    date, ref, commit, _, source = describe(nightly, 'runs/')
    nav.append(f'<p class="nav">Nightly of {date} on {ref} at {commit}, {source}.')
    if release:
        r_date, r_ref, r_commit, r_report, _ = describe(release, 'runs/')
        nav.append(f'Latest release snapshot: {r_ref} at {r_commit} ({r_report}, built {r_date}).')
    nav.append('<a href="runs/">All runs</a>.</p>')
    page = (SITE / 'runs' / nightly['dir'] / 'index.html').read_text()
    page = re.sub(r'<p class="nav">.*?</p>\n?', '', page, count=1, flags=re.S)
    (SITE / 'index.html').write_text(new_tab(page.replace('</h1>', '</h1>\n' + ' '.join(nav), 1)))
    shutil.copy(SITE / 'runs' / nightly['dir'] / 'report.json', SITE / 'report.json')

    # A shields.io endpoint, so other pages can show the status as a badge.
    status = nightly['summary'].get('status', 'unknown')
    color = {'green': 'brightgreen', 'amber': 'orange', 'red': 'red'}.get(status, 'lightgrey')
    (SITE / 'badge.json').write_text(json.dumps(
        {'schemaVersion': 1, 'label': 'static analysis', 'message': status, 'color': color}))


if __name__ == '__main__':
    main()
