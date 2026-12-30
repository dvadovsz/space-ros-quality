#!/usr/bin/env python3
# Copyright 2026 PickNik Inc.
# SPDX-License-Identifier: Apache-2.0
"""Build site/index.html, site/runs/index.html, and site/badge.json from site/runs/*/.

Also prunes old nightlies, and warns on the top page when the newest upstream nightly failed or
the published one is old. site/upstream.json, written by the workflow, names the newest nightly.
"""

import datetime
import html
import json
import pathlib
import re
import shutil
import urllib.parse

SITE = pathlib.Path('site')
UPSTREAM = 'https://github.com/space-ros/space-ros'
# Nightlies and pushes to main kept on the site. Release snapshots are always kept.
KEEP_NIGHTLIES = 30
# A published nightly older than this is reported as stale.
STALE_AFTER = datetime.timedelta(days=3)


def load_runs():
    runs = []
    (SITE / 'runs').mkdir(parents=True, exist_ok=True)
    for run_dir in (SITE / 'runs').iterdir():
        if (run_dir / 'meta.json').is_file() and (run_dir / 'report.json').is_file():
            meta = json.loads((run_dir / 'meta.json').read_text())
            summary = json.loads((run_dir / 'report.json').read_text()).get('summary', {})
            runs.append({**meta, 'dir': run_dir.name, 'summary': summary})
    return sorted(runs, key=lambda run: run['created_at'], reverse=True)


def new_since(run):
    totals = run['summary'].get('totals', {})
    return f'{totals["new"]} new, {totals["gone"]} gone' if 'new' in totals else ''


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


# Lines on the trend chart: summary.totals key, label, color.
TREND = (('findings', 'Findings', '#e69138'), ('config_errors', 'Config errors', '#bf9000'))


def trend_chart(runs):
    """Return an inline SVG of each trend series over time, or a note if there are too few runs.

    The y axis starts at zero, so a change looks as large as it is.
    """
    points = sorted((run for run in runs if 'totals' in run['summary']),
                    key=lambda run: run['created_at'])
    if len(points) < 2:
        return '<p>The trend chart needs at least two published runs.</p>'
    width, height, left, right, top, bottom = 760, 220, 60, 160, 10, 40
    times = [datetime.datetime.fromisoformat(run['created_at'].replace('Z', '+00:00'))
             for run in points]
    start, span = times[0], (times[-1] - times[0]).total_seconds() or 1
    peak = max(run['summary']['totals'][key] for run in points for key, _, _ in TREND) or 1

    def x(time):
        return left + (width - left - right) * (time - start).total_seconds() / span

    def y(value):
        return top + (height - top - bottom) * (1 - value / peak)

    parts = [f'<line x1="{left}" y1="{y(0):.1f}" x2="{width - right}" y2="{y(0):.1f}" '
             'stroke="#999"/>',
             f'<text x="{left - 6}" y="{y(peak) + 4:.1f}" text-anchor="end">{peak}</text>',
             f'<text x="{left - 6}" y="{y(0) + 4:.1f}" text-anchor="end">0</text>']
    for time, run in zip(times, points):
        if run['release']:
            parts.append(f'<line x1="{x(time):.1f}" y1="{top}" x2="{x(time):.1f}" '
                         f'y2="{y(0):.1f}" stroke="#999" stroke-dasharray="4 3"/>'
                         f'<text x="{x(time):.1f}" y="{height - 8}" text-anchor="middle">'
                         f'{html.escape(run["head_branch"])}</text>')
    for i, (key, label, color) in enumerate(TREND):
        line = ' '.join(f'{x(time):.1f},{y(run["summary"]["totals"][key]):.1f}'
                        for time, run in zip(times, points))
        last = points[-1]['summary']['totals'][key]
        parts.append(f'<polyline fill="none" stroke="{color}" stroke-width="2" points="{line}"/>'
                     f'<text x="{width - right + 8}" y="{y(last) + 4 + 14 * i:.1f}" '
                     f'fill="{color}">{label}: {last}</text>')
    dates = f'{times[0]:%Y-%m-%d} to {times[-1]:%Y-%m-%d}'
    return (f'<svg width="{width}" height="{height}" role="img" font-size="12" '
            f'font-family="sans-serif" aria-label="Findings and config errors, {dates}">'
            f'<title>Findings and config errors, {dates}</title>{"".join(parts)}</svg>'
            f'<p>{dates}. Dashed lines mark release snapshots.</p>')


def prune(runs):
    """Delete all but the newest KEEP_NIGHTLIES non-release runs, and return the rest."""
    nightlies = [run for run in runs if not run['release']]
    for run in nightlies[KEEP_NIGHTLIES:]:
        shutil.rmtree(SITE / 'runs' / run['dir'])
    return [run for run in runs if run['release'] or run in nightlies[:KEEP_NIGHTLIES]]


def pipeline_problems(nightly, now):
    """Return why the published nightly may not be current, as HTML fragments."""
    problems = []
    upstream = SITE / 'upstream.json'
    latest = json.loads(upstream.read_text()) if upstream.is_file() else None
    if latest and latest['status'] == 'completed' and latest['conclusion'] != 'success':
        url = html.escape(latest['html_url'])
        problems.append(f'The newest upstream nightly, <a href="{url}">'
                        f'run {html.escape(str(latest["id"]))}</a>, ended '
                        f'{html.escape(str(latest["conclusion"]))}, so it has no report.')
    created = datetime.datetime.fromisoformat(nightly['created_at'].replace('Z', '+00:00'))
    if now - created > STALE_AFTER:
        problems.append(f'This nightly is {(now - created).days} days old.')
    return problems


def main():
    runs = prune(load_runs())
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
            f'<td>{html.escape(new_since(run))}</td>'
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
<h2>Trend</h2>
{trend_chart(runs)}
<h2>Runs</h2>
<table>
<tr><th>Date (UTC)</th><th>Ref</th><th>Commit</th><th>Status</th><th>Findings</th>
<th>Since the previous run</th><th>Report</th><th>Source</th></tr>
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
    problems = pipeline_problems(nightly, datetime.datetime.now(datetime.timezone.utc))
    if problems:
        nav.append(f'<p class="banner red">{" ".join(problems)}</p>')
    page = (SITE / 'runs' / nightly['dir'] / 'index.html').read_text()
    page = re.sub(r'<p class="nav">.*?</p>\n?', '', page, count=1, flags=re.S)
    # The top page is a copy of the nightly's page, so its result files are under runs/<id>/.
    base = f'runs/{nightly["dir"]}/packages/'
    page = page.replace('data-results="packages/"', f'data-results="{base}"')
    page = page.replace('href="packages/', f'href="{base}')
    (SITE / 'index.html').write_text(new_tab(page.replace('</h1>', '</h1>\n' + ' '.join(nav), 1)))
    shutil.copy(SITE / 'runs' / nightly['dir'] / 'report.json', SITE / 'report.json')

    # A shields.io endpoint, so other pages can show the status as a badge.
    status = nightly['summary'].get('status', 'unknown')
    color = {'green': 'brightgreen', 'amber': 'orange', 'red': 'red'}.get(status, 'lightgrey')
    if problems:
        status, color = f'{status}, not current', 'red'
    (SITE / 'badge.json').write_text(json.dumps(
        {'schemaVersion': 1, 'label': 'static analysis', 'message': status, 'color': color}))


if __name__ == '__main__':
    main()
