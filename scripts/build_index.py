#!/usr/bin/env python3
# Copyright 2026 PickNik Inc.
# SPDX-License-Identifier: Apache-2.0
"""Build site/index.html, site/report.json, site/runs/index.html, and site/badge.json.

They are built from site/runs/*/. Old non-release runs are pruned, and runs from another report
version are removed, so no page made by an older generator stays published. The top page warns
when the newest upstream nightly or the latest release has no current report. site/upstream.json,
written by the workflow, names them. process_sarif must be importable, for its report version.
"""

import datetime
import html
import json
import pathlib
import re
import shutil
import urllib.parse

from process_sarif.report import REPORT_VERSION

SITE = pathlib.Path('site')
UPSTREAM = 'https://github.com/space-ros/space-ros'
INDEX = 'index.html'
REPORT = 'report.json'
STATUSES = ('green', 'amber', 'red')
# Runs that are not releases kept on the site: nightlies and pushes to main. Releases are kept.
KEEP_NIGHTLIES = 30
# A published nightly older than this is reported as stale.
STALE_AFTER = datetime.timedelta(days=3)
# Lines on the trend chart: summary.totals key, label, color.
TREND = (('findings', 'Findings', '#e69138'), ('config_errors', 'Config errors', '#bf9000'))
esc = html.escape
# Colors follow the system's light or dark setting, as they do in the report.
STYLE = """
:root {
  color-scheme: light dark;
  --fg: #000; --bg: #fff; --border: #ccc; --link: #1155cc;
  --green: #d9ead3; --amber: #fce5cd; --red: #f4cccc;
}
@media (prefers-color-scheme: dark) {
  :root {
    --fg: #ddd; --bg: #1e1e1e; --border: #444; --link: #8ab4f8;
    --green: #274e13; --amber: #783f04; --red: #660000;
  }
}
body { font-family: sans-serif; margin: 2em; color: var(--fg); background: var(--bg); }
a { color: var(--link); }
table { border-collapse: collapse; }
th, td { border: 1px solid var(--border); padding: 0.3em 0.6em; text-align: left; }
.green { background: var(--green); } .amber { background: var(--amber); }
.red { background: var(--red); }
svg text:not([fill]) { fill: var(--fg); }
"""


def load_runs():
    """Return the published runs, newest first, removing any from another report version."""
    runs = []
    (SITE / 'runs').mkdir(parents=True, exist_ok=True)
    for run_dir in (SITE / 'runs').iterdir():
        if not ((run_dir / 'meta.json').is_file() and (run_dir / REPORT).is_file()):
            continue
        report = json.loads((run_dir / REPORT).read_text())
        if report.get('version') != REPORT_VERSION:
            print(f'Removing run {run_dir.name}: report version {report.get("version")}')
            shutil.rmtree(run_dir)
            continue
        meta = json.loads((run_dir / 'meta.json').read_text())
        summary = report['summary']
        summary['status'] = summary['status'] if summary.get('status') in STATUSES else 'unknown'
        runs.append({**meta, 'dir': run_dir.name, 'summary': summary})
    return sorted(runs, key=lambda run: run['created_at'], reverse=True)


def prune(runs):
    """Delete all but the newest KEEP_NIGHTLIES non-release runs, and return the rest."""
    nightlies = [run for run in runs if not run['release']]
    for run in nightlies[KEEP_NIGHTLIES:]:
        shutil.rmtree(SITE / 'runs' / run['dir'])
    return [run for run in runs if run['release'] or run in nightlies[:KEEP_NIGHTLIES]]


def kind_of(run):
    if run['release']:
        return 'Release snapshot'
    return 'Nightly' if run['event'] == 'schedule' else 'Push to main'


def describe(run, prefix=''):
    """Return HTML naming a run: UTC date, ref, and links to the commit, report, and run."""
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


def new_since(run):
    totals = run['summary'].get('totals', {})
    return f'{totals["new"]} new, {totals["gone"]} gone' if 'new' in totals else ''


def trend_chart(runs):
    """Return an inline SVG of each trend series over time, or a note if there are too few runs.

    The y axis starts at zero, so a change looks as large as it is.
    """
    keys = [key for key, _, _ in TREND]
    points = sorted((run for run in runs if all(k in run['summary'].get('totals', {})
                                                for k in keys)),
                    key=lambda run: run['created_at'])
    if len(points) < 2:
        return '<p>The trend chart needs at least two published runs.</p>'
    width, height, left, right, top, bottom = 760, 220, 60, 160, 10, 40
    times = [datetime.datetime.fromisoformat(run['created_at'].replace('Z', '+00:00'))
             for run in points]
    start, span = times[0], (times[-1] - times[0]).total_seconds() or 1
    peak = max(run['summary']['totals'][key] for run in points for key in keys) or 1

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
                         f'{esc(run["head_branch"])}</text>')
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


