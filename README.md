# Space ROS quality report

Nightly static analysis results for [Space ROS](https://github.com/space-ros/space-ros), at https://dvadovsz.github.io/space-ros-quality/.

The [Report](.github/workflows/report.yml) workflow takes the latest successful Space ROS nightly and the build of the latest release tag. It runs the `report` tool from [process_sarif](https://github.com/space-ros/process_sarif) on their build results archives and publishes the result to `gh-pages`. Only successful `Docker build` runs from space-ros/space-ros itself are used. The archives are parsed with no token. Only the `publish` job can write, and it runs nothing from the site.

The [Check](.github/workflows/check.yml) workflow tests the scripts on made-up runs for every pull request.

## The site

- The top page shows the newest nightly and links the latest release. It warns when either has no current report.
- `runs/` lists every published run, with a trend chart. The site keeps every release and the newest 30 other runs.
- Each package lists its results by tool and rule, with what the rule means, a link to each line, and what is new or gone since the previous run of the same kind.
- Results are grouped in categories. Only likely defects and the flight coding standard (JPL) are shown on load. Tick the others in the "By category" table. The status counts every category.
- `badge.json` is a [shields.io endpoint](https://shields.io/badges/endpoint-badge) with the status.

The report counts what the analyzers found. It does not certify anything.

## Files

- `report_config.toml`: page title, workspace path, column order, and categories.
- `rule_docs.toml`: what each rule means, with links.
- `known_issues.toml`: findings that have an issue, and gaps in the analysis.

A commit that changes one of these regenerates the newest reports. To regenerate a run that is older, or a release whose upstream artifact has expired, run the Report workflow by hand with its run id.

## Tracking a finding

1. Open the package and find the rule.
2. Use *Search existing issues*, or *file an issue*, which fills in the details.
3. Add the rule's *Known issues entry* to `known_issues.toml` with the issue URL, and commit.

The finding then shows as tracked and turns the status red until it is gone.

## License

Apache-2.0, see [LICENSE](LICENSE).