def pipeline_problems(nightly, release, now):
    """Return why the top page may not be current, as HTML fragments."""
    upstream_path = SITE / 'upstream.json'
    upstream = json.loads(upstream_path.read_text()) if upstream_path.is_file() else {}
    problems = []
    latest = upstream.get('nightly')
    if latest and latest['status'] == 'completed' and latest['conclusion'] != 'success':
        problems.append(f'The newest upstream nightly, <a href="{esc(latest["html_url"])}">'
                        f'run {esc(str(latest["id"]))}</a>, ended '
                        f'{esc(str(latest["conclusion"]))}, so it has no report.')
    created = datetime.datetime.fromisoformat(nightly['created_at'].replace('Z', '+00:00'))
    if now - created > STALE_AFTER:
        problems.append(f'This nightly is {(now - created).days} days old.')
    tag = upstream.get('release_tag')
    if tag and (release is None or release['head_branch'] != tag):
        problems.append(f'The latest release, {esc(tag)}, has no successful build to report on.')
    return problems


def annotate_run_pages(runs):
    """Add the run's date, ref, commit, and source to each run page that does not have them."""
    for run in runs:
        page_path = SITE / 'runs' / run['dir'] / INDEX
        page = page_path.read_text()
        if '<p class="nav">' not in page:
            date, ref, commit, _, source = describe(run)
            nav = (f'<p class="nav">{kind_of(run)} of {date} on {ref} at {commit}, {source}. '
                   '<a href="../">All runs</a>.</p>')
            page_path.write_text(new_tab(page.replace('</h1>', '</h1>\n' + nav, 1)))


def write_runs_index(runs):
    rows = []
    for run in runs:
        date, ref, commit, report, source = describe(run)
        status = run['summary']['status']
        checks = {c['name']: c['detail'] for c in run['summary'].get('checks', [])}
        rows.append(
            f'<tr><td>{date}</td><td>{"release " if run["release"] else ""}{ref}</td>'
            f'<td>{commit}</td><td class="{status}">{status}</td>'
            f'<td>{esc(checks.get("Findings", ""))}</td><td>{esc(new_since(run))}</td>'
            f'<td>{report}</td><td>{source}</td></tr>')
    (SITE / 'runs' / INDEX).write_text(new_tab(f"""<!DOCTYPE html>
<html lang="en">
<head><meta charset="utf-8"><title>Space ROS static analysis runs</title>
<style>{STYLE}</style></head>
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


def write_top_page(nightly, release, problems):
    """Copy the nightly's page to the top, with its links, the release, and any warning."""
    date, ref, commit, _, source = describe(nightly, 'runs/')
    nav = [f'<p class="nav">Nightly of {date} on {ref} at {commit}, {source}.']
    if release:
        r_date, r_ref, r_commit, r_report, _ = describe(release, 'runs/')
        nav.append(f'Latest release snapshot: {r_ref} at {r_commit} ({r_report}, built {r_date}).')
    nav.append('<a href="runs/">All runs</a>.</p>')
    if problems:
        nav.append(f'<p class="banner red">{" ".join(problems)}</p>')
    page = (SITE / 'runs' / nightly['dir'] / INDEX).read_text()
    page = re.sub(r'<p class="nav">.*?</p>\n?', '', page, count=1, flags=re.S)
    # The top page is a copy of the nightly's page, so its result files are under runs/<id>/.
    base = f'runs/{nightly["dir"]}/packages/'
    page = page.replace('data-results="packages/"', f'data-results="{base}"')
    page = page.replace('href="packages/', f'href="{base}')
    (SITE / INDEX).write_text(new_tab(page.replace('</h1>', '</h1>\n' + ' '.join(nav), 1)))
    shutil.copy(SITE / 'runs' / nightly['dir'] / REPORT, SITE / REPORT)


def write_badge(nightly, problems):
    """Write a shields.io endpoint, so other pages can show the status as a badge."""
    status = nightly['summary']['status'] if nightly else 'no nightly'
    color = {'green': 'brightgreen', 'amber': 'orange', 'red': 'red'}.get(status, 'lightgrey')
    if problems:
        status, color = f'{status}, not current', 'red'
    (SITE / 'badge.json').write_text(json.dumps(
        {'schemaVersion': 1, 'label': 'static analysis', 'message': status, 'color': color}))


def main():
    runs = prune(load_runs())
    annotate_run_pages(runs)
    write_runs_index(runs)
    nightly = next((run for run in runs if run['event'] == 'schedule'), None)
    release = next((run for run in runs if run['release']), None)
    if nightly is None:
        (SITE / INDEX).write_text(
            '<!DOCTYPE html><html lang="en"><meta charset="utf-8">'
            '<title>Space ROS static analysis results</title>'
            '<p>No nightly run is published yet. See <a href="runs/">all runs</a>.</p></html>\n')
        write_badge(None, [])
        return
    problems = pipeline_problems(nightly, release, datetime.datetime.now(datetime.timezone.utc))
    write_top_page(nightly, release, problems)
    write_badge(nightly, problems)


if __name__ == '__main__':
    main()
